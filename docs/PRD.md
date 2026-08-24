# PRD v6 — Local AI Tablet Assistant (MVP, Layak & Efektif untuk Dibangun)

**Project:** masbro (`nsvisitama/masbro`)
**Dokumen:** Product Requirements Document
**Versi:** 6.0
**Status:** MVP Scope — menggantikan v4/v5 sebagai dokumen kerja
**Target awal:** HUAWEI MatePad BAH3-W09, Kirin 810 (6× A55 + 2× A76), RAM 4 GB, Android 10 / EMUI 10.1, ARM64

> **Kenapa v6 ada.** v4 dan v5 (keduanya ~590 baris) menambah scope di setiap iterasi — v5 menambahkan Data Egress Gateway, provider registry ChatGPT/Claude, dan Cloudflare Remote Companion di atas v4. Hasilnya setara scope tim, bukan proyek solo tahap awal, dan repo `masbro` masih 0 baris kode. v6 **tidak menambah fitur baru** — v6 memangkas v5 menjadi v1 yang bisa benar-benar diselesaikan, memindahkan sisanya ke backlog dengan syarat eksplisit kapan itu layak dikerjakan. Data empiris yang sudah divalidasi (Memory Budget §3.1) dan bagian yang sudah tepat ukurannya (Security Model, AI Tool Registry, DB Security) dipertahankan apa adanya dari v5 — tidak ditulis ulang karena sudah benar.

---

## 1. Ringkasan Produk

Local AI Tablet Assistant membantu pengguna berinteraksi dengan tablet melalui **suara, dashboard, pencarian web, query database lokal, dan perintah ke aplikasi Android** — berjalan lokal di atas:

- **Termux native** — Android bridge dan host startup.
- **Ubuntu PRoot** — environment Python/service.
- **Python** — orchestration layer.
- **llama.cpp + GGUF** — local AI runtime.
- **SQLite** — database lokal.
- **Web UI lokal (dashboard/command center)**.
- **Android Intent / Deep Link / Share Intent** — komunikasi ke aplikasi Android.

Tujuannya bukan chatbot, tapi **asisten sistem lokal** yang menjadi lapisan interaksi antara pengguna, server lokal, database, dan aplikasi Android di tablet.

## 2. Tujuan & Prinsip Produk

**Tujuan utama** — pengguna dapat:
1. Memakai tablet tanpa mengetik perintah terminal.
2. Memberi perintah lewat suara.
3. Mencari informasi lewat Brave Browser lewat perintah suara.
4. Membuka aplikasi Android lewat natural language.
5. Melihat dashboard status tablet dan status server lokal (AI, Python service, bridge, database).
6. Query database lokal dengan bahasa alami.
7. Memulai ulang seluruh stack setelah boot/restart dengan UX sederhana (bukan terminal).

**Prinsip produk** (non-negotiable, berlaku sejak v1):
- Offline-first untuk semua fungsi lokal; internet hanya untuk pencarian web.
- Local AI tidak punya akses shell bebas atau SQL bebas.
- Semua action melewati allowlist + schema validation + policy engine.
- Pengguna tidak perlu paham Termux/Ubuntu/Python/llama.cpp untuk pemakaian sehari-hari.
- Sistem tetap berguna saat local AI mati (`DEGRADED` mode, bukan mati total).

## 3. Baseline Perangkat & Memory Budget (Empiris — Hard Constraint)

| Item | Spesifikasi |
|---|---|
| Device | HUAWEI MatePad BAH3-W09 |
| SoC | Kirin 810 — 6× Cortex-A55 + 2× Cortex-A76 |
| Arsitektur | ARM64/aarch64, NEON/ASIMD, FP16, dot-product |
| RAM | 4 GB fisik |
| Storage | 64 GB |
| Android / EMUI | 10 / 10.1 |
| Termux | 0.119.0-beta.3 (F-Droid) |
| Ubuntu | 24.04.4 LTS via PRoot-Distro |

