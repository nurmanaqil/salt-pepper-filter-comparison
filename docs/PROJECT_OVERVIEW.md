# Peta program dan hasil final

Lihat [README utama](../README.md) untuk tabel evaluasi dan perintah menjalankan program.

| Modul | Tanggung jawab |
|---|---|
| src/image_io.py | Membaca/menulis PNG grayscale 8-bit non-interlaced, memeriksa CRC |
| src/common.py | Median, padding reflect, detektor bersama, restorasi progresif sinkron |
| src/smf, src/psmf, src/ipsmf | Konfigurasi tiga keluarga filter dan CLI |
| src/filter_cli.py | Alur folder serta penyimpanan gambar, mask dan metadata |
| src/generator_derau | Generator baru random.Random; berbeda dari RNG dataset historis |
| evaluasi/evaluasi.py | MSE global/area berubah, PSNR global, SSIM Gaussian lokal |
| evaluasi/run_experiment.py | Pemrosesan antar-crop, checkpoint, resume dan rekap gabungan |
| evaluasi/laporan.py | Validasi 240 hasil dan pembuatan tabel/kolase dari run lokal lengkap |
| evaluasi/figur_ieee.py | Figur grayscale dengan font Windows; tidak mengubah metrik |
| tests/test_standard.py | Pengujian dengan data buatan di temporary directory |

Run final selesai pada 10 crop × 6 kondisi × 4 konfigurasi. Semua 60 hasil GP5
berstatus no_progress dan tetap tercakup pada rata-rata. PSMF dan GP3 masing-masing
menyelesaikan penanda pada 60 input. Nilai ini tidak mengukur keberhasilan OCR.

Data gambar dan tool additional tidak disertakan. Rekap numerik tersedia pada
[rekap_semua.csv](../experiments/standard/rekap_semua.csv), sedangkan
[ringkasan mean/SD](../experiments/laporan_final/ringkasan_mean_sd.csv) berisi 24 kelompok,
masing-masing 10 citra. Path gambar pada rekap adalah lokasi perangkat asal dan
memerlukan penyesuaian jika dipakai untuk resume/kolase pada perangkat lain.
