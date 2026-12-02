# Ringkasan Proyek: Perbandingan SMF, PSMF, dan IPSMF pada Derau Salt-and-Pepper

Dokumen ini menjelaskan keseluruhan arsitektur, alur data, algoritme, konvensi penamaan, cara eksekusi, serta catatan penting (*pitfalls*) pada proyek Pengolahan Citra Digital (PCD) ini agar agen AI maupun kontributor baru dapat langsung memahami dan bekerja di repositori ini tanpa salah asumsi.

---

## 1. Ringkasan Proyek

Proyek ini adalah eksperimen pemulihan citra untuk membandingkan tiga metode reduksi derau impuls **Salt-and-Pepper**:
1. **SMF** (*Standard Median Filter*) — *baseline* tanpa detektor.
2. **PSMF** (*Progressive Switching Median Filter*) — Wang & Zhang (1999).
3. **IPSMF** (*Improved Progressive Switching Median Filter*) — Boo, Ibrahim & Toh (2009), DOI `10.1109/ICFCC.2009.87`.

Proyek menggunakan **3 halaman tulisan tangan IAM** (`2479 × 3542`, grayscale 8-bit, mode `'L'`, NumPy `uint8`). Selain baseline awal (`512 × 512`, derau `30%`, `seed=42`, rasio salt:pepper `25:75`, `50:50`, `75:25`), pipeline versi revisi ini dikonfigurasi untuk:
- **Cropping 1:1 bebas header & footer berukuran `> 1024`** (`src/crop/crop_tulisan.py`, default `--sizes 1920` di `dataset/hasil_crop_multi/size_1920/`).
- **Dua tingkat persentase derau (`30%` dan `60%`) × 3 rasio (`25:75`, `50:50`, `75:25`)** sebagai default pada `src/generator_derau/generator_derau.py`.
- **Ukuran *window* seragam (`--window`)** di SMF, PSMF, dan IPSMF (default `3`, ganjil `>= 3`), serta konfigurasi threshold *Good Pixels* (`--gp`, default `5`) pada IPSMF (`+ metrik rata-rata/minimum tetangga bersih`).
- **Evaluasi PSNR, SSIM, dan MSE** (`evaluasi/evaluasi.py`) serta **batch evaluator CSV** (`evaluasi/batch_evaluasi.py`).

### Pembaruan Terbaru (Ringkasan Kapabilitas & Status Verifikasi)
1. **Cropping 1:1 `1920 × 1920` (`src/crop/crop_tulisan.py`)**: Otomatis mendeteksi garis pembatas formulir atas/bawah dan *bounding box* tulisan tangan tanpa *resize*/binarisasi. Default `--sizes 1920` (tersimpan di `dataset/hasil_crop_multi/size_1920/`, terverifikasi visual bebas header & footer lewat `size_1920/bukti/*_lokasi.jpg`).
2. **Generator Derau `30%` & `60%` (`src/generator_derau/generator_derau.py`)**: Default `--noise-rates` menjadi `[30, 60]`, otomatis menguji kedua persentase pada 3 rasio `25_75`, `50_50`, `75_25` secara berpasangan; mendukung `--recursive` untuk folder `hasil_crop_multi`.
3. **SSIM Pure NumPy & Rekap Batch (`evaluasi/evaluasi.py`, `evaluasi/batch_evaluasi.py`)**: Menambahkan `compute_ssim` (Wang et al., 2004; konvolusi Gaussian 2D *separable* 11×11 $\sigma=1.5$) dan skrip ekspor rekap CSV (`MSE berubah`, `MSE global`, `PSNR`, `SSIM`).
4. **Window Seragam & Konfigurasi `GP` (`smf.py`, `psmf.py`, `ipsmf.py`)**: Ketiga filter mendukung `--window` yang sama (`WD = WF = window`, default `3`); IPSMF mendukung `--gp` (default `5`), opsional `--adaptive-wd` / `--wd` / `--wf`, dan mencatat `resolved_pixels`, `avg_clean_neighbors_used`, `min_clean_neighbors_used`, serta `wd_mode`. `psmf.py` juga menulis `metadata_psmf.csv`.
5. **Status Verifikasi**: Unit test `src.ipsmf.test_ipsmf` (**8/8 OK**) dan `evaluasi.test_evaluasi` (**14/14 OK**), serta *smoke test* memastikan `generator_derau` (`30% & 60% × 3 rasio` pada `1920×1920` = 18 citra), `--window 3`, `--gp 3`, dan `batch_evaluasi.py` (PSNR & SSIM) berjalan tanpa error.