### 3.1 Memory Budget — hasil pengukuran nyata di device

Diukur via `free -h` di dalam Ubuntu PRoot, kondisi normal harian (bukan reboot bersih):

| Metric | Nilai terukur | Implikasi |
|---|---|---|
| RAM total terlihat di Linux (PRoot) | 3.7 Gi | Bukan 4.0 GB penuh — sebagian dipakai kernel/Android host |
| Terpakai saat idle (sebelum stack apa pun jalan) | 2.2 Gi | Baseline non-negotiable dari Android/EMUI + background |
| **Available untuk aplikasi** | **1.5 Gi** | **Ini total budget untuk seluruh stack** |
| Swap total / terpakai | 2.2 Gi / 1.6 Gi | Swap sudah aktif dipakai → memory pressure sudah ada sebelum service ditambahkan |

**Kesimpulan (non-negotiable):** budget riil untuk seluruh stack (Python Agent + llama-server + Android Bridge + SQLite + dashboard) hanya **~1.5 GB**, bukan "4 GB dikurangi OS". Ini alasan default model adalah 0.5B, bukan 1.5B — lihat §8.

| Komponen | Alokasi target | Catatan |
|---|---|---|
| Python Agent (FastAPI/Flask + orchestration) | ~150–250 MB | Harus selalu hidup |
| Android Bridge (Termux:API layer) | ~50–100 MB | Harus selalu hidup |
| SQLite + connection overhead | ~20–50 MB | File-based, overhead kecil |
| llama-server + model 0.5B Q4_K_M (context 1024) | ~600–750 MB | Komponen terbesar; **wajib benchmark nyata**, bukan estimasi |
| Buffer sistem/OS fluktuasi | ~300–400 MB | Wajib disisakan agar tidak OOM-kill |
| **Total** | **~1.1–1.5 GB** | Pas-pasan; model 1.5B (~1.2–1.5 GB sendiri) **tidak muat** bersamaan service lain |

## 4. Ruang Lingkup v1 (MVP) — IN / DEFERRED / NOT PLANNED

Ini bagian inti dari v6: keputusan eksplisit tentang apa yang **dikerjakan sekarang**, apa yang **ditunda dengan syarat**, dan apa yang **tidak direncanakan** — supaya tidak ada lagi ambiguitas scope di iterasi berikutnya.

### 4.1 IN — dikerjakan di v1 (M0–M7, lihat §10 Roadmap)

- Environment: Termux + Ubuntu PRoot + llama.cpp, dan **benchmark memori wajib di device nyata** sebelum lanjut (Gate 0, §9.1).
- Server Monitor: health check, device/process metrics, dashboard status, memory threshold monitor + auto idle-unload.
- Android App Integration: App Registry untuk 3–5 aplikasi (mis. Brave, YouTube, Maps, File Manager) via Intent/deep link/share — **bukan** Accessibility Service.
- Database Layer: SQLite read-only query service (metrics, action log).
- Local AI Assistant: rule-first routing, fallback ke model 0.5B Q4_K_M dengan idle-unload otomatis.
- Voice: speech input → rule engine → AI fallback.
- Startup/Recovery: autostart best-effort + one-tap launcher icon.
- Hardening dasar: permission validation, timeout, audit log, soak test singkat.

### 4.2 DEFERRED ke v2+ — bukan dihapus, tapi bersyarat

