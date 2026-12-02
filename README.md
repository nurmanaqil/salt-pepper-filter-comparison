# Panduan Menjalankan Proyek: Perbandingan SMF, PSMF, dan IPSMF (Derau Salt-and-Pepper)

Proyek Pengolahan Citra Digital (PCD) untuk membandingkan kinerja **SMF** (*Standard Median Filter*), **PSMF** (*Progressive Switching Median Filter*), dan **IPSMF** (*Improved Progressive Switching Median Filter*) dalam menghilangkan derau impuls *Salt-and-Pepper* pada potongan tulisan tangan dataset IAM (grayscale 8-bit, **pure NumPy + Pillow**).

> Untuk penjelasan arsitektur lengkap, struktur metadata, rumus metrik, dan catatan teknis untuk AI/developer, lihat [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md).

---

## 1. Persiapan Lingkungan

Jalankan seluruh perintah dari folder root proyek (`d:\File Gwejh\SEMESTER 5\PCD\snp`):

```powershell
python -m pip install -r requirements.txt
```

Dependensi: `Pillow>=11.2.1,<13` dan `numpy>=2.2.6,<3`.

---

## 2. Penjelasan Parameter Eksperimen

### Apa itu `GP` pada IPSMF (`--gp`)?
**GP (*Good Pixels*)** adalah **jumlah minimum piksel tetangga yang dianggap bersih** di dalam jendela restorasi `WF × WF` agar sebuah piksel rusak boleh dipulihkan pada iterasi tersebut.

Pada tahap restorasi IPSMF (`src/ipsmf/ipsmf.py`), nilai pengganti dihitung dengan `(median + mean) / 2` dari tetangga bersih:
- Nilai default: **`GP = 5`** (pada jendela default `WF = 3`, di mana maksimal tetangga di sekitar piksel pusat ada 8 piksel). Rentang valid: `1 .. (WF² - 1)`.
- **Trade-off `GP` terhadap komponen `mean`:**
  - **`GP` tinggi (mis. `5`–`7`):** Nilai `mean` lebih stabil dan tahan terhadap *outlier* / derau yang lolos deteksi (*false-negative*), tetapi pada kepadatan derau tinggi lebih banyak piksel yang bisa gagal pulih (`unresolved_pixels` naik karena IPSMF tidak memperbesar jendela saat macet).
  - **`GP` rendah (mis. `1`–`3`):** Lebih banyak piksel berhasil dipulihkan (`unresolved_pixels` turun), tetapi `mean` dihitung dari sampel tetangga yang sangat sedikit sehingga lebih rentan menyimpang bila ada piksel rusak yang tidak terdeteksi.
- Dampak ini dicatat di `metadata_ipsmf.csv` pada kolom `resolved_pixels`, `unresolved_pixels`, `avg_clean_neighbors_used`, dan `min_clean_neighbors_used`.

### Bagaimana Variasi *Window Size* Bekerja?
Ketiga metode (**SMF**, **PSMF**, dan **IPSMF**) sekarang memakai argumen **`--window`** yang seragam (bilangan bulat ganjil `>= 3`, default `3`, yaitu `3 × 3`):
- **SMF (`--window`):** Ukuran jendela median lokal satu putaran.
- **PSMF (`--window`, opsional override `--wd`/`--wf`):** Secara default `--window` menetapkan `WD = WF = window` (ukuran jendela deteksi dan restorasi sama). `--wd` / `--wf` tetap tersedia bila ingin diatur terpisah.
- **IPSMF (`--window`, `--gp`, opsional `--wd`/`--wf`/`--adaptive-wd`):** Secara default `--window` menyamakan `WD = WF = window` agar adil dengan SMF dan PSMF. Gunakan `--adaptive-wd` bila ingin memakai mode `WD` adaptif Boo et al. (2009).

Jika parameter non-default digunakan tanpa menentukan `--output`, program otomatis menamai folder keluaran agar tidak menimpa baseline (contoh: `hasil/smf_w5`, `hasil/psmf_w5`, `hasil/ipsmf_w5_gp5`, `hasil/ipsmf_w3_gp3`).

---

## 3. Panduan Menjalankan Program (Step-by-Step)

### Langkah 1 — Cropping 1:1 Area Tulisan Tangan (`> 1024`, Tanpa Header & Footer)
Memotong 3 halaman IAM di `dataset/original/` menjadi crop persegi 1:1 ukuran default **`1920 × 1920`** (murni area tulisan tangan di antara garis pembatas formulir, tanpa header, footer, *resize*, atau binarisasi):

```powershell
python src/crop/crop_tulisan.py
```

Output tersimpan di `dataset/hasil_crop_multi/` (`size_1920/`, subfolder `bukti/`, dan `metadata_crop.csv`). Gunakan `--sizes <N>` bila ingin menguji ukuran persegi lain.

