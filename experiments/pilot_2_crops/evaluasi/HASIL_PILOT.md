# Hasil evaluasi pilot seluruh kondisi

Dua crop berukuran 1920 x 1920; densitas derau 30% dan 60%; rasio salt:pepper 25:75, 50:50, dan 75:25; seed 42. Total 12 input dan 48 hasil untuk empat konfigurasi. Hasil SMF dan PSMF yang sudah tersedia digunakan kembali.

## Rata-rata PSNR global (dB) dari dua crop

| Derau | Salt:pepper | SMF | PSMF | IPSMF GP3 | IPSMF GP5 |
|---|---|---:|---:|---:|---:|
| 30% | 25:75 | 15.422 | 23.335 | 23.618 | 23.775 |
| 30% | 50:50 | 22.182 | 28.797 | 29.148 | 29.204 |
| 30% | 75:25 | 26.046 | 27.098 | 27.402 | 27.414 |
| 60% | 25:75 | 4.850 | 6.854 | 7.131 | 6.893 |
| 60% | 50:50 | 10.441 | 22.337 | 22.609 | 19.748 |
| 60% | 75:25 | 17.000 | 17.749 | 17.986 | 17.967 |

## Status dan batas interpretasi

- PSMF dan IPSMF GP3 menyelesaikan restorasi seluruh piksel yang ditandai pada 12 input masing-masing. Status ini tidak menjamin semua piksel pulih sesuai citra bersih.
- IPSMF GP5 berhenti dengan no_progress pada seluruh 12 input; skor tetap dihitung atas keluaran parsial tersebut. Lihat unresolved_pixels di rekap_dengan_status.csv. Piksel yang belum terestorasi adalah piksel yang ditandai detektor, bukan jumlah kesalahan terhadap ground truth.
- SMF tidak memiliki status pemulihan iteratif; kolom status diberi NA.
- PSNR lebih tinggi dan MSE lebih rendah menunjukkan kesalahan intensitas lebih kecil. SSIM lebih tinggi menunjukkan kemiripan struktur lebih tinggi. Metrik ini tidak langsung mengukur keterbacaan tulisan.
- Hasil berasal dari dua crop dan satu seed; belum mendukung kesimpulan umum atau signifikansi statistik.
- Tabel merata-ratakan PSNR per citra, bukan mengonversi MSE rata-rata menjadi PSNR.

## Berkas

- rekap_dengan_status.csv: 48 hasil individual beserta metrik dan status.
- ringkasan_per_kondisi.csv: 24 kelompok (6 kondisi x 4 konfigurasi), masing-masing dua crop.
- rekap.csv: keluaran evaluator asli.
- status_restorasi.csv: status restorasi dari metadata run.
