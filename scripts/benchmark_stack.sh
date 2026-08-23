#!/usr/bin/env bash
#
# §4 combined-stack benchmark — run this ON THE TABLET, inside Ubuntu PRoot,
# AFTER starting the Android Bridge separately in native Termux first (see
# termux_bridge/README.md). Measures RSS of Python Agent (which embeds the
# SQLite layer — there's no separate SQLite process, it's linked into the
# same process via Python's sqlite3 module) + llama-server running
# together, and best-effort picks up the Android Bridge's RSS too since
# /proc is bind-mounted into this PRoot (confirmed via the M0 benchmark
# runs — `ps aux` here already showed the outer Termux/proot processes).
#
# Prerequisites:
#   1. In a separate Termux session (NOT inside proot-distro): start the
#      bridge first —  python3 termux_bridge/bridge.py
#   2. In THIS Ubuntu PRoot session: llama.cpp built + model downloaded
#      already (scripts/benchmark_m0.sh does that) and a Python venv with
#      requirements.txt installed:
#        python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
#
# Usage:
#   chmod +x scripts/benchmark_stack.sh
#   ./scripts/benchmark_stack.sh 2>&1 | tee docs/benchmark-run-stack-$(date +%Y%m%d-%H%M).log
#
# This script has NOT been run end-to-end on-device — only syntax-checked
# and reasoned through against the M0 script's already-validated patterns
# (health-check-via-HTTP-status, ps/smaps_rollup cross-check). Fix whatever
# breaks and note the fix in docs/benchmark-results.md §4.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

VENV_PY="${REPO_ROOT}/.venv/bin"
MODEL_DIR="${MODEL_DIR:-$HOME/models}"
MODEL_FILE="qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_PATH="${MODEL_DIR}/${MODEL_FILE}"
LLAMA_DIR="${LLAMA_DIR:-$HOME/llama.cpp}"
LLAMA_PORT="${LLAMA_PORT:-8080}"
AGENT_PORT="${AGENT_PORT:-8000}"
BRIDGE_PORT="${BRIDGE_PORT:-8765}"
THREADS="${THREADS:-$(nproc)}"
DB_PATH="${REPO_ROOT}/data/tablet_ai_stack_benchmark.db"

hr() { printf '\n=== %s ===\n' "$1"; }

hr "0. Pre-flight checks"
if [ ! -x "${VENV_PY}/uvicorn" ]; then
  echo "ERROR: venv not found at ${VENV_PY}. Run:"
  echo "  python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt"
  exit 1
fi
if [ ! -x "${LLAMA_DIR}/build/bin/llama-server" ]; then
  echo "ERROR: llama-server not built. Run scripts/benchmark_m0.sh first."
  exit 1
fi
if [ ! -f "${MODEL_PATH}" ]; then
  echo "ERROR: model not found at ${MODEL_PATH}. Run scripts/benchmark_m0.sh first."
  exit 1
fi
if curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${BRIDGE_PORT}/v1/device/battery" 2>/dev/null | grep -qE '^(200|4|5)'; then
  echo "Android Bridge appears reachable on :${BRIDGE_PORT} — good."
else
  echo "WARNING: Android Bridge not reachable on :${BRIDGE_PORT}. Did you start it" \
       "in a separate Termux session (termux_bridge/bridge.py)? Continuing anyway —" \
       "the agent will just report DEGRADED for bridge-dependent fields."
fi

rm -f "${DB_PATH}"

hr "1. free -h before starting anything"
free -h

hr "2. Starting Python Agent"
TABLET_AI_DB_PATH="${DB_PATH}" TABLET_AI_AGENT_PORT="${AGENT_PORT}" \
  PYTHONPATH="${REPO_ROOT}/src" "${VENV_PY}/uvicorn" tablet_ai.agent.main:app \
  --host 127.0.0.1 --port "${AGENT_PORT}" > /tmp/agent_stack_benchmark.log 2>&1 &
AGENT_PID=$!
echo "agent pid: ${AGENT_PID}"

READY=0
for i in $(seq 1 30); do
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${AGENT_PORT}/api/v1/health" 2>/dev/null)
  if [ "${CODE}" = "200" ]; then READY=1; break; fi
  sleep 1
done
if [ "${READY}" -ne 1 ]; then
  echo "ERROR: agent did not become ready. Log:"; cat /tmp/agent_stack_benchmark.log
  kill "${AGENT_PID}" 2>/dev/null; exit 1
fi
echo "agent ready after ~${i}s"

hr "3. Starting llama-server"
"${LLAMA_DIR}/build/bin/llama-server" -m "${MODEL_PATH}" -t "${THREADS}" -c 1024 \
  --host 127.0.0.1 --port "${LLAMA_PORT}" > /tmp/llama_stack_benchmark.log 2>&1 &
LLAMA_PID=$!
echo "llama-server pid: ${LLAMA_PID}"

READY=0
for i in $(seq 1 90); do
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:${LLAMA_PORT}/health" 2>/dev/null)
  if [ "${CODE}" = "200" ]; then READY=1; break; fi
  sleep 1
done
if [ "${READY}" -ne 1 ]; then
  echo "ERROR: llama-server did not report ready. Log:"; cat /tmp/llama_stack_benchmark.log
  kill "${AGENT_PID}" "${LLAMA_PID}" 2>/dev/null; exit 1
fi
echo "llama-server ready after ~${i}s"

hr "4. Exercise the stack (a few real requests, not just idle)"
curl -s "http://127.0.0.1:${AGENT_PORT}/api/v1/apps" -o /dev/null
curl -s -X POST "http://127.0.0.1:${AGENT_PORT}/api/v1/command" \
  -H 'Content-Type: application/json' -d '{"text": "Baterai berapa?"}' -o /dev/null
curl -s "http://127.0.0.1:${AGENT_PORT}/api/v1/server"
echo

hr "5. RSS — Python Agent (includes embedded SQLite, no separate DB process)"
ps -o pid,rss,cmd -p "${AGENT_PID}"
grep -E "Vm(RSS|Size)" "/proc/${AGENT_PID}/status" 2>/dev/null

hr "6. RSS — llama-server"
ps -o pid,rss,cmd -p "${LLAMA_PID}"
grep -E "Vm(RSS|Size)" "/proc/${LLAMA_PID}/status" 2>/dev/null

hr "7. RSS — Android Bridge (best-effort — only visible if /proc crosses the PRoot boundary)"
BRIDGE_PID=$(pgrep -f "termux_bridge/bridge.py" | head -n1 || true)
if [ -n "${BRIDGE_PID:-}" ]; then
  ps -o pid,rss,cmd -p "${BRIDGE_PID}"
else
  echo "Could not find the bridge process via pgrep from inside PRoot." \
       "Run 'ps aux --sort=-%mem | grep bridge.py' directly in the Termux" \
       "session where you started it, and note that RSS manually in" \
       "docs/benchmark-results.md §4 instead."
fi

hr "8. Combined free -h (check swap behavior with the whole stack running)"
free -h

hr "9. Stopping everything"
kill "${LLAMA_PID}" "${AGENT_PID}" 2>/dev/null
wait "${LLAMA_PID}" "${AGENT_PID}" 2>/dev/null
rm -f "${DB_PATH}"

hr "Done"
echo "Copy the RSS numbers above (Agent, llama-server, Bridge) plus the free -h" \
     "readings into docs/benchmark-results.md §4. Remember: Android Bridge" \
     "must have been started separately in Termux (termux_bridge/README.md)" \
     "for step 0/7 to show anything other than DEGRADED/not-found."
