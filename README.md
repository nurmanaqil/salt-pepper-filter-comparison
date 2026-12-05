# Evaluasi filter median pada citra tulisan tangan

Proyek C5: SMF, PSMF, IPSMF GP=3, dan IPSMF GP=5 pada citra grayscale 8-bit.
**Seluruh kode aktif hanya menggunakan Python standard library. Tidak memerlukan
NumPy, Pillow, OpenCV, SciPy, atau scikit-image.** Gunakan Python 3.12+.

## Isi repository dan data lokal

Commit versi Python standar menyertakan kode, tes, dokumentasi, rekap 240 hasil,
tabel rata-rata/SD, dan dua kolase e01-050 di folder evaluasi. Dataset,
citra restorasi/mask, additional, log, checkpoint, dan ZIP tetap lokal.
File historis yang sudah dilacak pada commit sebelumnya tidak dihapus oleh
aturan ignore ini; folder pilot lama bukan dataset aktif versi sekarang.

Tes dapat dijalankan tanpa dataset asli karena membuat fixture kecil sendiri.
Untuk menjalankan eksperimen, sediakan data lokal sesuai struktur berikut,
atau tentukan --clean-dir/--noisy-dir. Repositori tidak menyertakan paket
unduhan dataset; koordinasikan penyalinannya dengan pemilik dataset.

CSV evaluasi menyimpan lokasi absolut pada perangkat asal sebagai catatan
run. Angka PSNR/SSIM dan tabel dapat dibaca tanpa gambar, tetapi path tersebut
perlu disesuaikan sebelum dipakai pada perangkat lain. --resume memerlukan
checkpoint per crop serta citra/mask lokal. evaluasi.laporan dan figur_ieee
juga memerlukan konfigurasi/gambar lokal; CSV gabungan saja tidak cukup untuk
membangun ulang laporan beserta kolase. Ringkasan numerik pada tabel CSV/SVG
sudah tersedia dan tidak memerlukan gambar untuk dibaca.

Eksperimen lengkap telah selesai: 10 crop, 60 kondisi input, 240 hasil.
Seluruh keluaran GP5 bersifat parsial (no_progress), tetap tercakup dalam tabel.

## Dataset aktif (lokal)

```text
dataset/
  original/           halaman sumber yang tersedia
  clean/              10 crop 1920x1920 + metadata dan bukti crop
  noisy/              60 input: 10 crop x 2 densitas x 3 komposisi
                      120 mask generator + metadata_derau.csv
src/
  image_io.py         pembaca/penulis PNG grayscale 8-bit
  common.py           median, refleksi batas, detektor dan restorasi sinkron
  smf/ psmf/ ipsmf/   filter
  crop/               crop otomatis formulir IAM
  generator_derau/    injeksi derau dengan random.Random
evaluasi/
  evaluasi.py         MSE, PSNR, SSIM
  run_experiment.py   satu crop dalam seluruh kondisi, atau semua crop
  batch_evaluasi.py   menghitung ulang metrik hasil yang sudah ada
experiments/        rekap/tabel di Git; gambar dan checkpoint lengkap hanya lokal
tests/              uji tanpa paket eksternal
bin/                arsip lokal, diabaikan Git; jangan dijadikan input
```

Satu crop mempunyai enam kondisi: densitas 30%/60%, masing-masing rasio
**salt:pepper 25:75, 50:50, dan 75:25**. Total 60 citra berderau, bukan 10.
Data lama dipulihkan tanpa injeksi ulang dan tanpa mengubah byte gambar.
Metadata tetap mencatat asal generator lama (NumPy/PCG64). Itu catatan
provenance dataset, bukan dependensi runtime program sekarang.
Jika dosen mengharuskan proses pembuatan dataset juga memakai Python standar,
buat dataset derau baru dengan generator standar di bawah; jangan menyatakan
dataset lama dibuat oleh generator baru. Seed sama tidak menghasilkan mask
yang sama antara NumPy dan random.Random.

## Jalankan dari root repository

Tidak perlu `pip install`. Opsi `-S` menonaktifkan site-packages sehingga
program dapat dibuktikan berjalan tanpa library eksternal.

Lihat 10 nama crop:

```powershell
python -S -B -m evaluasi.run_experiment --list-crops
```

Satu crop, seluruh enam kondisi, empat konfigurasi, **24 hasil**:

```powershell
python -S -B -m evaluasi.run_experiment --crop-id e01-022_x281_y661_1920x1920
```

Tanpa `--crop-id`, hanya crop pertama yang diproses. Untuk seluruh 10 crop
(**60 input, 240 hasil**, akan jauh lebih lama):