---

## 2. Lingkungan & Dependensi

Sesuai `requirements.txt`:
- `Pillow>=11.2.1,<13`
- `numpy>=2.2.6,<3`

> **Catatan:** Proyek ini wajib **pure NumPy + Pillow** (tanpa OpenCV, SciPy, atau scikit-image). Jalankan semua perintah dari root repositori (`d:\File Gwejh\SEMESTER 5\PCD\snp`).

---

## 3. Struktur Direktori Aktual

```text
snp/
├── requirements.txt
├── PROJECT_OVERVIEW.md                 # Dokumen ini
├── dataset/
│   ├── original/                       # 3 halaman penuh IAM (2479x3542, grayscale L)
│   │   ├── e01-014.png
│   │   ├── e01-018.png
│   │   └── e01-059.png
│   ├── hasil_crop/                     # Baseline 512x512 awal (manual_visual_review)
│   │   ├── e01-014_x700_y1050_512x512.png
│   │   ├── e01-018_x700_y1200_512x512.png
│   │   ├── e01-059_x700_y1100_512x512.png
│   │   ├── metadata_crop.csv
│   │   ├── preview_crop.jpg
│   │   └── bukti/
│   ├── hasil_crop_multi/               # Crop deterministik 1:1 >1024 (1920x1920)
│   │   ├── metadata_crop.csv           # Koordinat crop, bounding box, ukuran, SHA-256
│   │   └── size_1920/ (+ bukti/)       # Bebas teks header, garis formulir, & footer
│   └── citra_berderau/                 # Baseline derau 30% seed=42 (25_75, 50_50, 75_25)
│       ├── metadata_derau.csv
│       ├── README.md                   # Penjelasan historis
│       └── {25_75,50_50,75_25}/        # *_derau.png, *_mask_injeksi.png, *_mask_berubah.png
├── src/
│   ├── crop/
│   │   └── crop_tulisan.py             # Cropping deterministik 1:1 (default 1920x1920)
│   ├── generator_derau/
│   │   ├── generator_derau.py          # Generator derau berpasangan (default 30% & 60%)
│   │   └── README.md                   # Dokumentasi historis
│   ├── smf/
│   │   ├── smf.py                      # Standard Median Filter (--window ganjil >= 3)
│   │   └── README.md                   # Catatan historis SMF
│   ├── psmf/
│   │   └── psmf.py                     # Progressive Switching Median Filter (--window, CSV)
│   └── ipsmf/
│       ├── ipsmf.py                    # Improved PSMF (--window, --gp, metrik mean)
│       └── test_ipsmf.py               # 8 unit test IPSMF
├── hasil/                              # Citra hasil pemulihan (restored) per metode/eksperimen
│   ├── smf/{25_75,50_50,75_25}/        # + metadata_smf.csv & README.md
│   ├── psmf/{25_75,50_50,75_25}/       # baseline (run baru menulis metadata_psmf.csv)
│   └── ipsmf/{25_75,50_50,75_25}/      # + metadata_ipsmf.csv
├── mask_deteksi/                       # Mask biner (255=ditandai, 0=tidak)
│   ├── smf/{25_75,50_50,75_25}/        # PERHATIAN: berisi mask output != input, BUKAN detektor
│   ├── psmf/{25_75,50_50,75_25}/       # Nama file: *_seed42_derau.png
│   └── ipsmf/{25_75,50_50,75_25}/      # Nama file: *_seed42_derau_mask_deteksi.png
└── evaluasi/
    ├── .gitignore
    ├── evaluasi.py                     # Evaluator pasangan tunggal: MSE, PSNR, SSIM (pure NumPy)
    ├── batch_evaluasi.py               # Evaluator batch: ekspor rekap CSV semua kombinasi
    ├── test_evaluasi.py                # 14 unit test evaluator & SSIM
    └── README.md                       # Catatan historis evaluator
```

