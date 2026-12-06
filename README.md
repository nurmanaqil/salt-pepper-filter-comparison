# Evaluasi SMF, PSMF, dan IPSMF pada Citra Tulisan Tangan

Proyek Kelompok C5 mata kuliah Pengolahan Citra Digital. Penelitian ini membandingkan
SMF, PSMF, serta IPSMF dengan minimum good pixel (GP) 3 dan 5 pada citra tulisan tangan
grayscale 8-bit yang diberi derau salt-and-pepper. Tujuannya adalah mengevaluasi
kualitas restorasi pada komposisi derau berbeda, bukan mengukur akurasi pengenalan huruf.

**Status final:** 10 crop sumber, 6 kondisi per crop, 4 konfigurasi, **240 hasil restorasi yang telah dievaluasi**.
Program inti memakai **Python standard library**, tanpa NumPy, Pillow, OpenCV, SciPy,
atau scikit-image. Dataset gambar dan hasil restorasi lengkap disimpan lokal.

## Hasil evaluasi

Setiap sel merupakan rata-rata aritmetika skor **10 citra** pada metode dan kondisi
yang sama. Angka tebal adalah rata-rata tertinggi pada baris tersebut. Untuk citra yang sama, PSNR lebih
tinggi berarti MSE global lebih rendah; SSIM lebih tinggi berarti struktur citra
lebih mirip acuan. Keduanya tidak langsung menyatakan bahwa huruf terbaca dengan benar.

### Rata-rata PSNR (dB)

| Densitas | Salt:pepper | SMF | PSMF | IPSMF GP3 | IPSMF GP5* |
|---|---|---:|---:|---:|---:|
| 30% | 25:75 | 15.260 | 23.677 | 23.940 | **24.087** |
| 30% | 50:50 | 22.272 | 30.729 | 31.076 | **31.124** |
| 30% | 75:25 | 27.963 | 28.998 | 29.288 | **29.294** |
| 60% | 25:75 | 4.655 | 6.740 | **7.024** | 6.752 |
| 60% | 50:50 | 10.340 | 23.876 | **24.117** | 20.649 |
| 60% | 75:25 | 18.787 | 20.394 | **20.602** | 20.568 |

### Rata-rata SSIM

| Densitas | Salt:pepper | SMF | PSMF | IPSMF GP3 | IPSMF GP5* |
|---|---|---:|---:|---:|---:|
| 30% | 25:75 | 0.4114 | 0.8628 | 0.8643 | **0.8651** |
| 30% | 50:50 | 0.7758 | 0.8840 | 0.8855 | **0.8857** |
| 30% | 75:25 | **0.9083** | 0.8547 | 0.8563 | 0.8563 |
| 60% | 25:75 | 0.0284 | 0.2056 | **0.2184** | 0.1551 |
| 60% | 50:50 | 0.1215 | 0.7952 | **0.8057** | 0.7720 |
| 60% | 75:25 | 0.6469 | 0.7558 | **0.7629** | 0.7628 |

**\*Seluruh 60 keluaran IPSMF GP5 berhenti dengan `no_progress` dan masih memiliki
piksel bertanda yang belum direstorasi.** Semua keluaran parsial tetap dimasukkan
ke rata-rata. PSMF dan IPSMF GP3 menyelesaikan seluruh penanda pada masing-masing 60
input; status `complete` tidak berarti gambar pulih sempurna.

Pada data ini, GP5 memperoleh rata-rata PSNR tertinggi pada ketiga kondisi 30%,
sedangkan GP3 memperoleh rata-rata PSNR dan SSIM tertinggi pada ketiga kondisi 60%.
SMF memperoleh rata-rata SSIM tertinggi pada 30% dengan rasio 75:25. Karena itu,
peringkat metode bergantung pada kondisi dan metrik. Perbedaan kecil belum diuji
signifikansi statistiknya.

Berkas hasil yang disertakan:

- [Rekap 240 hasil individual](experiments/standard/rekap_semua.csv).
- [Rata-rata dan simpangan baku sampel](experiments/laporan_final/ringkasan_mean_sd.csv).
- Tabel siap pakai: [PSNR CSV](experiments/laporan_final/tabel_psnr.csv), [PSNR SVG](experiments/laporan_final/tabel_psnr.svg), [SSIM CSV](experiments/laporan_final/tabel_ssim.csv), [SSIM SVG](experiments/laporan_final/tabel_ssim.svg).
- [Uraian hasil](experiments/laporan_final/HASIL_EVALUASI.md) dan [catatan validasi run lokal](experiments/laporan_final/validasi.json).

### Contoh visual satu citra

Dua kolase berikut memakai **e01-050_x295_y637_1920x1920**, bukan rata-rata 10 citra.
Seluruh bidang 1920×1920 ditampilkan utuh, lalu diperkecil hanya untuk penyajian.
Baris: rasio salt:pepper 25:75, 50:50, 75:25. Kolom: clean, noisy, SMF, PSMF,
IPSMF GP3, IPSMF GP5. Keluaran GP5 tetap merupakan restorasi parsial.

**Densitas 30%**

