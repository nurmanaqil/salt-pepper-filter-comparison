# Ringkasan Proyek: Perbandingan SMF, PSMF, dan IPSMF pada Derau Salt-and-Pepper

Dokumen ini menjelaskan keseluruhan arsitektur, alur data, algoritme, konvensi penamaan, cara eksekusi, serta catatan penting (*pitfalls*) pada proyek Pengolahan Citra Digital (PCD) ini agar agen AI maupun kontributor baru dapat langsung memahami dan bekerja di repositori ini tanpa salah asumsi.

---

## 1. Ringkasan Proyek

Proyek ini adalah eksperimen pemulihan citra untuk membandingkan tiga metode reduksi derau impuls **Salt-and-Pepper**:
1. **SMF** (*Standard Median Filter*) — *baseline* tanpa detektor.
2. **PSMF** (*Progressive Switching Median Filter*) — Wang & Zhang (1999).
3. **IPSMF** (*Improved Progressive Switching Median Filter*) — Boo, Ibrahim & Toh (2009), DOI `10.1109/ICFCC.2009.87`.

Proyek menggunakan **3 halaman tulisan tangan IAM** (`2479 × 3542`, grayscale 8-bit, mode `'L'`, NumPy `uint8`). Selain baseline awal (`512 × 512`, derau `30%`, `seed=42`, rasio salt:pepper `25:75`, `50:50`, `75:25`), pipeline sekarang mendukung:
- **Cropping multi-ukuran 1:1** (`src/crop/crop_tulisan.py`, default `--sizes 512 1024`).
- **Variasi persentase derau** (`--noise-rates`, default `[30]`) pada `src/generator_derau/generator_derau.py`.
- **Variasi parameter filter**: `--window` pada SMF; `--wd` & `--wf` pada PSMF (`+ metadata_psmf.csv`); `--gp`, `--wf`, & opsional `--wd` pada IPSMF (`+ metrik rata-rata/minimum tetangga bersih`).
- **Evaluasi MSE, PSNR, dan SSIM** (`evaluasi/evaluasi.py`) serta **batch evaluator CSV** (`evaluasi/batch_evaluasi.py`).