### Daftar Crop Bersih
**Baseline (`dataset/hasil_crop/metadata_crop.csv`):**
| `crop_id` | `page_id` | Posisi `(x, y)` | Ukuran | `selection_method` |
|---|---|---|---|---|
| `e01-014_x700_y1050_512x512` | `e01-014` | `(700, 1050)` | `512×512` | `manual_visual_review` |
| `e01-018_x700_y1200_512x512` | `e01-018` | `(700, 1200)` | `512×512` | `manual_visual_review` |
| `e01-059_x700_y1100_512x512` | `e01-059` | `(700, 1100)` | `512×512` | `manual_visual_review` |

**Crop `1920×1920` Bebas Header & Footer (`dataset/hasil_crop_multi/metadata_crop.csv`):**
| `crop_id` | `page_id` | Ukuran | Posisi `(x, y)` | Bounding Box Tulisan `(x0,y0)-(x1,y1)` |
|---|---|---:|---|---|
| `e01-014_x247_y585_1920x1920` | `e01-014` | `1920` | `(247, 585)` | `(334,708)-(2080,1899)` |
| `e01-018_x275_y639_1920x1920` | `e01-018` | `1920` | `(275, 639)` | `(343,714)-(2128,2258)` |
| `e01-059_x315_y587_1920x1920` | `e01-059` | `1920` | `(315, 587)` | `(369,751)-(2181,1946)` |

> **Catatan ukuran `1920 × 1920`:** Area aman di antara garis pembatas formulir atas (`y ≈ 555–609`) dan bawah (`y ≈ 2792–2796`) memiliki lebar efektif `2179 px` dan tinggi `2127–2177 px`. Ukuran **`1920 × 1920`** (`> 1024`) menangkap 100% paragraf tulisan tangan seluruh halaman tanpa menyentuh teks cetak header, garis pembatas formulir, ataupun bagian tanda tangan footer.

#### Benchmark Waktu & Memori Pure NumPy (`e01-014`, derau 30%, rasio 50:50, `window=3`)
| Ukuran 1:1 | Total Piksel | SMF (`w=3`) | PSMF (`WD=3, WF=3`) | IPSMF (`GP=5, WF=3`) |
|---|---:|---|---|---|
| `256 × 256` | 0,07 MP | `0,01 dtk` / `1,8 MB` | `0,14 dtk` / `7,2 MB` | `0,26 dtk` / `9,3 MB` |
| `512 × 512` | 0,26 MP | `0,03 dtk` / `7,1 MB` | `0,62 dtk` / `28,6 MB` | `0,87 dtk` / `31,0 MB` |
| `1024 × 1024` | 1,05 MP | `0,10 dtk` / `28,4 MB` | `2,09 dtk` / `114,3 MB` | `3,38 dtk` / `123,8 MB` |
| `1536 × 1536` | 2,36 MP | `0,20 dtk` / `63,8 MB` | `5,09 dtk` / `257,2 MB` | `8,35 dtk` / `278,4 MB` |
| `1920 × 1920` | 3,69 MP | `0,34 dtk` / `99,6 MB` | `7,73 dtk` / `401,8 MB` | `10,97 dtk` / `435,0 MB` |

> Karena `_masked_median` membentuk array jendela `(H, W, w²)` bertipe `float32`, memori bertambah kuadratik terhadap ukuran jendela (`w=5` ≈ 2,8× memori `w=3`). Pada derau 50%, IPSMF juga memicu `WD=5` secara adaptif (`RE > 0,25`).

---

## 4. Alur Pipeline & Detail Tiap Modul

```text
dataset/original/*.png
   │  [src/crop/crop_tulisan.py]  (default --sizes 1920)
   ▼
dataset/hasil_crop_multi/size_1920/*.png  (atau baseline dataset/hasil_crop/*.png)
   │  [src/generator_derau/generator_derau.py --seed 42 --recursive]  (default 30% & 60% x 3 rasio)
   ▼
dataset/citra_berderau_multi/.../noise_{30,60}/{25_75,50_50,75_25}/*_derau.png
   │
   ├──► src/smf/smf.py --window W                 ──► hasil*/smf_wW/ + mask_deteksi*/smf_wW/
   ├──► src/psmf/psmf.py --window W               ──► hasil*/psmf_wW/ + mask_deteksi*/psmf_wW/
   └──► python -m src.ipsmf.ipsmf --window W --gp G ──► hasil*/ipsmf_wW_gpG/ + mask_deteksi*/ipsmf_wW_gpG/
                                                         │
                                                         ▼
   [evaluasi/evaluasi.py] (1 pasangan) atau [evaluasi/batch_evaluasi.py] (rekap CSV PSNR & SSIM)
```

