# Evaluasi filter median pada tulisan tangan

Proyek C5 membandingkan SMF, PSMF, IPSMF GP=3 dan GP=5 pada IAM grayscale uint8. Dependensi hanya NumPy dan Pillow. Jalankan semua perintah dari root repository.

## Struktur aktif

```text
dataset/
  original/                       sumber asli (dipertahankan)
  pilot_2_crops/
    clean/                        2 crop bersih 1920x1920
    noisy/                        12 input: 30%/60% x 3 komposisi x 2 crop
experiments/pilot_2_crops/
  smf_w3/restored/                 12 hasil
  psmf_wf3/restored/               12 hasil
  ipsmf_gp3/                      12 hasil dan mask
  ipsmf_gp5/                      12 hasil parsial dan mask
  evaluasi/                       48 baris evaluasi, ringkasan, dan kolase
src/                              algoritme dan CLI
evaluasi/                        kode evaluator dan tes
docs/                            dokumentasi teknis
bin/
  dataset_lengkap/clean/          arsip crop, metadata, dan bukti lama
  dataset_lengkap/noisy/          arsip input dan mask lama
  hasil_lama/shared_detector_v1/  arsip hasil SMF/PSMF lama
  manifest_pemindahan.csv         lokasi asal/tujuan dan SHA256
```

Status 4 Desember 2026: semua 12 input pilot telah diproses oleh empat
konfigurasi dan dievaluasi (48 hasil). GP5 berhenti dengan `no_progress` pada
12 input; evaluasinya menggunakan hasil parsial. Sebanyak 447 berkas lama
sudah dipindahkan ke `bin`; data dan hasil pilot dipertahankan.

**Perintah dan catatan dataset lengkap di bagian berikut adalah referensi
protokol lama.** Default CLI masih menunjuk dataset/run lama. Untuk run baru
pada dua crop, wajib gunakan `--input dataset/pilot_2_crops/noisy`, serta
`--output` dan `--mask_output` ke folder baru agar hasil aktif tidak tertimpa.
Jangan jalankan ulang `evaluasi.pilot`: pilot sudah terbentuk dan lengkap.
Untuk batch evaluator gunakan jalur pilot eksplisit sebagaimana contoh pada
bagian pilot, dan nama output CSV baru jika ingin menghitung ulang.
Rincian arsip tersedia di [bin/README.md](bin/README.md).

## Data dan instalasi

```powershell
python -m pip install -r requirements.txt
```

Data aktif sudah tersedia: 10 crop 1920x1920 x tingkat injeksi 30/60 persen x komposisi salt:pepper 25:75, 50:50, 75:25 x seed42 = 60 input berderau. Ini satu seed, bukan lima pengulangan. Mask generator hanya untuk evaluasi; filter tidak menerima clean atau mask tersebut.

Jika ingin membuat ulang, gunakan folder baru karena output default sudah tersedia:

```powershell
python -m src.crop.crop_tulisan --input ../Dataset/formsE-H --output dataset/crop_baru --sizes 1920 --count 10 --exclude-pages e01-014 e01-018 e01-059
python -m src.generator_derau.generator_derau --input dataset/crop_baru --output dataset/noisy_baru --seed 42
```

Generator default rekursif, mengabaikan bukti dan mask, memakai tingkat 30 dan 60. Posisi injeksi sama antarkomposisi untuk crop/seed/tingkat yang sama.

## Empat konfigurasi eksperimen

Default input filter: dataset/noisy. Default hasil: experiments/shared_detector_v1/<nama_run>/restored.

```powershell
python -m src.smf.smf --window 3
python -m src.psmf.psmf --window 3
python -m src.ipsmf.ipsmf --window 3 --gp 3
python -m src.ipsmf.ipsmf --window 3 --gp 5
```

Run otomatis terpisah: smf_w3, psmf_shared_wf3_wdadaptive, ipsmf_shared_gp3_wf3_wdadaptive dan ipsmf_shared_gp5_wf3_wdadaptive. Output yang sudah ada ditolak. Untuk mengulang gunakan --output dan --mask_output baru; tempatkan hasil di <nama_run>/restored agar cocok dengan evaluator.