![Perbandingan e01-050 pada derau 30%](evaluasi/grid_noise_30_18panel_e01-050_x295_y637_1920x1920.png)

**Densitas 60%**

![Perbandingan e01-050 pada derau 60%](evaluasi/grid_noise_60_18panel_e01-050_x295_y637_1920x1920.png)

## Rancangan eksperimen

| Komponen | Pengaturan |
|---|---|
| Citra sumber |10 crop tulisan tangan dari dataset IAM/Zenodo, grayscale 8-bit, 1920×1920 |
| Nilai salt/pepper |255/0 |
| Densitas injeksi |30% dan 60% |
| Komposisi salt:pepper |25:75,50:50,75:25 pada setiap densitas |
| Jumlah input |10 × 2 × 3 = 60 citra berderau |
| Konfigurasi |SMF, PSMF, IPSMF GP3, IPSMF GP5 |
| Pembandingan |Keempat konfigurasi menerima file noisy yang identik untuk setiap kondisi |
| Seed dasar |42, dengan seed per crop dicatat pada metadata lokal |
| Evaluasi |MSE global, MSE area berubah, PSNR global, dan SSIM lokal |

Densitas adalah persentase posisi yang dipilih untuk injeksi, bukan rasio salt:pepper.
Mask injeksi menandai posisi yang dipilih; mask berubah menandai `noisy != clean`.
Piksel terpilih tidak selalu berubah nilainya jika sudah sama dengan 0 atau 255.
Rasio intensitas tidak mendefinisikan pola sebaran spasial; posisi injeksi bersifat acak.

### Konfigurasi metode pada program

| Aspek | SMF | PSMF | IPSMF GP3/GP5 |
|---|---|---|---|
| Deteksi |Tidak ada |Aturan adaptif bersama |Aturan adaptif yang sama, dijalankan sendiri |
| Piksel yang diperbarui |Seluruh piksel |Piksel bertanda impuls |Piksel bertanda impuls |
| Syarat restorasi |Tidak memakai mask deteksi |Minimal 1 tetangga baik |Minimal 3 atau 5 tetangga baik |
| Pengganti |Median seluruh jendela |Median tetangga baik |(median+mean)/2 tetangga baik |
| Jendela restorasi |3×3, satu putaran |WF=3×3, tetap |WF=3×3, tetap |

Detektor PSMF dan IPSMF menggunakan langkah berikut:

1. Hitung median lokal 3×3 pada input noisy. `RE` adalah proporsi piksel dengan selisih absolut terhadap median sekurang-kurangnya `TI=40`.
2. Pilih `WD=3` jika `RE <= 0.25`, selainnya `WD=5`.
3. Gunakan ambang deteksi `TD=65-50*RE` dan maksimum `ND=3` iterasi. **40 bukan TD tetap.**
4. Pada citra kerja deteksi, hanya piksel yang baru ditandai yang diganti median. Restorasi kemudian dimulai dari noisy asli dan mask deteksi tersebut.

Restorasi memakai pembaruan serentak per iterasi, padding refleksi, dan nilai kerja
Python float. Pembulatan round-to-even ke 8-bit dilakukan pada keluaran. Iterasi
berhenti ketika seluruh penanda selesai, tidak ada kemajuan, atau mencapai 100
iterasi. Tidak ada fallback pembesaran jendela restorasi.

Detektor bersama adaptif, variasi GP, dan WF tetap adalah **kontrol eksperimen
proyek**. Program ini tidak diklaim sebagai reproduksi persis seluruh parameter
PSMF/IPSMF dari paper aslinya.

### Definisi metrik

- **MSE global:** rata-rata `(restored-clean)^2` pada seluruh piksel.
- **MSE area berubah:** rata-rata galat pada mask tetap `noisy != clean`; bukan dasar PSNR global.
- **PSNR:** `10*log 10(255^2/MSE_global)`, bernilai infinity bila MSE global nol. Tabel merata-ratakan PSNR tiap citra dalam dB, bukan mengubah MSE rata-rata menjadi PSNR.
- **SSIM:** Gaussian 11×11, sigma 1.5, K1=0.01, K2=0.03, L=255, kovariansi populasi, konvolusi valid, tanpa subsampling. Skor dirata-ratakan pada seluruh posisi valid.

## Menjalankan program

Gunakan Python 3.12 atau lebih baru. Tidak perlu `pip install`. Semua pengujian final
dijalankan di Windows. Renderer label figur memakai Windows GDI dan font Times
New Roman melalui `ctypes`; tes figur tersebut juga memerlukan Windows.

### Verifikasi tanpa dataset asli

```powershell
python -S -B -m unittest discover -s tests -v
```

Tes membuat citra kecil di folder sementara. Cakupannya meliputi PNG, median/mean,
deteksi dan restorasi, generator derau, metrik, hasil serial/paralel, checkpoint,
tabel dan penyusunan figur. `-S` menonaktifkan pemuatan site-packages.

### Menyiapkan data lokal

Dataset dan citra hasil filter **tidak disertakan dalam Git**. Salin data eksperimen
dari penyimpanan tim ke struktur berikut sebelum menjalankan filter:

