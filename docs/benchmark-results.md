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
> dengan WARNING kalau respons `/completion` masih berisi error. **Ulangi
> run dengan script yang sudah diperbaiki sebelum mengisi tabel di bawah
> ini.**

| Kondisi | RSS (MB) | Catatan |
|---|---|---|
| Idle-loaded (model dimuat, tidak ada request) | | |
| Saat inference aktif | | |

## 3. Latency inference (token/detik)

> **Catatan:** build `llama-bench` di device ini tidak punya flag
> `-c`/`--ctx-size` (dihapus di versi llama.cpp yang lebih baru). Script
> sekarang pakai `-d`/`--n-depth` sebagai proxy — mensimulasikan KV-cache
> yang sudah terisi N token sebelum prompt/gen yang diukur, bukan hard cap
> context. Catat ini di kolom "Catatan" saat mengisi tabel, karena artinya
> bukan pengukuran "context window 1024/2048" yang benar-benar identik
> dengan makna di §21 PRD.

| Context window (n-depth proxy) | Tokens/detik | Catatan |
|---|---|---|
| 1024 | | |
| 2048 | | |

## 4. RSS gabungan — semua service jalan bersamaan

**Belum bisa diisi** — Python Agent, Android Bridge, dan layer SQLite belum
dibangun (rencana M1–M3 di `docs/PRD.md` §17). Isi bagian ini setelah
komponen-komponen itu ada, dengan menjalankan varian gabungan dari
`scripts/benchmark_m0.sh` yang menyalakan semuanya sekaligus.

Python Agent + Android Bridge + SQLite + llama-server berjalan bersamaan.

| Komponen | RSS (MB) |
|---|---|
| Python Agent | |
| Android Bridge | |
| SQLite (proses/overhead) | |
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

Isi setelah semua bagian di atas terisi:

- **Context window final:** `1024` / `2048` (coret salah satu, berdasarkan §2–4)
- **Model 0.5B cukup responsif untuk voice assistant?** Ya / Tidak — alasan:
- **Model 1.5B diaktifkan?** Ya / Tidak — jika Ya, harus memenuhi ketiga syarat
  di PRD §9.1 (RSS <900 MB, service lain idle, idle-unload aktif); catat bukti
  di sini.
- **Autostart layak diandalkan untuk M6?** Ya / Tidak — berdasarkan hasil §5.

---

_Lihat `docs/PRD.md` §9.1 (Gate 0) dan §20 (Langkah Konkret Berikutnya) untuk
konteks penuh mengapa benchmark ini wajib sebelum M4 dimulai._