PSMF dan IPSMF mendeteksi masing-masing melalui satu fungsi bersama. Default TI=40, RE dari citra, WD=3 bila RE<=0.25 atau 5 selebihnya, TD=65-50*RE, ND=3. --window mengatur WF; --wd override deteksi. Jangan ubah TD/ND sepihak jika ingin mask identik.

PSMF memakai median dengan minimal satu acuan bersih. IPSMF memakai (median+mean)/2 dengan minimum GP. Pembaruan sinkron; WF tetap; tanpa fallback. Status berhenti: complete, no_progress atau max_iter (default100). Padding reflect, float32, pembulatan akhir np.rint. Banyak acuan tidak otomatis menjamin mean lebih akurat.

config.json adalah catatan protokol dan status awal not_run, bukan file yang otomatis dibaca atau diperbarui CLI. Metadata run mencatat parameter aktual.

## Evaluasi

```powershell
python -B -m evaluasi.batch_evaluasi
```

Output: experiments/shared_detector_v1/evaluasi/rekap.csv. Evaluator hanya membaca <nama_run>/restored, mengecualikan folder evaluasi, dan menolak run yang tidak mencakup seluruh input noisy. Pastikan keempat run telah dijalankan; evaluator belum memaksakan daftar run dari config.json. Target 60x4=240 baris.

MSE area berubah memakai mask noisy != clean. PSNR memakai MSE global dan rentang255. SSIM Gaussian valid 11x11 sigma1.5 tidak membuktikan keterbacaan. Status pemulihan belum digabung otomatis ke rekap; periksa unresolved_pixels dan stop_reason dalam metadata tiap metode.

## Tes

```powershell
python -B -m unittest src.psmf.test_detection src.psmf.test_restoration src.ipsmf.test_ipsmf evaluasi.test_evaluasi evaluasi.test_pipeline
```

Lihat [catatan teknis](docs/PROJECT_OVERVIEW.md) dan [arsip](archive/README.md). Tidak ada commit atau push otomatis.

## Status pembersihan

Folder root citra_croped dan citra_berderau sudah dipindahkan menjadi dataset/clean dan dataset/noisy. Data bersih berisi 10 crop dari halaman berbeda; data noisy berisi 60 citra dan 120 mask. Seluruh default input sudah memakai lokasi baru.

experiments/shared_detector_v1 hanya berisi config.json dengan status not_run. Tidak ada citra restorasi, mask filter, atau CSV evaluasi aktif. File unit test tetap dipertahankan.

Folder archive dan dataset/eksperimen_1920 masih tersisa karena penghapusan ditolak kebijakan eksekusi. Keduanya bukan input aktif. Jangan gunakan data/hasilnya untuk eksperimen baru.

Untuk reproduksi sepuluh crop dari raw: gunakan --input ../Dataset/formsE-H --sizes 1920 --count 10 --exclude-pages e01-014 e01-018 e01-059 dengan --output folder baru. Sepuluh halaman tidak otomatis sepuluh penulis.

## Pilot cepat dua crop

Untuk percobaan singkat, gunakan dataset/pilot_2_crops/noisy: dua crop sumber x enam kondisi = 12 input. Dataset lengkap tetap tersedia. Hasil terpisah di experiments/pilot_2_crops. SMF/PSMF digunakan ulang dari run lengkap yang sudah ada; IPSMF GP3/GP5 dijalankan pada 12 input saja.

Perintah persiapan dan eksekusi pertama: `python -B -m evaluasi.pilot`. Perintah menolak jika folder pilot sudah ada agar hasil tidak tertimpa. Sesudah pilot selesai, jangan jalankan perintah tersebut lagi; baca config.json dan hasilnya.

Evaluasi contoh satu input (crop pertama, injeksi30%, komposisi50:50) disimpan di experiments/pilot_2_crops/evaluasi/satu_citra.csv. Visual memperlihatkan area tengah yang sama pada clean, noisy, dan keempat konfigurasi; bukan seluruh halaman.

Untuk merekap semua 48 hasil pilot:

```powershell
python -B -m evaluasi.batch_evaluasi --clean-dir dataset/pilot_2_crops/clean --noisy-dir dataset/pilot_2_crops/noisy --results-root experiments/pilot_2_crops --output experiments/pilot_2_crops/evaluasi/rekap.csv
```

Jangan menjalankan filter tanpa --input jika ingin membatasi pekerjaan pada pilot: default global masih dataset/noisy (60 input).