| Item | Kenapa ditunda | Syarat mulai dikerjakan |
|---|---|---|
| **Data Egress Gateway** + provider registry ChatGPT/Claude (redaction, egress modes, report store) | Menambah permukaan besar yang harus dibangun & diuji sebelum inti produk terbukti stabil; over-engineering untuk fitur yang belum tentu dipakai | Mulai hanya setelah M0–M7 v1 stabil dipakai harian ≥2 minggu **dan** kebutuhan nyata untuk analisis dokumen via ChatGPT/Claude sudah muncul, bukan diasumsikan di muka |
| **Cloudflare Remote Companion** (tunnel, Access, remote dashboard/voice, remote audit) | Proses background kedua yang tunduk pada masalah EMUI yang sama (§7); tidak ada gunanya membuat asisten remote kalau asisten lokalnya sendiri belum terbukti reliable di background | Mulai hanya setelah stack lokal M0–M7 terbukti bertahan di background dalam kondisi normal (lihat hasil test di `docs/benchmark-results.md`) **dan** ada kebutuhan nyata mengakses tablet dari HP |

Detail desain kedua item ini **tidak dihapus** — sudah didokumentasikan lengkap di PRD v5 (§31–47 untuk Data Egress Gateway, §48–66 untuk Cloudflare Remote Companion) dan tetap jadi referensi kalau syarat di atas terpenuhi. v6 tidak menulis ulang isinya di sini supaya dokumen ini tetap ringkas dan bisa dieksekusi.

### 4.3 NOT PLANNED — kecuali ada kebutuhan tervalidasi

- **Accessibility Service** sebagai jalur kontrol aplikasi utama — v5 sudah benar menghindarinya untuk stabilitas/keamanan; tetap dihindari di v6, hanya fallback eksplisit dengan izin manual bila suatu capability benar-benar tidak bisa dicapai lewat Intent/deep link.
- **Full-file external transfer** ke ChatGPT/Claude — disabled by default selamanya kecuali ada use case spesifik dengan approval eksplisit per kejadian (lihat v5 §35 Mode 4 saat Data Egress Gateway dibangun).
- **Model 1.5B** sebagai default — hanya boleh diaktifkan jika lolos kriteria benchmark di §9.1 (RSS terukur <900 MB pada context yang dipakai, service lain idle, ada idle-unload).

## 5. Arsitektur Sistem v1

```
┌──────────────────────────────────────────────────────────────┐
│                        ANDROID TABLET                        │
│                                                                │
│  ┌──────────────── UI / COMMAND CENTER ───────────────────┐  │
│  │ Dashboard | Voice | Apps | Browser | Database | Server │  │
│  └────────────────────────┬───────────────────────────────┘  │
│                           │                                   │
│                           ▼                                   │
│  ┌──────────────── PYTHON AGENT ───────────────────────────┐ │
│  │ Intent Router                                            │ │
│  │ Policy Engine                                            │ │
│  │ Action Registry                                          │ │
│  │ App Integration Layer                                    │ │
│  │ Database Query Layer                                     │ │
│  │ Server Monitor / Device Monitor                          │ │
│  │ Startup / Recovery State                                 │ │
│  │                                                           │ │
│  │ (extension point — v2+: Data Egress Gateway,             │ │
│  │  Cloudflare Web Gateway — lihat §4.2)                    │ │
│  └───────────────┬───────────────┬──────────────────────────┘ │
│                  │               │                             │
│                  ▼               ▼                             │
│        llama.cpp / GGUF       SQLite                           │
│                  │                                             │
│                  ▼                                             │
│  ┌──────────────── TERMUX NATIVE BRIDGE ─────────────────┐    │
│  │ Termux:API | Android Intent | Deep Link | Share Intent │    │
│  └────────────────────────┬───────────────────────────────┘    │
│                           │                                     │
│                           ▼                                     │
│                Android Apps / Android OS                       │
└──────────────────────────────────────────────────────────────┘
```

## 6. Modul Utama

### 6.1 Voice Assistant

```
Voice → Speech-to-Text → Rule Parser → Local AI (bila perlu)
     → Structured Action → Policy Engine → Action Handler
```

Command sederhana tidak memakai LLM sama sekali; STT modular (provider Android atau STT lokal); local AI hanya untuk interpretasi ambigu/kompleks.

### 6.2 Brave Browser Search

