# Status proyek: Python standar

Lihat README.md untuk perintah dan definisi metode terbaru.

- Dataset aktif: dataset/clean (10 crop), dataset/noisy (60 kondisi dan 120 mask).
- Pipeline aktif: python -S -B -m evaluasi.run_experiment --crop-id <id>.
- Satu crop: enam kondisi, empat konfigurasi, 24 hasil dengan PSNR/SSIM.
- Semua crop: --all-crops, total 240 hasil.
- Tidak ada dependensi eksternal pada kode aktif; PNG ditangani src/image_io.py.
- Hasil sebelum migrasi dipisahkan ke bin/legacy_outputs, bukan hasil versi baru.
- Dataset lama tetap memiliki provenance generator NumPy. Generator baru memakai
  random.Random; hasil seed tidak identik. Baca README sebelum membuat data baru.
- Eksperimen lengkap selesai: 10 crop, 60 input, 240 hasil dan 240 mask filter lokal.
- Git menyertakan kode, tes, dokumentasi, rekap/tabel, dan dua kolase e01-050.
- Dataset, citra restorasi/mask, additional, log dan checkpoint tidak ditambahkan.
- Tes memakai temporary directory dan fixture kecil, tanpa dataset asli.
- Rekap gabungan: experiments/standard/rekap_semua.csv; tabel: experiments/laporan_final.
- Path citra dalam CSV adalah lokasi absolut perangkat asal; laporan/kolase ulang
  memerlukan data lokal dan penyesuaian path pada perangkat lain.
- Seluruh 60 hasil GP5 berhenti no_progress; hasil parsial tetap disertakan dalam evaluasi.
