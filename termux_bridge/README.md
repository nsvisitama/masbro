# termux_bridge/

The Android Bridge (docs/PRD.md §5/§12) — runs in **native Termux**, not the
Ubuntu PRoot where the Python Agent (`src/tablet_ai/`) runs. This is
deliberate: it's the only component that talks to Android directly
(Termux:API commands, `am`, `monkey`), and PRoot's ptrace-based emulation is
not a reliable place to invoke Android system binaries.

**Not verified on-device.** Every command in `bridge.py` is written against
documented Termux:API / Android usage, but none of it has been run on an
actual device from this session.

## Setup (in Termux, not inside `proot-distro login ubuntu`)

```sh
pkg install python termux-api
```

Also install the **Termux:API** companion app from F-Droid (same source as
Termux itself) — the `termux-*` commands are stubs that talk to that app.

If you want the Bridge to report real storage stats, run
`termux-setup-storage` once first (grants access to shared storage).

## Run

```sh
python3 termux_bridge/bridge.py
```

Listens on `127.0.0.1:8765` by default (override with `TABLET_AI_BRIDGE_HOST`
/ `TABLET_AI_BRIDGE_PORT`). The Python Agent (running separately inside
Ubuntu PRoot) talks to it over `127.0.0.1` — PRoot and Termux share the same
network namespace, so `127.0.0.1` from inside PRoot reaches services bound
in Termux.

## Known gaps to validate on-device

- `open_app` uses `monkey -p <package> -c android.intent.category.LAUNCHER 1`
  — the commonly-documented no-root way to launch an app's main activity
  without knowing its exact activity class name. Confirm `monkey` is
  actually invocable from Termux on this EMUI build; some OEM Android
  builds restrict it.
- `set_volume` passes the level through to `termux-volume music <level>` as
  an **absolute stream value**, not a percentage — the real max varies by
  device/stream and needs on-device calibration before treating the level
  parameter as 0-100.
- `set_brightness` converts an assumed 0-100 percent input to Android's
  0-255 `termux-brightness` scale — double check the conversion feels right
  on this tablet's actual brightness curve.
- `get_storage` reads `~/storage/shared` (set up via `termux-setup-storage`)
  — if that's not what "storage" should mean for the dashboard (e.g. you
  want internal app storage vs. shared storage), adjust
  `TABLET_AI_STORAGE_PATH`.