### 4.1. Cropping 1:1 (`src/crop/crop_tulisan.py`)
- **Fungsi inti:** `detect_handwriting_bbox(arr)` dan `compute_square_crop(bbox, safe_bounds, size)`.
- **Cara kerja:** mendeteksi garis pembatas horizontal formulir IAM (`(arr < 200).sum(axis=1) > w * 0.4`), menetapkan margin aman (`+30 px` dari garis atas/bawah, `150 px` kiri/kanan), mendeteksi *bounding box* tinta (`roi < 180`), lalu memotong area `size × size` (default `1920 × 1920`) terpusat tanpa *resize* atau binarisasi.
- **Output:** PNG mode `'L'` per subfolder `size_<N>/`, gambar bukti kotak merah di `size_<N>/bukti/*_lokasi.jpg`, serta `metadata_crop.csv`. Menolak menimpa `--output` yang sudah ada.

### 4.2. Generator Derau (`src/generator_derau/generator_derau.py`)
- **Fungsi inti:** `buat_derau(citra, seed_crop, noise_percent=30)` (input 2D `uint8`, `noise_percent` `1..99`).
- **Mekanisme injeksi berpasangan:**
  - Jumlah piksel: `(citra.size * noise_percent + 50) // 100`.
  - `seed_crop` diturunkan per file via SHA-256 (`f'{args.seed}\0{path.name}'`) dengan `np.random.default_rng(seed_crop)` (`PCG64`).
  - Ketiga rasio (`25_75`, `50_50`, `75_25`) memakai urutan posisi acak yang identik (salt mengambil awalan, pepper sisanya).
- **Opsi & Default:**
  - Default `--noise-rates` bila tidak diisi adalah **`[30, 60]`** (diuji di 3 rasio `25_75`, `50_50`, `75_25`). Gunakan `--noise-rates 30` bila ingin menjalankan 1 persentase saja.
  - `--recursive`: memindai `*.png` di subfolder (mengabaikan `bukti/` dan file output derau/mask).
  - Mode legacy (`noise_rates == [30]` dan `not --recursive`) mempertahankan struktur `<output>/<rasio>/`; mode multi (`[30, 60]` atau `--recursive`) memakai `<output>/<rel_parent>/noise_<rate>/<rasio>/`.
- **Metadata:** `metadata_derau.csv` mencatat `crop_size` dan `noise_percent`.

### 4.3. Standard Median Filter (`src/smf/smf.py`)
- **Fungsi inti:** `smf_filter(image, window=3)` → `(result, result != image)`.
- **Parameter CLI:** `--window` (bilangan ganjil `>= 3`, default `3`). Jika `--output` / `--mask_output` tidak diisi, memakai `smf` (bila `window=3`) atau `smf_w<W>`.
- **Peringatan Kritis Mask SMF:** SMF **tidak memiliki detektor derau**. `mask_deteksi/smf*` berisi mask perubahan akibat filter (`output != input`), **bukan** prediksi piksel rusak.

### 4.4. Progressive Switching Median Filter (`src/psmf/psmf.py`)
- **Referensi:** Z. Wang & D. Zhang (1999).
- **Fungsi publik:** `detect_impulses(image, WD=3, ND=3, TD=50)`, `restore_image(image, mask, WF=3, max_iter=100, return_info=False)`, `psmf_filter(image, WD=3, WF=3, ND=3, TD=50, return_info=False)`.
- **Parameter CLI:** `--window` (ganjil `>= 3`, default `3`) menyamakan `WD = WF = window` agar seragam dengan SMF & IPSMF; `--wd`/`--wf` tersedia sebagai override opsional, ditambah `--nd` (default `3`) dan `--td` (default `50`). Parameter non-default otomatis memakai folder tag `psmf_w<W>` atau `psmf_wd<WD>_wf<WF>`.
- **Metadata:** menulis `metadata_psmf.csv` (`file, WD, WF, ND, TD, detected_pixels, fallback_used, total_pixels`).
- **Ketergantungan lintas modul:** Helper `_windows`, `_local_median`, dan `_masked_median` diimpor langsung oleh `src/ipsmf/ipsmf.py`.

