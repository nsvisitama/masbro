#!/usr/bin/env bash
#
# M0 benchmark script — run this ON THE TABLET, inside the Ubuntu PRoot
# environment (Termux → proot-distro login ubuntu), NOT on a dev machine or
# cloud sandbox. The numbers only mean something on the actual target device
# (HUAWEI MatePad BAH3-W09 / Kirin 810 / 4GB RAM) — see docs/PRD.md §9.1.
#
# What this covers (docs/benchmark-results.md sections):
#   §1 baseline free -h
#   §2 RSS of llama-server (idle-loaded vs during inference)
#   §3 inference latency (tok/s) at context 1024 and 2048
#
# What this does NOT cover (do these separately, see docs/benchmark-results.md):
#   §4 combined RSS with Python Agent + Android Bridge + SQLite — premature
#      until those components exist (M1-M3); re-run a combined-stack variant
#      of this script once they're built.
#   §5 EMUI background-survival test — requires manual Android Settings
#      steps (battery optimization exemption) and can't be scripted.
#
# Usage:
#   chmod +x scripts/benchmark_m0.sh
#   ./scripts/benchmark_m0.sh 2>&1 | tee docs/benchmark-run-$(date +%Y%m%d-%H%M).log
#
# Then copy the relevant numbers from the log into docs/benchmark-results.md.

set -uo pipefail

MODEL_DIR="${MODEL_DIR:-$HOME/models}"
MODEL_REPO="Qwen/Qwen2.5-0.5B-Instruct-GGUF"
MODEL_FILE="qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_URL="https://huggingface.co/${MODEL_REPO}/resolve/main/${MODEL_FILE}"
MODEL_PATH="${MODEL_DIR}/${MODEL_FILE}"
LLAMA_DIR="${LLAMA_DIR:-$HOME/llama.cpp}"
SERVER_PORT="${SERVER_PORT:-8080}"
SERVER_HOST="127.0.0.1"
THREADS="${THREADS:-$(nproc)}"

hr() { printf '\n=== %s ===\n' "$1"; }

hr "0. Environment check"
echo "uname -m: $(uname -m)"
echo "nproc:    ${THREADS}"
if ! grep -qi ubuntu /etc/os-release 2>/dev/null; then
  echo "WARNING: /etc/os-release does not look like Ubuntu — confirm you are" \
       "inside the PRoot environment, not Termux's own userland."
fi

hr "1. Baseline free -h (§1 of benchmark-results.md)"
echo "Reminder: for the real §1 entry, run this again right after a clean" \
     "device reboot with no other apps/Termux sessions open. This run is" \
     "just to sanity-check the command."
free -h

hr "2. Build llama.cpp (skipped if already built)"
if [ ! -x "${LLAMA_DIR}/build/bin/llama-server" ]; then
  if [ ! -d "${LLAMA_DIR}" ]; then
    git clone --depth 1 https://github.com/ggml-org/llama.cpp "${LLAMA_DIR}" || {
      echo "ERROR: git clone failed. Check network/proxy and re-run."; exit 1;
    }
  fi
  cmake -S "${LLAMA_DIR}" -B "${LLAMA_DIR}/build" -DCMAKE_BUILD_TYPE=Release || {
    echo "ERROR: cmake configure failed."; exit 1;
  }
  cmake --build "${LLAMA_DIR}/build" --config Release -j "${THREADS}" || {
    echo "ERROR: build failed."; exit 1;
  }
else
  echo "Found existing build at ${LLAMA_DIR}/build/bin — skipping rebuild."
fi

hr "3. Download model (skipped if already present)"
mkdir -p "${MODEL_DIR}"
if [ ! -f "${MODEL_PATH}" ]; then
  echo "Downloading ${MODEL_FILE} from ${MODEL_REPO} ..."
  curl -L --fail -o "${MODEL_PATH}" "${MODEL_URL}" || {
    echo "ERROR: download failed. Check the exact filename on" \
         "https://huggingface.co/${MODEL_REPO}/tree/main and set" \
         "MODEL_FILE= accordingly, e.g.:" \
         "  MODEL_FILE=qwen2.5-0.5b-instruct-q4_k_m.gguf $0"
    exit 1
  }
else
  echo "Found existing model at ${MODEL_PATH} — skipping download."
fi
ls -lh "${MODEL_PATH}"

hr "4. Inference latency (tok/s) — §3 of benchmark-results.md"
BENCH_BIN="${LLAMA_DIR}/build/bin/llama-bench"
if [ -x "${BENCH_BIN}" ]; then
  # NOTE: newer llama-bench builds dropped -c/--ctx-size as a test parameter.
  # -d/--n-depth simulates a KV-cache already filled to N tokens before the
  # timed prompt/gen run — used here as the closest available proxy for
  # "how fast is the model once context has filled to ~1024 / ~2048 tokens".
  # This is not identical to a hard --ctx-size cap; note that in
  # docs/benchmark-results.md when recording these numbers.
  for DEPTH in 1024 2048; do
    echo "--- n-depth ${DEPTH} (proxy for context ~${DEPTH}) ---"
    "${BENCH_BIN}" -m "${MODEL_PATH}" -t "${THREADS}" -d "${DEPTH}" -p 512 -n 128
  done
