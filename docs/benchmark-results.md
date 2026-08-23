# Benchmark Results — Memory & Inference (Gate 0)

Template ini adalah **Gate 0** dari `docs/PRD.md` §9.1: M4 (AI Assistant) tidak boleh
dimulai sampai bagian-bagian di bawah ini terisi angka nyata dari device target
(HUAWEI MatePad BAH3-W09 / Kirin 810 / RAM 4 GB). Jangan mengisi tabel ini dengan
angka perkiraan — kosongkan sel yang belum diukur.

Cara mengisi: jalankan tiap perintah di dalam Ubuntu PRoot, tempel hasilnya di
kolom yang sesuai, lalu isi kolom "Catatan" dengan observasi (mis. ada swap
terpakai, ada thermal throttling, dsb).

## 1. Baseline `free -h` setelah reboot bersih

Kondisi: tablet baru di-reboot, belum ada Termux session lama, belum ada app
lain dibuka.

```
$ free -h
(tempel output di sini)
```

| Metric | Nilai |
|---|---|
| RAM total (terlihat di PRoot) | |
| Used (idle, sebelum stack apa pun jalan) | |
| Available | |
| Swap total / used | |

## 2. RSS Qwen2.5-0.5B-Instruct Q4_K_M

Perintah: `ps aux --sort=-%mem` sambil `llama-server` berjalan.

| Kondisi | RSS (MB) | Catatan |
|---|---|---|
| Idle-loaded (model dimuat, tidak ada request) | | |
| Saat inference aktif | | |

## 3. Latency inference (token/detik)

| Context window | Tokens/detik | Catatan |
|---|---|---|
| 1024 | | |
| 2048 | | |

## 4. RSS gabungan — semua service jalan bersamaan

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
