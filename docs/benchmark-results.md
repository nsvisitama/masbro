# Benchmark Results — Memory & Inference (Gate 0)

Template ini adalah **Gate 0** dari `docs/PRD.md` §9.1: M4 (AI Assistant) tidak boleh
dimulai sampai bagian-bagian di bawah ini terisi angka nyata dari device target
(HUAWEI MatePad BAH3-W09 / Kirin 810 / RAM 4 GB). Jangan mengisi tabel ini dengan
angka perkiraan — kosongkan sel yang belum diukur.

Cara mengisi: jalankan tiap perintah di dalam Ubuntu PRoot, tempel hasilnya di
kolom yang sesuai, lalu isi kolom "Catatan" dengan observasi (mis. ada swap
terpakai, ada thermal throttling, dsb).

**§1–§3 di bawah ini bisa dijalankan otomatis** lewat `scripts/benchmark_m0.sh`
(lihat `scripts/README.md`) — jalankan di tablet, di dalam Ubuntu PRoot, lalu
salin angkanya ke sini. Script ini belum pernah dijalankan end-to-end di
device nyata (baru dicek sintaks + ketersediaan tool di sandbox pengembangan,
bukan di ARM64/Kirin 810) — kalau ada langkah yang gagal di tablet, perbaiki
scriptnya dan catat perubahannya. §4 dan §5 tetap manual, lihat catatan di
tiap bagian.

## 1. Baseline `free -h` setelah reboot bersih

Kondisi: tablet baru di-reboot, belum ada Termux session lama, belum ada app
lain dibuka.

> **Catatan:** angka di bawah ini diambil dari sesi yang sedang berjalan
> (bukan langsung setelah reboot bersih — belum dikonfirmasi berapa lama
> uptime/berapa banyak app lain terbuka saat itu). Dipakai sebagai baseline
> sementara. **Ulangi pengukuran ini persis setelah reboot bersih** (tanpa
> app lain, Termux session baru) sebelum keputusan Go/No-Go final di §6.

```
$ free -h
               total        used        free      shared  buff/cache   available
Mem:           3.7Gi       2.4Gi       246Mi        18Mi       1.3Gi       1.3Gi
Swap:          2.2Gi       1.8Gi       405Mi
```

| Metric | Nilai |
|---|---|
| RAM total (terlihat di PRoot) | 3.7 Gi |
| Used (idle, sebelum stack apa pun jalan) | 2.4 Gi |
| Available | 1.3 Gi |
| Swap total / used | 2.2 Gi / 1.8 Gi |

Bacaan kedua (run berikutnya, juga bukan clean-reboot — dicatat untuk melihat
rentang variasi, bukan menggantikan baris di atas):

```
$ free -h
               total        used        free      shared  buff/cache   available
Mem:           3.7Gi       2.6Gi       618Mi        35Mi       805Mi       1.2Gi
Swap:          2.2Gi       1.8Gi       378Mi
```

Available bergerak di kisaran **1.2–1.3 Gi** across beberapa pembacaan
non-clean-reboot — konsisten dengan baseline v5 (~1.5Gi) meski sedikit lebih
ketat, dan swap konsisten terpakai substansial (~1.6–1.9 Gi dari 2.2Gi) di
setiap pembacaan. **Masih perlu satu pembacaan setelah reboot bersih** untuk
angka final §6, tapi variasi antar-pembacaan ini sendiri sudah menegaskan
kesimpulan PRD: budget RAM di device ini sudah ketat bahkan sebelum stack
aplikasi dijalankan.

## 2. RSS Qwen2.5-0.5B-Instruct Q4_K_M

Perintah: `ps aux --sort=-%mem` sambil `llama-server` berjalan.

> **Percobaan 1 & 2 (belum valid, jangan jadi acuan Go/No-Go):** kedua run
> mengukur RSS via `ps`/`smaps_rollup` hanya ~26–50 MB (jauh di bawah
> estimasi PRD ~600–750MB), dan `free -h` sebelum/sesudah nyaris tidak
> berubah. **Akar masalahnya ditemukan di percobaan 2:** respons
> `/completion` berisi `{"error":{"message":"Loading model",...,"code":503}}`
> — server belum selesai memuat model saat diukur. Bug-nya ada di
> script: health-check lama cuma mengecek exit code `curl` (yang selalu 0
> untuk respons apa pun, termasuk HTTP 503), jadi script menganggap server
> "ready" padahal masih loading. Sudah diperbaiki untuk mengecek HTTP status
> code 200 secara eksplisit sebelum lanjut, dan script sekarang menandai
> dengan WARNING kalau respons `/completion` masih berisi error.

