# masbro
asisten tablet berbasis ai

Lihat `docs/PRD.md` untuk scope dan roadmap lengkap (v6 — MVP yang
dipangkas dari desain awal supaya benar-benar bisa dibangun solo).

## Status

M0 (environment + benchmark) dan M1–M3 (Server Monitor, Android App
Integration, Database Layer) sudah punya implementasi awal di `src/` dan
`termux_bridge/`. Belum diverifikasi di device target — lihat
`docs/benchmark-results.md` untuk hasil benchmark dan apa yang masih
pending.

## Struktur

- `src/tablet_ai/` — Python Agent (FastAPI): API, app registry, database
  layer, monitoring. Jalan di dalam Ubuntu PRoot.
- `termux_bridge/` — Android Bridge, jalan di Termux native (bukan PRoot) —
  satu-satunya komponen yang menyentuh Android langsung (`termux-*`, `am`,
  `monkey`). Lihat `termux_bridge/README.md`.
- `scripts/` — benchmark dan setup scripts untuk device target.
- `docs/` — PRD dan hasil benchmark.

## Development (Python Agent)

```sh
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

# run tests
PYTHONPATH=src ./.venv/bin/pytest tests/ -v

# run the agent
PYTHONPATH=src ./.venv/bin/uvicorn tablet_ai.agent.main:app --host 127.0.0.1 --port 8000
```

Without the Android Bridge running, device/server-status endpoints report
`DEGRADED` rather than failing — that's expected off-device (e.g. in a
dev sandbox), not a bug.