```json
{ "action": "browser_search", "app": "brave", "query": "harga batubara hari ini" }
```

Flow: `Voice/Text → Intent Router → browser_search → Brave Adapter → Android Intent/URL → Brave`. Tidak butuh Brave Search API berbayar.

### 6.3 Android App Integration Layer

Jalur integrasi (urutan prioritas): Android Intent → Deep Link/URI → Share Intent → Clipboard → App-specific API → Notification. Accessibility Service **tidak** dipakai di v1 (lihat §4.3).

```json
{
  "brave":   { "package": "com.brave.browser", "capabilities": ["open", "search", "open_url"] },
  "youtube": { "capabilities": ["open", "open_url"] },
  "maps":    { "capabilities": ["open", "search_location", "navigate"] }
}
```

AI hanya boleh memilih capability yang ada di registry — tidak ada arbitrary app control.

### 6.4 Dashboard Utama

```
┌──────────────────────────────────────────────────────┐
│                 LOCAL AI ASSISTANT                    │
├──────────────────────────────────────────────────────┤
│ ● SERVER ONLINE  ● AI READY  ● DB OK  ● BRIDGE OK    │
├──────────────────────────────────────────────────────┤
│ Battery       RAM         Storage      Wi-Fi          │
│ 87%           1.3 GB      24.8 GB      Connected      │
├──────────────────────────────────────────────────────┤
│                🎙 BICARA DENGAN AI                    │
│  "Apa yang ingin Anda lakukan?"                       │
├──────────────────────────────────────────────────────┤
│ Dashboard | Apps | Browser | Database | Server        │
└──────────────────────────────────────────────────────┘
```

### 6.5 Local Server Dashboard

Menampilkan: overall health, Termux/Ubuntu/Python Agent/llama-server/Android Bridge/SQLite state, CPU, **RAM available real-time (bukan cuma RAM total)**, storage, uptime, last error, model & context aktif, thread count.

```
Overall Health        ● HEALTHY
Python Agent          ● Running :8000
llama.cpp             ● Ready   :8080
Android Bridge        ● Ready   :8765
SQLite                ● Connected
CPU                    24%
RAM Available          1.2 GB
AI RAM                 812 MB
Server Uptime          05:21:37
```

### 6.6 Server State Machine

```
STOPPED → STARTING → READY → DEGRADED → RECOVERY → READY
```

- **READY** — semua service inti tersedia.
- **DEGRADED** — mis. AI mati tapi dashboard/device actions tetap jalan, DB unavailable sementara, atau bridge gagal. Dashboard menampilkan penyebabnya.

## 7. Startup, Background Execution & Risiko EMUI

Autostart pada boot adalah **best effort**, bukan jaminan — EMUI dikenal agresif mematikan proses background termasuk Termux, dan tidak ada solusi software yang menghilangkan risiko ini sepenuhnya di Android non-root (hanya bisa dikurangi lewat wakelock, battery optimization exemption, foreground service notification).

```
Boot → Termux startup → Bridge start → Ubuntu start → Python Agent start
     → SQLite check → llama-server start → Health check → Dashboard READY
```

Fallback wajib: **launcher icon "Local AI Assistant"** — saat ditekan, cek tiap service berurutan (Termux → bridge → Ubuntu → Python → DB → llama-server), lalu buka dashboard. Tidak membuat instance duplikat jika service sudah jalan.

## 8. Local AI Strategy

**Default model (wajib, bukan opsional): Qwen2.5-0.5B-Instruct-GGUF, quant Q4_K_M** — file ±380–400 MB, runtime estimasi ±600–750 MB pada context 1024.

Model 1.5B **dikecualikan dari default** (lihat §4.3) — hanya boleh diaktifkan jika lolos ketiga syarat di §9.1.