### Langkah 2 — Generate Derau Salt-and-Pepper (`30%` dan `60%` × `3 Rasio`)
- **Mode default pada crop `1920 × 1920` (otomatis `30%` & `60%`, masing-masing pada 3 rasio `25_75`, `50_50`, `75_25`):**
  ```powershell
  python src/generator_derau/generator_derau.py `
    --input dataset/hasil_crop_multi `
    --output dataset/citra_berderau_multi `
    --seed 42 --recursive
  ```
- **Mode opsional persentase khusus (misal hanya `30%` pada baseline `dataset/hasil_crop`):**
  ```powershell
  python src/generator_derau/generator_derau.py --seed 42 --noise-rates 30
  ```
  > Setiap tingkat persentase derau tetap diuji pada tiga rasio **salt:pepper** (`25_75`, `50_50`, `75_25`) dengan posisi acak berpasangan yang identik.

### Langkah 3 — Menjalankan Filter (SMF, PSMF, IPSMF)

**A. Pada dataset eksperimen (`dataset/citra_berderau_multi`, `1920 × 1920`, derau `30%` & `60%` × `3 rasio`):**
Gunakan `--window` yang sama untuk ketiga metode dan atur `--gp` pada IPSMF:

```powershell
# Contoh window=3 dan GP=5 (default)
python src/smf/smf.py `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/smf_w3 `
  --mask_output mask_deteksi_multi/smf_w3 `
  --window 3

python src/psmf/psmf.py `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/psmf_w3 `
  --mask_output mask_deteksi_multi/psmf_w3 `
  --window 3

python -m src.ipsmf.ipsmf `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/ipsmf_w3_gp5 `
  --mask_output mask_deteksi_multi/ipsmf_w3_gp5 `
  --window 3 --gp 5

# Contoh eksperimen mengubah threshold Good Pixels (GP=3) atau window=5
python -m src.ipsmf.ipsmf `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/ipsmf_w3_gp3 `
  --mask_output mask_deteksi_multi/ipsmf_w3_gp3 `
  --window 3 --gp 3
```

**B. Pada input default (`dataset/citra_berderau`):**
```powershell
python src/smf/smf.py --window 3
python src/psmf/psmf.py --window 3
python -m src.ipsmf.ipsmf --window 3 --gp 5

# Variasi window atau GP (otomatis ke subfolder baru, mis. hasil/smf_w5, hasil/ipsmf_w3_gp3)
python src/smf/smf.py --window 5
python src/psmf/psmf.py --window 5
python -m src.ipsmf.ipsmf --window 5 --gp 5
python -m src.ipsmf.ipsmf --window 3 --gp 3
```

### Langkah 4 — Evaluasi Metrik (PSNR, SSIM, dan MSE)
- **Evaluasi satu pasangan citra:**
  ```powershell
  python -B evaluasi/evaluasi.py `
    --clean dataset/hasil_crop/e01-014_x700_y1050_512x512.png `
    --noisy dataset/citra_berderau/50_50/e01-014_x700_y1050_512x512_seed42_derau.png `
    --restored hasil/psmf/50_50/e01-014_x700_y1050_512x512_seed42_derau.png
  ```
- **Evaluasi batch seluruh kombinasi ke CSV (PSNR, SSIM, MSE):**
  ```powershell
  # Rekap eksperimen multi-persentase (folder hasil_multi/)
  python -B evaluasi/batch_evaluasi.py `
    --clean-dir dataset/hasil_crop_multi `
    --noisy-dir dataset/citra_berderau_multi `
    --results-root hasil_multi `
    --output evaluasi/rekap_multi.csv

  # Rekap baseline (folder hasil/)
  python -B evaluasi/batch_evaluasi.py --output evaluasi/rekap_evaluasi.csv
  ```
  Tambahkan `--overwrite` jika ingin menimpa file CSV yang sudah ada.

### Langkah 5 — Menjalankan Unit Test
```powershell
python -m unittest src.ipsmf.test_ipsmf
python -B -m unittest evaluasi.test_evaluasi
```

---

## 4. Catatan Penting

1. **Jangan jalankan `ipsmf.py` langsung sebagai file skrip:** Gunakan `python -m src.ipsmf.ipsmf` dari root proyek karena modul ini mengimpor helper dari `src.psmf.psmf`.
2. **Proteksi timpa folder:** `crop_tulisan.py`, `generator_derau.py`, `smf.py`, dan `ipsmf.py` berhenti dengan error jika folder output sudah ada—gunakan nama `--output` baru saat mengulang run. (`psmf.py` akan menimpa jika diarahkan ke folder output yang sama.)
3. **Tentang `mask_deteksi/smf`:** SMF tidak punya tahap deteksi; mask pada folder SMF adalah perubahan akibat filter (`output != input`), bukan prediksi piksel berderau.