### 4.5. Improved Progressive Switching Median Filter (`src/ipsmf/ipsmf.py`)
- **Referensi:** Boo, Ibrahim & Toh (2009), DOI `10.1109/ICFCC.2009.87`.
- **Fungsi publik:**
  - `detect_impulses(image, WD=None)`: bila `WD=None`, memakai mode adaptif (`RE` dengan `TI=40`, `WD=3` jika `RE<=0.25` else `5`, `TD=65-50*RE`, `ND=3`). Bila `WD` diisi (ganjil `>= 3`), memakai mode `'override'`.
  - `restore_image(image, mask, WF=3, GP=5, max_iter=100)`: validasi `WF` ganjil `>= 3` dan `1 <= GP <= WF*WF - 1`. Memulihkan piksel dengan `(median + mean) / 2` bila tetangga bersih `>= GP`, tanpa pembesaran jendela fallback.
  - `ipsmf_filter(image, GP=5, WF=3, WD=None, max_iter=100, return_info=False)`.
- **Metrik analisis `GP` & stabilitas `mean` di `metadata_ipsmf.csv`:**
  - `resolved_pixels`, `unresolved_pixels`, `stop_reason` (`complete`/`no_progress`/`max_iter`)
  - `avg_clean_neighbors_used` dan `min_clean_neighbors_used` pada piksel yang dipulihkan (untuk menganalisis trade-off antara keandalan komponen `mean` terhadap outlier/false-negative vs jumlah piksel yang gagal pulih).
- **Parameter CLI:** `--window` (default `3`) menyamakan `WD = WF = window` agar konsisten dengan SMF & PSMF; `--gp`/`--GP` (default `5`, dapat diubah `1..WF²-1`); `--adaptive-wd` untuk mengaktifkan mode `WD` adaptif; `--wd`/`--wf` sebagai override opsional; `--max_iter` (default `100`). Tag folder otomatis: `ipsmf` (default) atau `ipsmf_w<W>_gp<GP>` / `ipsmf_gp<GP>_wf<WF>...`.

### 4.6. Evaluasi & Batch Evaluator (`evaluasi/evaluasi.py`, `evaluasi/batch_evaluasi.py`)
- **Evaluasi tunggal (`evaluasi/evaluasi.py`):**
  - `compute_ssim(img_a, img_b)`: **SSIM pure NumPy** (Wang et al., 2004; $L=255$, $C_1=(0.01\cdot 255)^2$, $C_2=(0.03\cdot 255)^2$, jendela Gaussian 11×11 $\sigma=1.5$ dengan konvolusi 2D *separable* valid pada `float64`). Membutuhkan ukuran minimal `11×11`.
  - `evaluate_pair(clean, noisy, restored)`: menghitung `jumlah_piksel_berubah` (`noisy != clean`), `mse_berubah_*`, `mse_global_*`, `psnr_global_*_db`, serta `ssim_global_input` dan `ssim_global_hasil` (`None`/`NA` jika dimensi `< 11×11`).
- **Batch evaluator (`evaluasi/batch_evaluasi.py`):**
  - Memindai semua subfolder run di `--results-root` (`hasil/`), mencocokkan setiap `*_derau.png` dengan file `noisy` ber-path relatif identik di `--noisy-dir` dan file `clean` di `--clean-dir` berdasarkan `(crop_id, crop_size)`. Nilai `noise_percent` diekstrak dari path `noisy_path` (dari segmen folder `noise_<P>` jika ada, atau default `30`), sehingga tetap akurat meskipun `--noisy-dir` diarahkan langsung ke subfolder `noise_<P>`.
  - Mengekspor rekap ke CSV (`--output`, default `evaluasi/rekap_evaluasi.csv`; gunakan `--overwrite` untuk menimpa) dengan kolom: `run_name, metode, parameter, crop_id, crop_size, noise_percent, rasio, seed, jumlah_piksel_berubah, mse_berubah_input, mse_global_input, psnr_global_input_db, ssim_global_input, mse_berubah_hasil, mse_global_hasil, psnr_global_hasil_db, ssim_global_hasil, metric_note, clean_path, noisy_path, restored_path`.

---