### Pembaruan Terbaru (Ringkasan Kapabilitas & Status Verifikasi)
1. **Cropping 1:1 Multi-Ukuran (`src/crop/crop_tulisan.py`)**: Otomatis mendeteksi *bounding box* tulisan tangan di dalam garis pembatas formulir IAM tanpa *resize*/binarisasi. Default `--sizes 512 1024` (tersimpan di `dataset/hasil_crop_multi/`, terverifikasi visual lewat `size_1024/bukti/*_lokasi.jpg`).
2. **Generator Derau Multi-Persentase (`src/generator_derau/generator_derau.py`)**: Mendukung `--noise-rates` (alias `--noise-percent`, default `[30]`) dan `--recursive` untuk folder `hasil_crop_multi`, mempertahankan injeksi berpasangan antar rasio dan mode *legacy* tanpa mengubah hasil `seed=42`.
3. **SSIM Pure NumPy & Rekap Batch (`evaluasi/evaluasi.py`, `evaluasi/batch_evaluasi.py`)**: Menambahkan `compute_ssim` (Wang et al., 2004; konvolusi Gaussian 2D *separable* 11×11 $\sigma=1.5$) dan skrip ekspor rekap CSV lintas kombinasi (`MSE berubah`, `MSE global`, `PSNR`, `SSIM`).
4. **Konfigurasi `GP` & Stabilitas `mean` IPSMF (`src/ipsmf/ipsmf.py`)**: `--gp`, `--wf`, dan opsional `--wd` override dapat diatur via CLI; `metadata_ipsmf.csv` kini mencatat `resolved_pixels`, `avg_clean_neighbors_used`, `min_clean_neighbors_used`, dan `wd_mode`.
5. **Variasi `window size` & Metadata Seragam (`smf.py`, `psmf.py`, `ipsmf.py`)**: Parameter non-default otomatis memakai tag subfolder terpisah (`smf_w<W>`, `psmf_wd<WD>_wf<WF>`, `ipsmf_gp<GP>_wf<WF>[_wd<WD>]`) agar tidak menimpa baseline, dan `psmf.py` kini menulis `metadata_psmf.csv`.
6. **Status Verifikasi**: Unit test `src.ipsmf.test_ipsmf` (**7/7 OK**) dan `evaluasi.test_evaluasi` (**14/14 OK**), serta uji regresi memastikan byte PNG generator dan array piksel keluaran SMF/PSMF/IPSMF pada konfigurasi default (`512×512`, `30%`, `seed=42`) tetap identik 100% dengan artefak baseline awal.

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
│   ├── hasil_crop_multi/               # Crop deterministik multi-ukuran (512 & 1024)
│   │   ├── metadata_crop.csv           # Koordinat crop, bounding box, ukuran, SHA-256
│   │   ├── size_512/ (+ bukti/)
│   │   └── size_1024/ (+ bukti/)
│   └── citra_berderau/                 # Baseline derau 30% seed=42 (25_75, 50_50, 75_25)
│       ├── metadata_derau.csv
│       ├── README.md                   # Penjelasan historis
│       └── {25_75,50_50,75_25}/        # *_derau.png, *_mask_injeksi.png, *_mask_berubah.png
├── src/
│   ├── crop/
│   │   └── crop_tulisan.py             # Cropping deterministik 1:1 berbasis bounding box tulisan
│   ├── generator_derau/
│   │   ├── generator_derau.py          # Generator derau berpasangan (persentase derau fleksibel)
│   │   └── README.md                   # Dokumentasi historis
│   ├── smf/
│   │   ├── smf.py                      # Standard Median Filter (--window ganjil >= 3)
│   │   └── README.md                   # Catatan historis SMF
│   ├── psmf/
│   │   └── psmf.py                     # Progressive Switching Median Filter (--wd, --wf, CSV)
│   └── ipsmf/
│       ├── ipsmf.py                    # Improved PSMF (--gp, --wf, --wd override, metrik mean)
│       └── test_ipsmf.py               # 7 unit test IPSMF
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

**Multi-Ukuran (`dataset/hasil_crop_multi/metadata_crop.csv`):**
| `crop_id` | `page_id` | Ukuran | Posisi `(x, y)` | Bounding Box Tulisan `(x0,y0)-(x1,y1)` |
|---|---|---:|---|---|
| `e01-014_x951_y1047_512x512` | `e01-014` | `512` | `(951, 1047)` | `(334,708)-(2080,1899)` |
| `e01-014_x695_y791_1024x1024` | `e01-014` | `1024` | `(695, 791)` | `(334,708)-(2080,1899)` |
| `e01-018_x979_y1230_512x512` | `e01-018` | `512` | `(979, 1230)` | `(343,714)-(2128,2258)` |
| `e01-018_x723_y974_1024x1024` | `e01-018` | `1024` | `(723, 974)` | `(343,714)-(2128,2258)` |
| `e01-059_x1019_y1092_512x512` | `e01-059` | `512` | `(1019, 1092)` | `(369,751)-(2181,1946)` |
| `e01-059_x763_y836_1024x1024` | `e01-059` | `1024` | `(763, 836)` | `(369,751)-(2181,1946)` |

> **Catatan ukuran maksimal:** Tinggi area tulisan tangan di antara garis pembatas formulir pada `e01-014` (`1192 px`) dan `e01-059` (`1196 px`) membatasi ukuran persegi murni tulisan tangan di angka **1024 × 1024** agar tetap padat tulisan dan bebas garis/teks cetak formulir (ukuran >1024 berisiko menyertakan margin kosong besar atau garis pembatas formulir).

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
   │  [src/crop/crop_tulisan.py --sizes 512 1024]
   ▼