Konfigurasi target:
- Q4_K_M (lebih baik dari Q4_0 untuk rasio kualitas/ukuran).
- Context window 1024 default; 2048 hanya jika benchmark RAM mengizinkan.
- **Strictly single active inference process** — tidak boleh ada instance llama-server kedua.
- **Idle unload policy**: llama-server di-unload setelah N menit tanpa request (default 5 menit), RAM dikembalikan ke sistem; reload lazy saat request berikutnya, dengan loading indicator di UI.

```
Rule-first (tanpa model dimuat):     Known command → Rule Engine → Action
AI-second (memicu lazy-load bila belum aktif):
    Complex request → model belum aktif? → Lazy Load (loading indicator)
    → Local LLM → Structured action → (idle timer reset)
```

## 9. Local Database

Engine: **SQLite** (`tablet_ai.db`). Tabel minimal: `device_metrics`, `server_metrics`, `applications`, `application_activity`, `commands`, `action_logs`, `ai_sessions`, `ai_messages`, `system_events`, `settings`.

**AI-Assisted Query** — contoh: *"Ada error apa sejak tablet dinyalakan?"*, *"Kapan server AI terakhir restart?"*. AI tidak mengeksekusi SQL arbitrary:

```
Natural Language → Local AI → Structured Query Intent → Query Validator
    → Database Query Service → SQLite → Structured Result → AI explanation
```

```json
{ "action": "query_server_metrics", "metric": "ram_used_mb", "aggregation": "average", "range": "1h" }
```

**Database Security (v1):** AI default read-only; `DROP`/`ALTER`/`DELETE`/`UPDATE`/`INSERT` tidak tersedia untuk model; write actions hanya lewat handler khusus; setiap query punya row limit + timeout; semua query dicatat.

### 9.1 Gate 0 — Benchmark Wajib Sebelum M4 (AI Assistant)

**M4 tidak boleh dimulai sampai `docs/benchmark-results.md` terisi angka nyata.** Ini bukan checklist opsional — ini gate yang memutuskan apakah arsitektur ini layak dilanjutkan sama sekali:

1. `free -h` baseline setelah reboot bersih (tanpa app lain, tanpa Termux session lama).
2. Load Qwen2.5-0.5B-Instruct Q4_K_M di llama-server, ukur RSS (`ps aux --sort=-%mem`) saat idle-loaded dan saat inference aktif.
3. Ukur latency inference (token/detik) pada context 1024 dan 2048.
4. Jalankan Python Agent + Bridge + SQLite bersamaan dengan llama-server, ukur total RSS gabungan, pastikan tidak masuk swap terus-menerus (swap sesekali saat spike masih diterima; swap konstan = budget terlampaui).
5. Baru setelah data ini ada, finalisasi context size dan konfirmasi 0.5B cukup responsif untuk voice assistant.

Model 1.5B hanya boleh diaktifkan bila: (a) RSS actual terbukti <900 MB pada context yang dipakai, (b) service lain dipastikan idle/minimal saat inference, (c) ada idle-unload otomatis untuk mencegah OOM jangka panjang.

## 10. AI Tool Registry

```
Tersedia:
get_device_status()   get_server_status()   get_ai_status()
open_application()    browser_search()      open_url()
query_database()      query_logs()          set_brightness()
set_volume()          send_notification()   set_clipboard()

Tidak tersedia:
run_shell()   eval_python()   execute_sql_any()   install_package_any()
```

## 11. Security Model

| Tier | Contoh | Perlu konfirmasi? |
|---|---|---|
| **READ_ONLY** | status tablet/server, DB query read-only, AI status | Tidak |
| **LOW_RISK** | open app, browser search, brightness, volume, clipboard, notification | Tidak |
| **SENSITIVE** | write database, delete file, komunikasi eksternal, modifikasi data user | **Ya** |
| **DENIED** | bypass Android security, shell arbitrer dari AI, arbitrary SQL, root escalation, credential extraction | Selalu ditolak |

## 12. API Internal