## 5. Perintah CLI & Pengujian

Jalankan semua perintah dari root proyek (`d:\File Gwejh\SEMESTER 5\PCD\snp`):

```powershell
# 1. Instalasi dependensi
python -m pip install -r requirements.txt

# 2. Crop 1:1 bebas header & footer (default 1920x1920 di dataset/hasil_crop_multi)
python src/crop/crop_tulisan.py

# 3. Generate derau (default 30% & 60% pada 3 rasio salt:pepper)
python src/generator_derau/generator_derau.py `
  --input dataset/hasil_crop_multi `
  --output dataset/citra_berderau_multi `
  --seed 42 --recursive
python src/generator_derau/generator_derau.py --seed 42 --noise-rates 30

# 4. Jalankan filter dengan window seragam & variasi threshold GP pada IPSMF
python src/smf/smf.py --window 3
python src/psmf/psmf.py --window 3
python -m src.ipsmf.ipsmf --window 3 --gp 5

# Contoh variasi window=5 atau GP=3 (otomatis ke subfolder baru)
python src/smf/smf.py --window 5
python src/psmf/psmf.py --window 5
python -m src.ipsmf.ipsmf --window 3 --gp 3
python -m src.ipsmf.ipsmf --window 5 --gp 5

# 5. Evaluasi satu pasangan atau batch CSV (baseline & multi-ukuran/multi-derau)
python -B evaluasi/evaluasi.py `
  --clean dataset/hasil_crop/e01-014_x700_y1050_512x512.png `
  --noisy dataset/citra_berderau/50_50/e01-014_x700_y1050_512x512_seed42_derau.png `
  --restored hasil/psmf/50_50/e01-014_x700_y1050_512x512_seed42_derau.png

python -B evaluasi/batch_evaluasi.py --output evaluasi/rekap_evaluasi.csv --overwrite
python -B -m evaluasi.batch_evaluasi `
  --clean-dir dataset/hasil_crop_multi `
  --noisy-dir dataset/citra_berderau_multi `
  --results-root hasil_multi `
  --output evaluasi/rekap_multi.csv --overwrite

# 6. Unit test
python -m unittest src.ipsmf.test_ipsmf
python -B -m unittest evaluasi.test_evaluasi
```

> **Catatan impor modul:** `src/ipsmf/ipsmf.py` mengimpor `src.psmf.psmf`, dan `evaluasi/batch_evaluasi.py` mengimpor `evaluasi.evaluasi`. Pastikan bekerja dari root proyek (atau jalankan dengan `python -m src.ipsmf.ipsmf` / `python -B evaluasi/batch_evaluasi.py` karena Python menambahkan root/script path secara tepat).

---

## 6. Konvensi, Perbedaan Antar Modul & Pitfalls untuk AI

1. **Perbedaan penamaan file di `mask_deteksi/`:**
   - `mask_deteksi/smf*/.../e01-..._derau.png` (ingat: ini mask `output != input`, bukan detektor!)
   - `mask_deteksi/psmf*/.../e01-..._derau.png`
   - `mask_deteksi/ipsmf*/.../e01-..._derau_mask_deteksi.png` (memiliki sufiks `_mask_deteksi`)
2. **Proteksi timpa folder tidak seragam:**
   - `crop_tulisan.py`, `generator_derau.py`, `smf.py`, `ipsmf.py`, dan `batch_evaluasi.py` (kecuali `--overwrite`) **menolak menimpa** output yang sudah ada.
   - `psmf.py` memakai `os.makedirs(..., exist_ok=True)` dan **menimpa** isi folder output yang sama jika `--output` diarahkan ke folder eksisting.
3. **Konvensi biner mask:** Nilai `255` = `True` / ditandai; `0` = `False`.
4. **Larangan kebocoran data (*data leakage*):** Filter hanya boleh membaca `*_derau.png`, tidak boleh mengakses `hasil_crop*`, `*_mask_injeksi.png`, atau `*_mask_berubah.png`.
5. **Dokumentasi subfolder historis:** File `README.md` di `src/generator_derau/`, `src/smf/`, `dataset/citra_berderau/`, dan `evaluasi/` masih merujuk beberapa path lama sebelum reorganisasi. Gunakan `PROJECT_OVERVIEW.md` ini dan argumen default kode `.py` sebagai acuan utama.