dataset/hasil_crop_multi/size_{512,1024}/*.png  (atau baseline dataset/hasil_crop/*.png)
   │  [src/generator_derau/generator_derau.py --seed 42 --noise-rates ...]
   ▼
dataset/citra_berderau[_multi]/.../{25_75,50_50,75_25}/*_derau.png
   │
   ├──► src/smf/smf.py [--window W]              ──► hasil/smf[_wW]/ + mask_deteksi/smf[_wW]/
   ├──► src/psmf/psmf.py [--wd WD --wf WF]       ──► hasil/psmf[_wd..]/ + mask_deteksi/psmf[_wd..]/
   └──► python -m src.ipsmf.ipsmf [--gp GP ...]  ──► hasil/ipsmf[_gp..]/ + mask_deteksi/ipsmf[_gp..]/
                                                         │
                                                         ▼
   [evaluasi/evaluasi.py] (1 pasangan) atau [evaluasi/batch_evaluasi.py] (rekap CSV semua kombinasi)
```

### 4.1. Cropping Multi-Ukuran (`src/crop/crop_tulisan.py`)
- **Fungsi inti:** `detect_handwriting_bbox(arr)` dan `compute_square_crop(bbox, safe_bounds, size)`.
- **Cara kerja:** mendeteksi garis pembatas horizontal formulir IAM (`(arr < 200).sum(axis=1) > w * 0.4`), menetapkan margin aman (`+30 px` dari garis atas/bawah, `150 px` kiri/kanan), mendeteksi *bounding box* tinta (`roi < 180`), lalu memotong area `size × size` terpusat tanpa *resize* atau binarisasi.
- **Output:** PNG mode `'L'` per subfolder `size_<N>/`, gambar bukti kotak merah di `size_<N>/bukti/*_lokasi.jpg`, serta `metadata_crop.csv`. Menolak menimpa `--output` yang sudah ada.

### 4.2. Generator Derau (`src/generator_derau/generator_derau.py`)
- **Fungsi inti:** `buat_derau(citra, seed_crop, noise_percent=30)` (input 2D `uint8`, `noise_percent` `1..99`).
- **Mekanisme injeksi berpasangan:**
  - Jumlah piksel: `(citra.size * noise_percent + 50) // 100`.
  - `seed_crop` diturunkan per file via SHA-256 (`f'{args.seed}\0{path.name}'`) dengan `np.random.default_rng(seed_crop)` (`PCG64`).
  - Ketiga rasio (`25_75`, `50_50`, `75_25`) memakai urutan posisi acak yang identik (salt mengambil awalan, pepper sisanya).
- **Opsi baru:**
  - `--noise-rates` (mis. `--noise-rates 10 30 50`) atau `--noise-percent` (default `[30]`).
  - `--recursive`: memindai `*.png` di subfolder (mengabaikan `bukti/` dan file output derau/mask).
  - Mode legacy (`noise_rates == [30]` dan `not --recursive`) mempertahankan struktur `<output>/<rasio>/` seperti baseline awal; mode multi memakai `<output>/<rel_parent>/noise_<rate>/<rasio>/`.
- **Metadata:** `metadata_derau.csv` kini juga mencatat `crop_size` dan `noise_percent`.

### 4.3. Standard Median Filter (`src/smf/smf.py`)
- **Fungsi inti:** `smf_filter(image, window=3)` → `(result, result != image)`.
- **Parameter CLI:** `--window` (bilangan ganjil `>= 3`, default `3`). Jika `--output` / `--mask_output` tidak diisi, memakai `smf` (bila `window=3`) atau `smf_w<W>`.
- **Peringatan Kritis Mask SMF:** SMF **tidak memiliki detektor derau**. `mask_deteksi/smf*` berisi mask perubahan akibat filter (`output != input`), **bukan** prediksi piksel rusak.

### 4.4. Progressive Switching Median Filter (`src/psmf/psmf.py`)
- **Referensi:** Z. Wang & D. Zhang (1999).
- **Fungsi publik:** `detect_impulses(image, WD=3, ND=3, TD=50)`, `restore_image(image, mask, WF=3, max_iter=100, return_info=False)`, `psmf_filter(image, WD=3, WF=3, ND=3, TD=50, return_info=False)`.
- **Parameter CLI:** `--wd`/`--WD` (default `3`), `--wf`/`--WF` (default `3`), `--nd`/`--ND` (default `3`), `--td`/`--TD` (default `50`). Parameter non-default otomatis memakai folder tag `psmf_wd<WD>_wf<WF>[_nd<ND>_td<TD>]` bila `--output` tidak diisi.
- **Metadata:** run sekarang menulis `metadata_psmf.csv` (`file, WD, WF, ND, TD, detected_pixels, fallback_used, total_pixels`).
- **Ketergantungan lintas modul:** Helper `_windows`, `_local_median`, dan `_masked_median` diimpor langsung oleh `src/ipsmf/ipsmf.py`.

### 4.5. Improved Progressive Switching Median Filter (`src/ipsmf/ipsmf.py`)
- **Referensi:** Boo, Ibrahim & Toh (2009), DOI `10.1109/ICFCC.2009.87`.
- **Fungsi publik:**
  - `detect_impulses(image, WD=None)`: default `WD=None` memakai mode adaptif (`RE` dengan `TI=40`, `WD=3` jika `RE<=0.25` else `5`, `TD=65-50*RE`, `ND=3`). Jika `--wd` diberikan (ganjil `>= 3`), memakai mode `'override'`.
  - `restore_image(image, mask, WF=3, GP=5, max_iter=100)`: validasi `WF` ganjil `>= 3` dan `1 <= GP <= WF*WF - 1`. Memulihkan piksel dengan `(median + mean) / 2` bila tetangga bersih `>= GP`, tanpa pembesaran jendela fallback.
  - `ipsmf_filter(image, GP=5, WF=3, WD=None, max_iter=100, return_info=False)`.
- **Metrik analisis `GP` & stabilitas `mean` di `metadata_ipsmf.csv`:**
  - `resolved_pixels`, `unresolved_pixels`, `stop_reason` (`complete`/`no_progress`/`max_iter`)
  - `avg_clean_neighbors_used` dan `min_clean_neighbors_used` pada piksel yang dipulihkan (untuk menganalisis trade-off antara keandalan komponen `mean` terhadap outlier/false-negative vs jumlah piksel yang gagal pulih).
- **Parameter CLI:** `--gp`/`--GP` (default `5`), `--wf`/`--WF` (default `3`), `--wd`/`--WD` (default `None`), `--max_iter` (default `100`). Parameter non-default otomatis diarahkan ke `ipsmf_gp<GP>_wf<WF>[_wd<WD>]` bila `--output` tidak diisi.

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

# 2. Crop multi-ukuran 1:1 (menghasilkan dataset/hasil_crop_multi)
python src/crop/crop_tulisan.py --sizes 512 1024

# 3. Generate derau (baseline vs multi-ukuran & multi-persentase)
python src/generator_derau/generator_derau.py --seed 42
python src/generator_derau/generator_derau.py `
  --input dataset/hasil_crop_multi `
  --output dataset/citra_berderau_multi `
  --seed 42 --noise-rates 10 30 50 --recursive

# 4. Jalankan filter (contoh default & variasi parameter non-default)
python src/smf/smf.py --window 3
python src/psmf/psmf.py --wd 3 --wf 3
python -m src.ipsmf.ipsmf --gp 5 --wf 3

# Contoh variasi window size, GP, dan WD override (otomatis ke subfolder baru)
python src/smf/smf.py --window 5
python src/psmf/psmf.py --wd 5 --wf 5
python -m src.ipsmf.ipsmf --gp 3 --wf 5 --wd 5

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
