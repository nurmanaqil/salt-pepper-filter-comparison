# Struktur dan batas implementasi

Diperbarui 4 Desember 2026. README utama adalah acuan perintah dan path.

## Alur data

Original -> crop clean -> generator noisy -> filter -> restored -> evaluator. Metadata crop/derau tetap bersama data terkait. Path relatif dalam metadata aktif tetap valid. Path dalam arsip adalah historis, bukan konfigurasi aktif.

## Modul bersama

src/common.py berisi _windows, _local_median, _masked_median dan detect_impulses. PSMF mengimpor ulang helper untuk kompatibilitas pemanggil lama. IPSMF langsung mengimpor common; tidak mengambil mask keluaran PSMF atau generator.

## Mask

Mask generator menunjukkan injeksi/perubahan. SMF menunjukkan output != noisy (mask_perubahan). PSMF/IPSMF menunjukkan prediksi kerusakan sebelum restorasi (mask_deteksi), bukan mask piksel tertunda setelah restorasi.

## Reproduksi

config.json adalah catatan rencana, bukan konfigurasi otomatis CLI. Metadata tiap run adalah bukti parameter aktual. Hasil sebelum koreksi algoritme ada di archive, terpisah dari shared_detector_v1. Sepuluh crop baru menggunakan seed42; tidak ada klaim generalisasi lintas penulis atau signifikansi statistik.

## Batas implementasi

Penghentian saat macet atau 100 iterasi merupakan pengaman implementasi. Hasil dengan sisa bersifat parsial. Padding reflect menghitung posisi, bukan selalu piksel sumber unik; float32 dan np.rint perlu dilaporkan. GP lebih besar tidak menjamin mean lebih akurat. Evaluator memeriksa kelengkapan tiap run terhadap noisy, tetapi belum memastikan semua run wajib ada atau menggabungkan status pemulihan ke CSV.

Referensi metode: PSMF Wang–Zhang 1999 DOI 10.1109/82.749102; IPSMF Boo dkk. 2009 DOI 10.1109/ICFCC.2009.87. Dokumen historis tidak boleh dipakai sebagai petunjuk kode terbaru.

## Dataset aktif dan status

Lokasi input aktif: dataset/clean dan dataset/noisy. Folder lama dataset/eksperimen_1920 dan archive tidak dibaca secara default. Filter dan evaluasi untuk dataset baru berstatus not_run; config.json adalah satu-satunya file pada folder eksperimen aktif.