```text
dataset/
  clean/
    metadata_crop.csv
    size_1920/<crop_id>.png
  noisy/
    metadata_derau.csv
    size_1920/noise_30/{25_75,50_50,75_25}/...
    size_1920/noise_60/{25_75,50_50,75_25}/...
```

Metadata noisy mencatat pasangan clean/noisy dan mask generator. Dapatkan folder
beserta metadata, bukan gambar terpisah tanpa identitas kondisinya.

**Asal dataset derau:** angka evaluasi yang dipublikasikan memakai data dari generator
awal **NumPy 2.3.5 `default_rng`/PCG64**. Filter dan evaluator akhir memakai Python
standar. Generator sekarang memakai `random.Random`/MT19937: seed 42 yang sama
**tidak** menghasilkan mask yang identik dengan generator lama. Jangan mengklaim
data atau tabel lama dibuat oleh generator baru. Jika ketentuan tugas mencakup
pembuatan derau tanpa paket eksternal, buat dataset baru lalu ulangi eksperimen.

### Satu crop atau seluruh dataset

```powershell
# Lihat nama crop dari metadata lokal
python -S -B -m evaluasi.run_experiment --list-crops

# Satu crop, enam kondisi, empat konfigurasi: 24 hasil
python -S -B -m evaluasi.run_experiment --crop-id e01-050_x295_y637_1920x1920 --output experiments/run_baru

# Seluruh 10 crop: 240 hasil; gunakan folder output baru
python -S -B -m evaluasi.run_experiment --all-crops --workers 2 --output experiments/run_semua
```

Untuk melanjutkan run pada **lokasi data dan konfigurasi yang sama**:

```powershell
python -S -B -m evaluasi.run_experiment --all-crops --workers 2 --resume --output experiments/run_semua
```

Mulai dengan dua pekerja; tambah hanya jika CPU dan RAM mencukupi. Jangan menjalankan
dua koordinator pada folder output yang sama. CSV/config dicatat atomik; hasil
checkpoint lengkap divalidasi dan dilewati. Gambar tanpa checkpoint metrik lengkap
akan dihitung ulang. `config.json` menjadi `complete` setelah seluruh hasil crop selesai.

### Generator baru dan pembuatan laporan

```powershell
# Membuat data derau baru memakai Python standar; output harus belum ada
python -S -B -m src.generator_derau.generator_derau --input dataset/clean --output dataset/noisy_standard --noise-rates 30 60 --seed 42

# Contoh run memakai data baru; hasilnya merupakan eksperimen baru
python -S -B -m evaluasi.run_experiment --all-crops --noisy-dir dataset/noisy_standard --output experiments/run_standard_rng --workers 2

# Setelah run_semua selesai; memerlukan CSV, config per crop, dan gambar lokal
python -S -B -m evaluasi.laporan --input experiments/run_semua/rekap_semua.csv --output experiments/laporan_baru
```

CSV yang dipublikasikan menyimpan path absolut perangkat asal sebagai catatan run.
Angka metrik dan tabel tetap dapat dibaca tanpa gambar. Pada perangkat lain,
`--resume`, pembuatan laporan lengkap dan kolase memerlukan data/config lokal
serta penyesuaian path. CSV gabungan saja tidak cukup untuk membangun ulang kolase.

## Struktur dan batas repository final

```text
src/                         algoritme, I/O PNG, crop dan generator standar
evaluasi/                    runner, metrik, pembuat laporan dan 2 kolase pilihan
tests/                       pengujian dengan fixture sementara
docs/                        ringkasan teknis proyek
experiments/standard/         hanya rekap_semua.csv
experiments/laporan_final/    ringkasan mean/SD, tabel CSV/SVG dan catatan hasil
README.md                    panduan dan hasil evaluasi
requirements.txt             tidak ada dependensi eksternal
```

Dataset, citra restorasi/mask, `additional/`, `bin/`, cache, log runtime, checkpoint,
dan ZIP tetap lokal dan diabaikan Git. Hasil pilot lama tidak termasuk tree final;
riwayat commit lama tidak ditulis ulang. Dua PNG kolase di `evaluasi/` adalah
pengecualian yang sengaja disertakan untuk memperlihatkan hasil.

## Batas kesimpulan

Hasil berasal dari 10 crop dan satu seed dasar. Sepuluh crop tidak otomatis berarti
sepuluh penulis independen. Tidak ada uji signifikansi, OCR, atau pengukuran
pelestarian bentuk setiap huruf. Hasil parsial GP5 tidak disaring dari evaluasi.
Berkas `validasi.json` mencatat pemeriksaan run lokal sebelum gambar dikecualikan
dari Git; angka jumlah gambar di sana bukan inventaris isi repository final.

## Rujukan metode

- Z. Wang dan D. Zhang, “Progressive Switching Median Filter for the Removal of Impulse Noise from Highly Corrupted Images,” IEEE Transactions on Circuits and Systems II, 46(1), 78–80, 1999.
- S. T. Boo, H. Ibrahim, dan K. K. V. Toh, “An Improved Progressive Switching Median Filter,” ICFCC, 2009. DOI: 10.1109/ICFCC.2009.87.
