# Clarius Parser

Utilities for unpacking Clarius ultrasound data samples and creating B-mode images.

## Installation

1. Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Running

Run both scripts in order:

### Step 1: Unpack Samples

```bash
python 0_unpack_samples.py
```

This extracts tar archives from sample folders in `data/samples/`.

### Step 2: Create B-mode Images

```bash
python 1_create_bmode_images.py
```

This generates B-mode images from the extracted RF data and saves them in `bmode_images/` folders.

## Notes

- Run `0_unpack_samples.py` first, then `1_create_bmode_images.py`
- By default, B-mode images are created for the first frame only
- Use `--all-frames` to process all frames: `python 1_create_bmode_images.py --all-frames`
