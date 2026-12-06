# Evaluasi 10 citra tulisan tangan

240 hasil: 10 crop x 6 kondisi x 4 konfigurasi. Seed 42. Setiap sel adalah rata-rata 10 citra.
PSNR dirata-ratakan per citra dalam dB; bukan dihitung dari MSE rata-rata. Simpangan baku sampel tersedia pada ringkasan_mean_sd.csv.

## Rata-rata PSNR (dB)

| Skenario | SMF | PSMF | IPSMF GP3 | IPSMF GP5 |
|---|---:|---:|---:|---:|
| 30% (25:75) | 15.260 | 23.677 | 23.940 | **24.087** |
| 30% (50:50) | 22.272 | 30.729 | 31.076 | **31.124** |
| 30% (75:25) | 27.963 | 28.998 | 29.288 | **29.294** |
| 60% (25:75) | 4.655 | 6.740 | **7.024** | 6.752 |
| 60% (50:50) | 10.340 | 23.876 | **24.117** | 20.649 |
| 60% (75:25) | 18.787 | 20.394 | **20.602** | 20.568 |

## Rata-rata SSIM

| Skenario | SMF | PSMF | IPSMF GP3 | IPSMF GP5 |
|---|---:|---:|---:|---:|
| 30% (25:75) | 0.4114 | 0.8628 | 0.8643 | **0.8651** |
| 30% (50:50) | 0.7758 | 0.8840 | 0.8855 | **0.8857** |
| 30% (75:25) | **0.9083** | 0.8547 | 0.8563 | 0.8563 |
| 60% (25:75) | 0.0284 | 0.2056 | **0.2184** | 0.1551 |
| 60% (50:50) | 0.1215 | 0.7952 | **0.8057** | 0.7720 |
| 60% (75:25) | 0.6469 | 0.7558 | **0.7629** | 0.7628 |

## Status dan batas interpretasi

- PSMF dan GP3 menyelesaikan seluruh piksel bertanda pada 60 input masing-masing.
- Seluruh 60 hasil GP5 berhenti no_progress. Skor berasal dari hasil parsial dan semuanya tetap dimasukkan.
- Complete tidak berarti gambar pulih sempurna; artinya piksel bertanda sudah diproses.
- Hanya satu seed; 10 crop tidak otomatis berarti 10 penulis independen.
- PSNR/SSIM tidak langsung mengukur keterbacaan. Periksa bentuk huruf dan latar secara visual.
- GP5 memiliki mean PSNR tertinggi pada tiga kondisi 30%, tetapi GP3 tertinggi pada tiga kondisi 60%.
- Pada 30% rasio75:25, SMF memiliki mean SSIM tertinggi meskipun mean PSNR lebih rendah.

## Kolase citra utuh

Bagian ini mencatat kolase lokal dari proses evaluasi sebelumnya. Dua kolase final yang disertakan di repositori menggunakan e01-050 dan ditampilkan pada README.

Crop dipilih secara tetap: e01-022_x281_y661_1920x1920.
Dua PNG memuat derau 30% dan 60%, masing-masing tiga komposisi dan enam kolom: clean, noisy, SMF, PSMF, GP3, GP5.
Seluruh bidang 1920x1920 ditampilkan; hanya skala tampilan diperkecil menjadi 480x480, tanpa memotong citra. Skor dihitung dari resolusi asli.

## Validasi

Validasi tepat 240 baris, 24 kelompok masing-masing 10 crop, seed/kondisi, baseline identik antar metode, konsistensi PSNR terhadap MSE, dan CRC 550 PNG terkait.
MSE piksel dan SSIM tidak dihitung ulang; rata-rata berasal dari evaluasi lengkap yang tersedia.