```powershell
python -S -B -m evaluasi.run_experiment --all-crops
```

Tanpa `--resume`, folder run harus baru. Untuk run terpisah, gunakan output baru:

```powershell
python -S -B -m evaluasi.run_experiment --all-crops --output experiments/standard_all
```

Alur setiap kondisi: baca clean/noisy -> ukur kualitas input -> jalankan
SMF/PSMF/IPSMF-GP3/IPSMF-GP5 -> simpan restorasi dan mask -> hitung MSE,
PSNR, SSIM terhadap clean -> catat CSV. Detektor PSMF dan masing-masing
varian IPSMF dijalankan sendiri dengan aturan yang identik.
Tidak menggunakan mask injeksi sebagai detektor.

Output satu crop:

```text
experiments/standard/<crop_id>/
  config.json              running/complete dan jumlah hasil yang selesai
  smf_w3/restored/          enam hasil SMF
  smf_w3/mask_perubahan/    bukan mask deteksi derau
  psmf_wf3/restored/        enam hasil PSMF
  psmf_wf3/mask_deteksi/
  ipsmf_gp3/restored/       enam hasil GP3
  ipsmf_gp3/mask_deteksi/
  ipsmf_gp5/restored/       enam hasil GP5
  ipsmf_gp5/mask_deteksi/
  evaluasi/rekap.csv        24 baris: kondisi, metrik input/hasil, status
```

CSV dicatat setelah setiap hasil. `config.json` berstatus `complete` hanya
setelah semua kondisi selesai. Run terputus bisa dilanjutkan dengan `--resume`. Hasil pada CSV divalidasi
(parameter, pasangan PNG/mask, dan metrik), lalu dilewati. Hasil tanpa checkpoint
CSV lengkap dihitung ulang. Program tidak menganggap keluaran parsial sebagai run lengkap.

Untuk menghitung ulang metrik satu crop dari hasil yang sudah tersedia:

```powershell
python -S -B -m evaluasi.batch_evaluasi --crop-id e01-022_x281_y661_1920x1920 --results-root experiments/standard/e01-022_x281_y661_1920x1920 --output experiments/rekap_ulang.csv
```

## Memakai beberapa core dan melanjutkan run

```powershell
python -S -B -m evaluasi.run_experiment --all-crops --resume --workers 2
```

`--workers` menjalankan crop berbeda pada proses berbeda menggunakan modul
bawaan `concurrent.futures`/`multiprocessing`. Tiap proses memiliki folder
crop sendiri; parent menggabungkan 240 baris setelah semuanya selesai.
Rumus filter dan metrik tidak berubah. Mulai dua pekerja pada perangkat
16 GB jika RAM tersedia sedikit. Jumlah pekerja lebih banyak belum tentu lebih cepat.

**Jangan jalankan dua koordinator pada output yang sama secara bersamaan.**
Hentikan run sebelumnya terlebih dahulu. `--resume` melewati pasangan yang
sudah tercatat lengkap dan memvalidasi konfigurasi. Gambar yang tersimpan
sebelum metrik selesai akan dihitung ulang agar metadata restorasi tetap benar.
CSV dan config baru disimpan atomik melalui file sementara. Hasil run lengkap
akan dipakai kembali tanpa mengubah gambar; rumus hasil baru tetap identik.

## Definisi eksperimen dan metrik

- SMF: median lokal pada seluruh piksel, satu putaran, padding reflect.
- Detektor bersama PSMF/IPSMF: RE dari selisih median3 >=40; WD3 bila
  RE<=0.25, selainnya WD5; TD=65-50*RE; ND3. Hanya piksel baru yang ditandai
  diganti pada citra kerja deteksi. Restorasi dimulai dari noisy asli.
- PSMF: median tetangga yang tidak ditandai, minimal satu tetangga baik.
- IPSMF: minimal GP3/GP5; pengganti (median+mean)/2.
- Restorasi sinkron, WF3 tetap, maksimal 100 iterasi, tanpa fallback
  memperbesar jendela. `no_progress` dan jumlah piksel tersisa dilaporkan.
- Nilai kerja memakai Python float (double); pembulatan round-to-even saat
  penyimpanan 8-bit. Berbeda dari float32 versi lama, sehingga jangan
  mencampur hasil lama dengan run standar yang baru.
- MSE global membandingkan semua piksel; MSE berubah memakai mask tetap
  noisy!=clean; PSNR=10*log10(255^2/MSE_global), infinity bila MSE nol.