**Python Agent** (`bind 127.0.0.1` saja):
```
POST /api/v1/command          GET  /api/v1/status        GET  /api/v1/health
GET  /api/v1/server            GET  /api/v1/device        GET  /api/v1/apps
POST /api/v1/apps/open         POST /api/v1/browser/search
POST /api/v1/database/query    GET  /api/v1/logs
```

**Android Bridge:**
```
GET  /v1/device/battery    GET  /v1/device/storage    GET  /v1/device/network
POST /v1/device/brightness POST /v1/device/volume     POST /v1/device/notification
POST /v1/device/clipboard  POST /v1/apps/open         POST /v1/apps/intent
```

## 13. Monitoring

Collector Python (mis. `psutil`) untuk CPU, RAM, storage, process, uptime. Refresh UI ~5–10 detik; historical metric write ~30–60 detik — cukup untuk visibilitas tanpa membebani RAM yang sudah ketat.

## 14. Struktur Repository (v1)

```
masbro/
├── config/
├── src/
│   └── tablet_ai/
│       ├── api/
│       ├── ai/
│       ├── agent/
│       ├── apps/
│       │   ├── registry.py
│       │   ├── brave.py
│       │   ├── youtube.py
│       │   ├── maps.py
│       │   └── generic_intent.py
│       ├── browser/
│       ├── database/
│       ├── device/
│       ├── monitoring/
│       ├── startup/
│       └── ui/
├── termux_bridge/
├── tests/
├── scripts/
└── docs/
    ├── PRD.md
    └── benchmark-results.md
```

## 15. Functional Requirements v1

| ID | Requirement |
|---|---|
| FR-001 | Voice Command — pengguna dapat memberi perintah suara dari dashboard. |
| FR-002 | Browser Search — AI dapat membuka Brave dan menjalankan pencarian. |
| FR-003 | App Launch — AI dapat membuka aplikasi Android terdaftar. |
| FR-004 | App Interaction — deep link/share intent/capability yang tersedia dapat dijalankan. |
| FR-005 | Device Dashboard — battery, memory, storage, network, device status. |
| FR-006 | Server Dashboard — status seluruh local server stack. |
| FR-007 | AI Status — model, health, memory, context, threads, inference status. |
| FR-008 | Database Query — bertanya soal data lokal dengan bahasa alami. |
| FR-009 | Safe Structured Action — semua output AI divalidasi terhadap schema. |
| FR-010 | Audit Log — semua action dan query dicatat. |
| FR-011 | Degraded Mode — fitur non-AI tetap tersedia jika model mati. |
| FR-012 | Startup Recovery — stack dipulihkan setelah restart tanpa terminal manual. |
| FR-013 | One Tap Launcher — icon launcher seperti aplikasi Android biasa. |
| FR-014 | Auto-start Attempt — sistem mencoba start otomatis jika Android/EMUI mengizinkan. |
| FR-015 | Service Health Check — tiap service punya health endpoint/check. |
| FR-015a | Memory Budget Enforcement — RAM available dipantau berkala; di bawah threshold aman (mis. <200 MB), sistem unload model otomatis dan masuk `DEGRADED`, bukan menunggu OOM-kill Android. |
| FR-015b | AI Model Idle Unload — llama-server auto-stop setelah idle timeout (default 5 menit), lazy-reload saat request berikutnya. |

> **v2 Backlog (didokumentasikan penuh di PRD v5, tidak diulang di sini):** FR-016…FR-025 (Local-First Document Analysis, Data Egress Gateway, No Automatic File Upload, Egress Preview, External Result Report, Provider Provenance, Local Code Validation, Provider Capability Detection, Data Transfer Audit, Full File Disabled by Default) dan FR-026…FR-035 (Cloudflare Remote Gateway, Web Gateway Only, Remote Voice/Dashboard/AI Query/DB Query/App Command, Remote Policy/Audit, Offline Independence). Lihat §4.2 untuk syarat kapan ini mulai dikerjakan.