> **Percobaan 3 (valid)** — health-check fix bekerja: server benar-benar
> `HTTP 200` sebelum diukur, dan respons `/completion` berisi teks asli
> (bukan error). RSS dikonfirmasi konsisten lewat 3 metode independen
> (`ps`, `/proc/<pid>/status`, `smaps_rollup`) — semuanya sepakat di
> ~536 MB, dan **nyaris tidak berubah** dari idle-loaded ke saat inference
> (model memang sudah sepenuhnya resident sebelum request pertama masuk).
> Ini **di bawah** estimasi PRD (~600–750MB) — kabar baik untuk memory
> budget.

| Kondisi | RSS (MB) | Catatan |
|---|---|---|
| Idle-loaded (model dimuat, tidak ada request) | ~536 | ps: 548784 KB · /proc/status VmRSS: 548784 KB · smaps_rollup Rss/Pss: 550296/549968 KB |
| Saat inference aktif | ~536 | ps: 549076 KB · VmRSS: 549076 KB · smaps_rollup Rss/Pss: 551428/551100 KB — pertumbuhan RSS selama inference tunggal ini <1 MB |

`free -h` saat idle-loaded: `used 2.6Gi / available 1.2Gi / swap used 1.7Gi`.
`free -h` setelah inference: `used 2.5Gi / available 1.2Gi / swap used 1.7Gi`
(swap `free` naik dari 461Mi→529Mi, jadi used-nya justru turun sedikit —
tidak ada indikasi swap thrashing pada test tunggal ini; §4 dengan stack
lengkap masih perlu diuji terpisah untuk swap behavior di kondisi lebih
berat).

## 3. Latency inference (token/detik)

> **Catatan:** build `llama-bench` di device ini tidak punya flag
> `-c`/`--ctx-size` (dihapus di versi llama.cpp yang lebih baru). Script
> sekarang pakai `-d`/`--n-depth` sebagai proxy — mensimulasikan KV-cache
> yang sudah terisi N token sebelum prompt/gen yang diukur, bukan hard cap
> context. Catat ini di kolom "Catatan" saat mengisi tabel, karena artinya
> bukan pengukuran "context window 1024/2048" yang benar-benar identik
> dengan makna di §21 PRD.

Hasil `llama-bench -m ... -t 8 -d <depth> -p 512 -n 128` (model terdeteksi
sebagai "qwen2 1B Q4_K - Medium", 462.96 MiB, 630.17M params — ini penamaan
kelas arsitektur llama.cpp, bukan berarti model beda dari Qwen2.5-0.5B yang
dipakai):

| n-depth (proxy context) | Prompt processing (pp512, tok/s) | Token generation (tg128, tok/s) | Catatan |
|---|---|---|---|
| 1024 | 34.27 ± 5.52 | 2.76 ± 0.03 | |
| 2048 | 28.15 ± 4.75 | 2.07 ± 1.16 | Varians tg jauh lebih besar (±1.16) dan lebih lambat — depth lebih tinggi = lebih tidak stabil |

**Data pelengkap dari request `/completion` nyata di §2** (prompt pendek,
bukan sintetis): 12 token prompt diproses dalam 599ms (~20 tok/s), lalu 128
token dihasilkan dalam **44.7 detik** (~2.84 tok/s generation — konsisten
dengan angka `llama-bench` di atas). Ini angka yang paling relevan untuk UX
voice assistant: **satu respons 128-token makan waktu ~45 detik.**

## 4. RSS gabungan — semua service jalan bersamaan