else
  echo "WARNING: llama-bench not found at ${BENCH_BIN} — skipping §3." \
       "Build target may be named differently on your llama.cpp checkout;" \
       "check ${LLAMA_DIR}/build/bin/ for a bench-like binary."
fi

hr "5. RSS idle-loaded vs during inference — §2 of benchmark-results.md"
SERVER_BIN="${LLAMA_DIR}/build/bin/llama-server"
if [ ! -x "${SERVER_BIN}" ]; then
  echo "ERROR: llama-server binary not found at ${SERVER_BIN}. Skipping §2/§5."
else
  "${SERVER_BIN}" -m "${MODEL_PATH}" -t "${THREADS}" -c 1024 --host "${SERVER_HOST}" \
    --port "${SERVER_PORT}" > /tmp/llama-server.log 2>&1 &
  SERVER_PID=$!
  echo "llama-server started (pid ${SERVER_PID}), waiting for it to become ready..."

  # NOTE: curl exits 0 on ANY completed HTTP response, including 503 — a
  # bare `curl -s -o /dev/null ... && ready` treats "still loading" the same
  # as "ready" and was confirmed to cause a false-ready detection on this
  # device (RSS/inference measured while the model was still mid-load).
  # Check the actual HTTP status code instead: llama-server's /health
  # returns 503 ("Loading model") while loading and 200 once ready.
  READY=0
  for i in $(seq 1 90); do
    HTTP_CODE=$(curl -s -o /dev/null -w '%{http_code}' "http://${SERVER_HOST}:${SERVER_PORT}/health" 2>/dev/null)
    if [ "${HTTP_CODE}" = "200" ]; then
      READY=1
      break
    fi
    if [ $((i % 10)) -eq 0 ]; then
      echo "  still waiting (last /health status: ${HTTP_CODE:-no response}, ${i}s elapsed)..."
    fi
    sleep 1
  done

  if [ "${READY}" -ne 1 ]; then
    echo "ERROR: server did not report ready (HTTP 200 on /health) within 90s. Log:"
    cat /tmp/llama-server.log
    kill "${SERVER_PID}" 2>/dev/null
    exit 1
  fi

  echo "--- RSS idle-loaded (ps aux --sort=-%mem, top of list + server PID) ---"
  ps aux --sort=-%mem | head -n 5
  ps -o pid,rss,cmd -p "${SERVER_PID}"
  echo "--- cross-check via /proc/${SERVER_PID}/status and smaps_rollup ---"
  echo "(ps RSS can under-report for mmap-heavy processes, especially under" \
       "PRoot — cross-check against these before trusting a low number)"
  grep -E "Vm(RSS|Size|HWM|Data)" "/proc/${SERVER_PID}/status" 2>/dev/null \
    || echo "  (could not read /proc/${SERVER_PID}/status)"
  if [ -r "/proc/${SERVER_PID}/smaps_rollup" ]; then
    grep -E "^(Rss|Pss):" "/proc/${SERVER_PID}/smaps_rollup"
  else
    echo "  (smaps_rollup not readable — kernel/permission may not support it here)"
  fi

  echo "--- free -h while idle-loaded ---"
  free -h

  echo "--- sending one inference request ---"
  curl -s "http://${SERVER_HOST}:${SERVER_PORT}/completion" \
    -H "Content-Type: application/json" \
    -d '{"prompt": "Jelaskan singkat apa itu RAM pada tablet Android.", "n_predict": 128}' \
    -o /tmp/llama-completion.json
  echo "response saved to /tmp/llama-completion.json — printing it below so we" \
       "can confirm inference actually produced text and didn't fail silently:"
  cat /tmp/llama-completion.json
  echo ""
  if grep -q '"error"' /tmp/llama-completion.json 2>/dev/null; then
    echo "WARNING: response contains an error — the RSS/latency numbers from" \
         "this run are NOT valid inference measurements. Re-run once the" \
         "root cause (e.g. server not actually ready) is fixed."
  fi

  echo "--- RSS during/right-after inference ---"
  ps -o pid,rss,cmd -p "${SERVER_PID}"
  grep -E "Vm(RSS|Size|HWM|Data)" "/proc/${SERVER_PID}/status" 2>/dev/null \
    || echo "  (could not read /proc/${SERVER_PID}/status)"
  if [ -r "/proc/${SERVER_PID}/smaps_rollup" ]; then
    grep -E "^(Rss|Pss):" "/proc/${SERVER_PID}/smaps_rollup"
  fi

  echo "--- free -h after inference (check for swap growth) ---"
  free -h

  echo "Stopping llama-server (pid ${SERVER_PID})..."
  kill "${SERVER_PID}"
  wait "${SERVER_PID}" 2>/dev/null
fi

hr "Done"
echo "Copy the numbers above into docs/benchmark-results.md sections §1-§3."
echo "§4 (combined stack RSS) and §5 (EMUI survival test) are not covered by" \
     "this script — see the notes at the top of this file and in" \
     "docs/benchmark-results.md."