- SSIM lokal Gaussian11 sigma1.5, K1=.01 K2=.03 L255, population covariance,
  konvolusi valid; dirata-ratakan pada semua posisi valid, tanpa subsampling.
  Definisi sama dengan evaluator lama. SSIM tidak mengukur akurasi OCR.
- Implementasi memakai array/bytearray, sorted, sum, dan loop standar.
  Tidak ada fungsi filter maupun SSIM siap pakai dari paket eksternal.
- Detektor bersama, variasi GP, serta jendela tetap adalah kontrol eksperimen
  proyek, bukan klaim reproduksi persis seluruh parameter paper asli.

1920x1920 dalam Python murni akan lambat, terutama SSIM dan deteksi berulang.
Mulai dengan satu crop. Ukuran tidak diperkecil otomatis karena itu akan
mengubah eksperimen. Run lengkap sudah selesai setelah migrasi; rekapnya tersedia di experiments/standard/rekap_semua.csv.

## CLI tiap tahap

```powershell
python -S -B -m src.smf.smf --input dataset/noisy --output experiments/smf_manual/restored --mask_output experiments/smf_manual/mask_perubahan --window 3
python -S -B -m src.psmf.psmf --input dataset/noisy --output experiments/psmf_manual/restored --mask_output experiments/psmf_manual/mask_deteksi --wf 3
python -S -B -m src.ipsmf.ipsmf --input dataset/noisy --output experiments/ipsmf_manual/restored --mask_output experiments/ipsmf_manual/mask_deteksi --wf 3 --gp 5
```

CLI filter memproses seluruh 60 input; gunakan runner untuk memilih satu crop.
Hanya file *_derau.png diproses, bukan mask generator.

Generator baru Python standar (output harus belum ada):

```powershell
python -S -B -m src.generator_derau.generator_derau --input dataset/clean --output dataset/noisy_standard --noise-rates 30 60 --seed 42
```

Generator memakai posisi bersama untuk perbandingan tiga rasio dan posisi
bersarang antar densitas dengan seed sama. Mask injeksi mencatat piksel
terpilih; mask berubah mencatat piksel yang nilainya benar-benar berubah.
Injeksi tidak selalu sama dengan jumlah piksel berubah jika nilainya sudah
0/255. Dataset baru memiliki metadata RNG-nya sendiri.
Untuk memakai data baru, tambahkan `--noisy-dir dataset/noisy_standard` pada runner.

Pembaca PNG menerima grayscale 8-bit non-interlaced, filter scanline 0..4,
dan memeriksa CRC. RGB, JPEG, palette, 16-bit, dan Adam7 ditolak eksplisit.
Bukti crop JPEG lama hanya dokumentasi; tidak dibaca algoritme.

## Verifikasi

```powershell
python -S -B -m unittest discover -s tests -v
```

Tes mencakup PNG, perhitungan median/mean manual, restorasi sinkron dan macet,
detektor bersama, generator, MSE/PSNR, SSIM terhadap Gaussian langsung,
dan pipeline satu crop dalam enam kondisi (24 hasil, fixture kecil).

Hasil lama sudah dikeluarkan dari folder eksperimen aktif. Penghapusan oleh
agen ditolak keamanan otomatis; arsip masih ada di bin/legacy_outputs.

## Tabel rata-rata dan kolase citra utuh

Setelah seluruh 240 hasil selesai, jalankan:

```powershell
python -S -B -m evaluasi.laporan
```

Output di `experiments/laporan_final`: dua tabel rata-rata PSNR/SSIM dalam
CSV dan SVG, mean/SD per kelompok, Markdown/HTML, serta dua kolase satu crop
dalam keenam kondisi. Kolase menampilkan citra utuh yang diperkecil hanya untuk
tampilan, tanpa crop. Setiap sel tabel berasal dari 10 citra; hasil parsial
GP5 tetap dimasukkan dan diberi catatan. Folder output harus baru; gunakan
`--output` lain bila laporan sudah ada. Tidak menjalankan ulang filter atau SSIM.

### Figur bergaya IEEE

```powershell
python -S -B -m evaluasi.figur_ieee
```

Enam figur 2x3, satu per kondisi, di experiments/laporan_final/figur_ieee.
PNG grayscale600dpi, lebar7.16inci, label Times New Roman9pt, tanpa memotong
citra. Caption terpisah dan contoh figure* tersedia. Render font memakai
Windows GDI melalui ctypes bawaan; algoritme dan metrik tetap tanpa paket eksternal.
Gunakan PNG tanpa akhiran _preview untuk naskah. Jangan memperkecil lebarnya
menjadi satu kolom tanpa menyesuaikan keterbacaan label.