**M1–M3 sekarang ada di `src/tablet_ai/` + `termux_bridge/`** — siap diukur.
Jalankan `scripts/benchmark_stack.sh` (lihat komentar di kepala file untuk
prasyarat: Android Bridge harus sudah jalan duluan di sesi Termux terpisah,
lihat `termux_bridge/README.md`). Kode ini sudah lolos 37 unit test
(`pytest tests/`) dan smoke test manual di sandbox x86_64 (endpoint
health/apps/server/device/status/command/database semuanya merespons benar,
termasuk DEGRADED mode saat bridge tidak terjangkau) — **tapi belum pernah
dijalankan di device ARM64/EMUI sebenarnya**, sama seperti catatan di
`scripts/benchmark_m0.sh`.

**Catatan penting:** SQLite di sini memakai modul `sqlite3` bawaan Python
(bukan proses server terpisah) — overhead-nya sudah termasuk di dalam RSS
Python Agent, jadi tabel di bawah tidak punya baris SQLite tersendiri.

| Komponen | RSS (MB) |
|---|---|
| Python Agent (termasuk SQLite embedded) | |
| Android Bridge (di Termux, best-effort — lihat catatan di script) | |
| llama-server (idle-loaded) | |
| **Total RSS** | |

Perilaku swap selama test (`free -h` sebelum/selama/sesudah):

- [ ] Swap tetap stabil / hanya naik sesaat saat spike (masih dapat diterima)
- [ ] Swap naik terus-menerus selama test berjalan (budget terlampaui — **tidak lolos**)

## 5. EMUI background survival test

| Kondisi | Battery optimization exemption | Waktu bertahan di background |
|---|---|---|
| Termux tanpa exemption | Off | |
| Termux dengan exemption | On | |

Catatan tambahan (mis. notifikasi foreground service, hasil setelah layar mati
30 menit, dsb):

```
(tulis observasi di sini)
```

## 6. Keputusan Go / No-Go

> **Status: sebagian terisi.** §1–§3 sudah ada data valid (Percobaan 3);
> §4 (combined-stack RSS) dan §5 (EMUI survival) masih pending — lihat
> catatan di masing-masing bagian. Keputusan final baru bisa dikunci setelah
> keduanya terisi, tapi berikut assessment sementara berdasarkan data yang
> sudah ada:

- **Context window final:** **1024** (bukan 2048) — di depth 2048, baik
  prompt processing maupun token generation lebih lambat *dan* jauh lebih
  tidak stabil (varians tg ±1.16 vs ±0.03 di depth 1024). Tidak ada alasan
  memilih 2048 kecuali ada kebutuhan konkret untuk context lebih panjang.
- **Model 0.5B cukup responsif untuk voice assistant?** **Marginal — perlu
  mitigasi, bukan ditolak begitu saja.** ~2.8 token/detik generation berarti
  respons 128-token makan ~45 detik — itu lambat untuk interaksi voice yang
  terasa snappy. Tapi ini bukan alasan untuk membatalkan arsitektur:
  (a) desain PRD sudah rule-first — mayoritas command seharusnya tidak
  memanggil LLM sama sekali; (b) `n_predict` untuk voice response sebaiknya
  dibatasi jauh lebih pendek dari 128 (mis. 40–60 token) supaya latency
  turun proporsional; (c) prompt pendek (12 token, kasus nyata di §3) sudah
  diproses cepat (~600ms) — bottleneck-nya murni di kecepatan generasi, bukan
  di pemrosesan prompt. Rekomendasi: lanjutkan ke M1–M3 dengan catatan ini,
  lalu validasi ulang persepsi latency begitu voice pipeline (M5) benar-benar
  ada untuk diuji end-to-end.
- **Model 1.5B diaktifkan?** **Tidak** — belum diuji sama sekali di
  percobaan ini; default tetap 0.5B Q4_K_M sesuai PRD §21. Mengaktifkan 1.5B
  butuh benchmark terpisah yang memenuhi ketiga syarat di PRD §9.1.
- **Autostart layak diandalkan untuk M6?** **Pending** — §5 (EMUI
  background-survival test) belum dijalankan; ini manual step terpisah di
  Android Settings, lihat §5 di atas.

---

_Lihat `docs/PRD.md` §9.1 (Gate 0) dan §20 (Langkah Konkret Berikutnya) untuk
konteks penuh mengapa benchmark ini wajib sebelum M4 dimulai._
