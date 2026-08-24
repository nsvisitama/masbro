# scripts/

## `benchmark_m0.sh` — M0 memory & inference benchmark (Gate 0)

Runs the automatable parts of the benchmark required by `docs/PRD.md` §9.1
before M4 (AI Assistant) can start. **Must be run on the actual target
device** — HUAWEI MatePad BAH3-W09 / Kirin 810 / 4GB RAM, inside the Ubuntu
PRoot environment (`proot-distro login ubuntu`) — not on a dev machine or any
other sandbox. The whole point of this benchmark is the real device's CPU,
memory pressure, and swap behavior; numbers from anywhere else are not valid
inputs to the Gate 0 decision in `docs/PRD.md`.

This script was syntax-checked and its tool dependencies (`git`, `cmake`,
`curl`, `ps`, `free`, `nproc`) were confirmed to exist in a standard Ubuntu
environment, but it has **not** been run end-to-end anywhere — the
build/download/inference steps need the real device's CPU and network to
execute meaningfully.

### Prerequisites (inside the Ubuntu PRoot)

```sh
sudo apt update
sudo apt install -y git cmake build-essential curl
```

### Usage

```sh
chmod +x scripts/benchmark_m0.sh
./scripts/benchmark_m0.sh 2>&1 | tee docs/benchmark-run-$(date +%Y%m%d-%H%M).log
```

Then copy the relevant numbers from the log into `docs/benchmark-results.md`
§1–§3.

### What it covers vs. what it doesn't

| Section in `docs/benchmark-results.md` | Covered by this script? |
|---|---|
| §1 baseline `free -h` | Yes (also re-run manually after a clean reboot for the real entry) |
| §2 RSS idle-loaded / during inference | Yes |
| §3 latency (tok/s) at context 1024 / 2048 | Yes, via `llama-bench` |
| §4 combined RSS with Python Agent + Bridge + SQLite | **No** — those components don't exist yet (built in M1–M3); re-run a combined-stack variant once they do |
| §5 EMUI background-survival test | **No** — manual Android Settings steps (battery optimization exemption), can't be scripted |
| §6 Go/No-Go decision | Manual — fill in once §1–§5 are done |

If the model download fails, check the exact filename on
[huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/main)
and re-run with e.g. `MODEL_FILE=qwen2.5-0.5b-instruct-q4_k_m.gguf ./scripts/benchmark_m0.sh`.
