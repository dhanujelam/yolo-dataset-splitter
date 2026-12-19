# Dataset Splitter for Annotation

A production-quality Python tool that reorganizes a large image dataset into
annotator-ready batches. Designed to handle **120,000+ images** reliably.

---

## What It Does

1. **Scans** all class sub-folders (e.g. `fire/`, `smoke/`, …) inside a source
   directory and collects every supported image.
2. **Shuffles** the entire image list deterministically (reproducible via a
   fixed random seed).
3. **Distributes** images as evenly as possible among *N* annotators — the
   difference between any two annotators is at most **1 image**.
4. **Splits** each annotator's share into fixed-size batches
   (default: 1,500 images per split).
5. **Copies** files into the output tree while preserving metadata
   (`shutil.copy2`). The original dataset is **never** modified.
6. **Resolves** duplicate filenames across class folders automatically
   (`image.jpg` → `image_1.jpg` → `image_2.jpg` …).
7. **Reports** a detailed per-person, per-split summary on completion.

---

## Output Folder Structure

```
annotation_dataset/
├── Person_1/
│   ├── Split_1/          # up to 1,500 images
│   ├── Split_2/
│   └── ...
├── Person_2/
│   ├── Split_1/
│   └── ...
...
└── Person_10/
    ├── Split_1/
    └── ...
```

Each `Split_*` folder contains **flat image files** — no class sub-folders.

---

## Supported Image Extensions

`.jpg` `.jpeg` `.png` `.bmp` `.webp` `.tif` `.tiff`

Detection is **case-insensitive** (`.JPG`, `.Png`, etc. are all accepted).

---

## Installation

### Prerequisites

* Python ≥ 3.9

### Steps

```bash
# Clone / download the project
cd dataset-splitter

# (Optional) create a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Configuration

Open `split_dataset.py` and edit the variables at the top:

```python
SOURCE_DIR      = r"C:\path\to\organized_dataset"
OUTPUT_DIR      = r"C:\path\to\annotation_dataset"
NUM_PEOPLE      = 10      # number of annotators
IMAGES_PER_SPLIT = 1500   # images per batch
RANDOM_SEED     = 42      # for reproducibility
```

That's it — everything else is automatic.

---

## Running the Script

```bash
python split_dataset.py
```

You will see:

1. A per-class image count.
2. A live **tqdm** progress bar while images are copied.
3. A detailed summary table at the end.

---

## Example Output

```
Scanning dataset…

Found:
  fire                           30,512
  smoke                          28,341
  both_fire_and_smoke            31,192
  neither_fire_or_smoke          32,004
  TOTAL                          122,049

Shuffling with seed=42 …
Distributing 122,049 images among 10 annotators …
  Distribution range: 12,204 – 12,205 images per person

Creating folders & copying images…

Copying images: 100%|████████████████████| 122049/122049 [03:21<00:00, 606.12img/s]

============================================================
  SUMMARY
============================================================

Source dataset:
  fire                           30,512
  smoke                          28,341
  both_fire_and_smoke            31,192
  neither_fire_or_smoke          32,004
  TOTAL                          122,049

──────────────────────────────────────────────────────
  Person_1  —  12,205 images
──────────────────────────────────────────────────────
    Split_1              1,500
    Split_2              1,500
    ...
    Split_9              205

...

──────────────────────────────────────────────────────
  Images copied   : 122,049
  Time elapsed    : 201.3 s

============================================================
  Finished Successfully ✓
============================================================
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `No sub-folders found` | Ensure `SOURCE_DIR` points to the directory that *contains* the class folders (`fire/`, `smoke/`, …), not to a parent. |
| `No images found` | Verify that the class folders contain files with a supported extension. |
| `WARNING: Could not copy …` | The script skips broken files and continues. Check file permissions or disk space. |
| `PermissionError` on output | Run the terminal as Administrator, or choose a writable `OUTPUT_DIR`. |
| Progress bar is slow | Copying 120K+ files is I/O-bound. Using an SSD dramatically improves speed. |

---

## Performance Notes

* **I/O-bound**: The bottleneck is disk I/O, not CPU. An SSD can be 3–5× faster
  than an HDD for this workload.
* **Memory**: Only file *paths* are held in memory (a few MB even for 200K+
  images). Pixel data is never loaded.
* **Single pass**: The source directory is scanned exactly once; files are never
  re-enumerated.
* **`shutil.copy2`**: Preserves file timestamps and metadata.
* **Deterministic**: Running the script twice with the same seed produces the
  same file distribution (though duplicate-rename suffixes are stable too).

---

## License

MIT License — see [LICENSE](LICENSE).
