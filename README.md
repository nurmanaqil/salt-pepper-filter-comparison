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
Semua ukuran jendela harus **bilangan bulat ganjil `>= 3`** (default `3`, yaitu `3 × 3`):
- **SMF (`--window`):** Ukuran jendela median lokal satu putaran.
- **PSMF (`--wd` dan `--wf`):**
  - `--wd`: ukuran jendela pada tahap **deteksi** impuls (*Detection Window*).
  - `--wf`: ukuran jendela pada tahap **restorasi/filtering** (*Filtering Window*).
- **IPSMF (`--wf` dan opsional `--wd`):**
  - `--wf`: ukuran jendela pada tahap **restorasi** (`WF × WF`).
  - `--wd` (opsional): jika tidak diisi, jendela deteksi berjalan **adaptif** sesuai Boo et al. (2009) (`WD=3` bila estimasi derau `RE <= 0.25`, atau `WD=5` bila `RE > 0.25`). Jika `--wd` diisi, mode deteksi beralih ke `override` non-adaptif.

Jika parameter non-default digunakan tanpa menentukan `--output`, program otomatis menamai folder keluaran agar tidak menimpa baseline (contoh: `hasil/smf_w5`, `hasil/psmf_wd5_wf5`, `hasil/ipsmf_gp3_wf5_wd5`).

---

## 3. Panduan Menjalankan Program (Step-by-Step)

### Langkah 1 — Cropping 1:1 Area Tulisan Tangan
Memotong 3 halaman IAM di `dataset/original/` menjadi crop persegi 1:1 (default `512×512` dan `1024×1024`) tanpa *resize* atau binarisasi:

```powershell
python src/crop/crop_tulisan.py --sizes 512 1024
```

Output tersimpan di `dataset/hasil_crop_multi/` (`size_512/`, `size_1024/`, subfolder `bukti/`, dan `metadata_crop.csv`).

### Langkah 2 — Generate Derau Salt-and-Pepper
- **Mode baseline (30%, input `dataset/hasil_crop`, output `dataset/citra_berderau`):**
  ```powershell
  python src/generator_derau/generator_derau.py --seed 42
  ```
- **Mode multi-ukuran & multi-persentase (misal 10%, 30%, 50%):**
  ```powershell
  python src/generator_derau/generator_derau.py `
    --input dataset/hasil_crop_multi `
    --output dataset/citra_berderau_multi `
    --seed 42 --noise-rates 10 30 50 --recursive
  ```
  > Setiap tingkat persentase derau tetap berisi tiga rasio **salt:pepper** (`25_75`, `50_50`, `75_25`) dengan posisi acak berpasangan yang identik.

### Langkah 3 — Menjalankan Filter (SMF, PSMF, IPSMF)

**A. Pada input default (`dataset/citra_berderau`):**
```powershell
# Konfigurasi default (window=3, wd=3, wf=3, gp=5)
python src/smf/smf.py
python src/psmf/psmf.py
python -m src.ipsmf.ipsmf

# Contoh variasi parameter (otomatis ke folder terpisah, mis. hasil/smf_w5)
python src/smf/smf.py --window 5
python src/psmf/psmf.py --wd 5 --wf 5
python -m src.ipsmf.ipsmf --gp 3 --wf 5
python -m src.ipsmf.ipsmf --gp 5 --wf 3 --wd 5
```

**B. Pada dataset multi-ukuran & multi-derau (`dataset/citra_berderau_multi`):**
Arahkan `--input`, `--output`, dan `--mask_output` ke folder eksperimen agar struktur `size_<N>/noise_<P>/<rasio>/` tetap terjaga:

```powershell
python src/smf/smf.py `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/smf_w3 `
  --mask_output mask_deteksi_multi/smf_w3 `
  --window 3

python src/psmf/psmf.py `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/psmf_wd3_wf3 `
  --mask_output mask_deteksi_multi/psmf_wd3_wf3 `
  --wd 3 --wf 3

python -m src.ipsmf.ipsmf `
  --input dataset/citra_berderau_multi `
  --output hasil_multi/ipsmf_gp5_wf3 `
  --mask_output mask_deteksi_multi/ipsmf_gp5_wf3 `
  --gp 5 --wf 3
```

### Langkah 4 — Evaluasi Metrik (MSE, PSNR, SSIM)
- **Evaluasi satu pasangan citra:**
  ```powershell
  python -B evaluasi/evaluasi.py `
    --clean dataset/hasil_crop/e01-014_x700_y1050_512x512.png `
    --noisy dataset/citra_berderau/50_50/e01-014_x700_y1050_512x512_seed42_derau.png `
    --restored hasil/psmf/50_50/e01-014_x700_y1050_512x512_seed42_derau.png
  ```
- **Evaluasi batch seluruh kombinasi ke CSV:**
  ```powershell
  # Rekap baseline (folder hasil/)
  python -B evaluasi/batch_evaluasi.py --output evaluasi/rekap_evaluasi.csv

  # Rekap eksperimen multi-ukuran & multi-derau (folder hasil_multi/)
  python -B evaluasi/batch_evaluasi.py `
    --clean-dir dataset/hasil_crop_multi `
    --noisy-dir dataset/citra_berderau_multi `
    --results-root hasil_multi `
    --output evaluasi/rekap_multi.csv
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