## 16. Risiko

| Risiko | Kemungkinan | Dampak | Mitigasi v1 | Residual risk |
|---|---|---|---|---|
| EMUI mematikan proses background | Tinggi | Tinggi | One-tap launcher + recovery, battery optimization exemption manual | Tidak hilang sepenuhnya — "selalu siap" akan sering jadi "buka manual"; ini diterima sebagai batas platform, bukan bug |
| Scope terlalu besar untuk solo dev | Tinggi | Tinggi | **v6 ini** — scope dipotong ke M0–M7, sisanya bersyarat di §4.2 | Berkurang drastis dibanding v5, tapi disiplin milestone (§17) tetap perlu dijaga manual |
| RAM ketat (~1.5 GB available) | Sudah terjadi (terukur) | Sedang | Model 0.5B default, idle unload, memory threshold monitor (FR-015a/b) | Tidak ada ruang toleransi — satu proses bocor memori bisa memicu OOM-kill |
| Overhead PRoot pada CPU | Sedang | Sedang | Dicatat sebagai risiko; benchmark M0 akan menunjukkan dampak nyatanya | Mitigasi penuh (pindah komponen kritis ke Termux native) belum direncanakan detail — tunda sampai benchmark menunjukkan perlu |
| Deep link/app integration terbatas | Sedang | Rendah–Sedang | Prioritas Intent/deep link/share, Accessibility Service dihindari (§4.3) | Beberapa aksi granular per-app mungkin tidak tercapai — diterima, bukan diperbaiki paksa |

## 17. Roadmap — M0–M7, dengan Definition of Done per milestone

Setiap milestone punya **exit criteria eksplisit** — supaya jelas kapan berhenti dan lanjut, bukan daftar tugas terbuka.

| Milestone | Isi | Definition of Done |
|---|---|---|
| **M0 — Environment** | Termux, Ubuntu PRoot, llama.cpp, Termux:API, bridge validation, **benchmark memori (Gate 0, §9.1)** | `docs/benchmark-results.md` terisi lengkap; keputusan context size & model final diambil |
| **M1 — Server Monitor** | Service health, process monitoring, device metrics, dashboard status, memory threshold monitor + alert (FR-015a) | Dashboard menampilkan status semua service + RAM available real-time; threshold monitor terbukti memicu unload sebelum OOM di test manual |
| **M2 — Android App Integration** | App registry, Brave, generic open app, URI/deep link, share intent | Minimal 3–5 aplikasi dapat dibuka lewat perintah teks/suara end-to-end |
| **M3 — Database Layer** | SQLite, metrics storage, action log, read-only query service | Query natural-language ke DB mengembalikan hasil terstruktur yang benar untuk ≥3 jenis pertanyaan contoh (§9) |
| **M4 — AI Assistant** *(gated by M0)* | Intent extraction, local LLM, action schema, database query intent | Command ambigu di-route ke model 0.5B dan menghasilkan structured action valid; idle-unload berjalan otomatis |
| **M5 — Voice** | Speech input, rule-first command routing, AI fallback | Perintah suara end-to-end (voice → action) berhasil untuk skenario di §16.5/25 |
| **M6 — Startup** | Boot strategy, recovery manager, one-tap launcher | Setelah reboot, stack pulih via autostart **atau** satu tap launcher, tanpa terminal manual |
| **M7 — Hardening** | Permission validation, timeout, audit, soak test, resource optimization | Sistem bertahan soak test harian tanpa OOM-kill tak tertangani; semua action tercatat di audit log |

## 18. Acceptance Criteria v1

MVP v1 dianggap berhasil jika:

1. Dashboard dapat dibuka tanpa terminal.
2. User dapat memberi command via teks dan suara.
3. Brave dapat dibuka dan menjalankan search lewat assistant.
4. Minimal 3–5 aplikasi dapat dibuka lewat App Registry.
5. Dashboard menampilkan device status dan local server status (termasuk RAM available real-time).
6. Database lokal dapat di-query lewat structured intent, read-only.
7. AI tidak memiliki arbitrary SQL atau arbitrary shell.
8. Service dapat dipulihkan setelah restart lewat one-tap launcher.
9. Autostart teruji sebagai best-effort (bukan diasumsikan selalu jalan).
10. Sistem tetap usable dalam mode `DEGRADED`.
11. Semua action tercatat di audit log.
12. Benchmark memori (§9.1) sudah dijalankan dan didokumentasikan sebelum M4 dimulai.

## 19. Definition of Done v1

Produk v1 selesai saat pengguna dapat menyalakan tablet, membuka **Local AI Assistant** lewat autostart atau satu tap, memberi perintah suara, membuka aplikasi Android, mencari lewat Brave, melihat status tablet & server lokal (termasuk RAM available), dan melakukan query aman ke database lokal dengan bantuan AI — tanpa terminal, tanpa AI punya akses bebas ke shell atau database, dan dengan benchmark memori sudah divalidasi di device nyata.

## 20. Langkah Konkret Berikutnya

1. Di Ubuntu PRoot yang sudah jalan: build/pasang llama.cpp, unduh Qwen2.5-0.5B-Instruct GGUF Q4_K_M, jalankan `llama-server`, ukur RSS (`ps aux --sort=-%mem`) saat idle-loaded dan saat inference — ini item paling langsung menentukan apakah arsitektur ini layak dilanjutkan.
2. Catat hasilnya di `docs/benchmark-results.md` (template sudah tersedia di repo ini).
3. Setelah angka nyata ada, putuskan context window (1024 vs 2048) dan apakah 0.5B cukup responsif untuk voice assistant.
4. Aktifkan battery optimization exemption untuk Termux secara manual di EMUI settings, dan ukur berapa lama proses bertahan di background dalam kondisi normal — hasil ini menentukan seberapa jauh autostart layak diandalkan, dan menjadi prasyarat sebelum mempertimbangkan Cloudflare Remote Companion (§4.2).
5. Baru setelah M0 selesai (§17), lanjut ke M1 Server Monitor.

## 21. Referensi

1. Termux:API — https://github.com/termux/termux-api
2. PRoot-Distro — https://github.com/termux/proot-distro
3. llama.cpp — Android documentation — https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md
4. llama.cpp project — https://github.com/ggml-org/llama.cpp
5. Qwen2.5-0.5B-Instruct — https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct
6. Qwen2.5-1.5B-Instruct-GGUF (referensi jika §9.1 lolos) — https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF
7. Android background execution limits — https://developer.android.com/about/versions/oreo/background
8. Android Intents and Intent Filters — https://developer.android.com/guide/components/intents-filters
9. Android App Links / Deep Links — https://developer.android.com/training/app-links
10. Android Sharesheet / Send data — https://developer.android.com/training/sharing/send

---

## Riwayat Dokumen

- **v4** — desain awal Local-First AI Tablet Assistant + Remote Companion via Cloudflare (asumsi RAM 4GB belum divalidasi empiris).
- **v5** — merevisi asumsi RAM v4 dengan pengukuran nyata (`free -h` di device), menurunkan default model ke 0.5B Q4_K_M, menambah Data Egress Gateway (§31–47) dan Cloudflare Remote Companion (§48–66) di atas v4 — scope bertambah, bukan berkurang.
- **v6 (dokumen ini)** — memangkas v5 menjadi scope v1 yang bisa diselesaikan solo (M0–M7), memindahkan Data Egress Gateway dan Cloudflare Remote Companion ke backlog v2+ dengan syarat eksplisit kapan layak dimulai. Detail lengkap kedua bagian itu tetap ada di v5 sebagai referensi desain, tidak hilang — hanya tidak dikerjakan dulu.
