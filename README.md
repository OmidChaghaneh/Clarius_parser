# BSC - Clarius Data Processing

This project provides utilities for unpacking Clarius ultrasound data samples and creating B-mode images from the extracted RF data.

## Installation

### Prerequisites

- Python 3.7 or higher
- pip (Python package installer)

### Install Dependencies

Install all required packages using pip:

```bash
pip install -r requirements.txt
```

This will install the following dependencies:
- numpy
- pandas
- pydicom
- matplotlib
- jupyter
- ipykernel
- lzokay
- PyYAML
- scikit-learn
- scipy
- tqdm
- PyQt5
- pylibjpeg
- pylibjpeg-libjpeg
- pyjpegls

## Usage

The workflow consists of two main steps that must be executed in order:

### Step 1: Unpack Samples

First, run `0_unpack_samples.py` to extract tar archives from the sample folders:

```bash
python 0_unpack_samples.py
```

This script will:
- Find all sample folders in `data/samples` (default path)
- Extract all `.tar` files found in each sample folder
- Create `*_extracted` folders containing the unpacked data
- Validate the extracted folders and report any issues

**Optional arguments:**
- `--samples-path PATH`: Specify a custom path to the samples directory
- `--verbose`: Enable debug logging for more detailed output

**Example:**
```bash
python 0_unpack_samples.py --samples-path data/samples --verbose
```

### Step 2: Create B-mode Images

After unpacking is complete, run `1_create_bmode_images.py` to generate B-mode images from the extracted RF data:

```bash
python 1_create_bmode_images.py
```

This script will:
- Find all extracted folders (`*_extracted`) in the samples directory
- Load RF data from numpy files (`*_rf_no_tgc.npy` and/or `*_rf_tgc.npy`)
- Compute envelope using Hilbert transform
- Convert to dB scale and apply dynamic range
- Generate B-mode images and save them in `bmode_images/` subdirectories

**Optional arguments:**
- `--samples-path PATH`: Specify a custom path to the samples directory
- `--use-tgc`: Use TGC numpy file instead of no-TGC (ignored if `--create-both` is used)
- `--create-both`: Create images for both no-TGC and TGC versions (default: True)
- `--no-create-both`: Create images for only one version
- `--clip-fact FLOAT`: Clipping factor for dynamic range (default: 0.95)
- `--dyn-range FLOAT`: Dynamic range in dB (default: 50.0)
- `--frame N`: Process only a specific frame (0-indexed)
- `--all-frames`: Process all frames instead of just the first frame
- `--verbose`: Enable debug logging

**Examples:**
```bash
# Create images for both no-TGC and TGC versions (default)
python 1_create_bmode_images.py

# Process all frames instead of just the first frame
python 1_create_bmode_images.py --all-frames

# Process only frame 5
python 1_create_bmode_images.py --frame 5

# Use custom dynamic range
python 1_create_bmode_images.py --dyn-range 60.0
```

## Project Structure

```
BSC/
├── 0_unpack_samples.py          # Step 1: Unpack tar archives
├── 1_create_bmode_images.py     # Step 2: Create B-mode images
├── requirements.txt              # Python dependencies
├── data/
│   └── samples/                  # Sample data directory
│       └── <sample_name>/
│           ├── *.tar             # Tar archives to unpack
│           └── *_extracted/      # Extracted data (created by step 1)
│               ├── *.npy         # RF data files
│               └── bmode_images/ # B-mode images (created by step 2)
└── scr/
    └── clarius/                  # Clarius data processing modules
```

## Notes

- Make sure to run `0_unpack_samples.py` before `1_create_bmode_images.py`, as the B-mode image creation script requires the extracted data from the first step.
- By default, the B-mode image script processes only the first frame (frame 0) to save processing time. Use `--all-frames` to process all frames.
- The script creates both no-TGC and TGC versions of B-mode images by default, which can be disabled with `--no-create-both`.

