"""
Utility script for creating B-mode images from extracted numpy files.

This script processes all extracted folders in the samples directory and generates
B-mode images from the RF data stored in numpy files. For each extracted folder:

1. Loads the RF data from the numpy file (rf_no_tgc.npy)
2. Computes the envelope using Hilbert transform
3. Converts to dB scale
4. Applies dynamic range and normalization
5. Saves B-mode images for each frame

Run it from the project root:

```
python create_bmode_images.py
```

Or with a custom samples path:

```
python create_bmode_images.py --samples-path data/samples
```
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Sequence

import numpy as np
from scipy.signal import hilbert
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)


def parse_args(args: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create B-mode images from extracted numpy files."
    )
    parser.add_argument(
        "--samples-path",
        type=Path,
        default=Path("data/samples"),
        help="Path to the samples directory (default: data/samples).",
    )
    parser.add_argument(
        "--use-tgc",
        action="store_true",
        help="Use TGC numpy file instead of no-TGC file (ignored if --create-both is used).",
    )
    parser.add_argument(
        "--create-both",
        action="store_true",
        default=True,
        help="Create images for both no-TGC and TGC versions (default: True).",
    )
    parser.add_argument(
        "--no-create-both",
        dest="create_both",
        action="store_false",
        help="Create images for only one version (use --use-tgc to select TGC).",
    )
    parser.add_argument(
        "--clip-fact",
        type=float,
        default=0.95,
        help="Clipping factor for dynamic range (default: 0.95).",
    )
    parser.add_argument(
        "--dyn-range",
        type=float,
        default=50.0,
        help="Dynamic range in dB (default: 50.0).",
    )
    parser.add_argument(
        "--frame",
        type=int,
        default=None,
        help="Process only a specific frame (0-indexed). If not specified, processes only the first frame (frame 0).",
    )
    parser.add_argument(
        "--all-frames",
        action="store_true",
        help="Process all frames instead of just the first frame.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args(args)


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def compute_envelope(rf_data: np.ndarray, axis: int = 1) -> np.ndarray:
    """
    Compute the envelope of RF data using Hilbert transform.
    
    Args:
        rf_data: RF data array (lines, samples, frames) or (lines, samples)
        axis: Axis along which to apply Hilbert transform (default: 1 for samples)
    
    Returns:
        Envelope of the RF data
    """
    # Apply Hilbert transform along the specified axis
    analytic_signal = np.apply_along_axis(hilbert, arr=rf_data, axis=axis)
    # Compute envelope as magnitude of analytic signal
    envelope = np.abs(analytic_signal)
    return envelope


def create_bmode_image(
    rf_data: np.ndarray,
    clip_fact: float = 0.95,
    dyn_range: float = 50.0,
) -> np.ndarray:
    """
    Create a B-mode image from RF data.
    
    Args:
        rf_data: RF data array (lines, samples) or (lines, samples, frames)
        clip_fact: Clipping factor for dynamic range
        dyn_range: Dynamic range in dB
    
    Returns:
        B-mode image as uint8 array
    """
    # Compute envelope
    envelope = compute_envelope(rf_data, axis=1)
    
    # Convert to dB scale
    # Add small epsilon to avoid log(0)
    envelope_db = 20 * np.log10(envelope + 1e-10)
    
    # Apply dynamic range clipping
    max_value = np.amax(envelope_db)
    clip_max = clip_fact * max_value
    envelope_db = np.clip(envelope_db, clip_max - dyn_range, clip_max)
    
    # Normalize to 0-255
    envelope_db -= np.amin(envelope_db)
    if np.amax(envelope_db) > 0:
        envelope_db *= 255.0 / np.amax(envelope_db)
    
    # Convert to uint8
    bmode_image = np.clip(envelope_db, 0, 255).astype(np.uint8)
    
    return bmode_image


def find_extracted_folders(samples_path: Path) -> list[Path]:
    """Find all extracted folders in the samples directory."""
    extracted_folders = []
    for sample_dir in samples_path.iterdir():
        if sample_dir.is_dir():
            for extracted_folder in sample_dir.glob("*_extracted"):
                if extracted_folder.is_dir():
                    extracted_folders.append(extracted_folder)
    return sorted(extracted_folders)


def process_extracted_folder(
    extracted_folder: Path,
    use_tgc: bool = False,
    clip_fact: float = 0.95,
    dyn_range: float = 50.0,
    frame_idx: int | None = None,
    all_frames: bool = False,
    create_both: bool = True,
) -> None:
    """
    Process a single extracted folder and create B-mode images.
    
    Args:
        extracted_folder: Path to the extracted folder
        use_tgc: Whether to use TGC numpy file instead of no-TGC (ignored if create_both=True)
        clip_fact: Clipping factor for dynamic range
        dyn_range: Dynamic range in dB
        frame_idx: Specific frame to process (None for all frames)
        all_frames: Whether to process all frames
        create_both: Whether to create both no-TGC and TGC images
    """
    # Determine which numpy files to process
    if create_both:
        # Process both no-TGC and TGC files
        numpy_patterns = ["*_no_tgc.npy", "*_tgc.npy"]
    elif use_tgc:
        numpy_patterns = ["*_tgc.npy"]
    else:
        numpy_patterns = ["*_no_tgc.npy"]
    
    numpy_files = []
    for pattern in numpy_patterns:
        files = list(extracted_folder.glob(pattern))
        numpy_files.extend(files)
    
    if not numpy_files:
        logger.warning(
            "No numpy files found matching patterns %s in %s",
            numpy_patterns,
            extracted_folder,
        )
        return
    
    # Process each numpy file found
    for numpy_file in numpy_files:
        logger.info("Processing: %s", numpy_file)
    
        # Load RF data
        try:
            rf_data = np.load(numpy_file)
            logger.info("Loaded RF data with shape: %s", rf_data.shape)
        except Exception as e:
            logger.error("Failed to load numpy file %s: %s", numpy_file, e)
            continue
        
        # Handle different data shapes
        if rf_data.ndim == 2:
            # Single frame: (lines, samples)
            rf_data = rf_data[:, :, np.newaxis]  # Add frame dimension
        elif rf_data.ndim != 3:
            logger.error(
                "Unexpected RF data shape: %s. Expected 2D (lines, samples) or 3D (lines, samples, frames)",
                rf_data.shape,
            )
            continue
        
        n_lines, n_samples, n_frames = rf_data.shape
        
        # Determine which frames to process - default to first frame only
        if frame_idx is not None:
            if frame_idx < 0 or frame_idx >= n_frames:
                logger.error(
                    "Frame index %d is out of range (0-%d)", frame_idx, n_frames - 1
                )
                continue
            frames_to_process = [frame_idx]
        elif all_frames:
            # Process all frames if --all-frames flag is used
            frames_to_process = range(n_frames)
            logger.info("Processing all %d frames", n_frames)
        else:
            # Default: process only the first frame
            frames_to_process = [0]
            logger.info("Processing first frame only (use --all-frames to process all frames, or --frame N for a specific frame)")
        
        # Create output directory for images
        images_dir = extracted_folder / "bmode_images"
        images_dir.mkdir(exist_ok=True)
        
        # Determine file suffix based on numpy file type
        if "_no_tgc.npy" in numpy_file.name:
            file_suffix = "_no_tgc"
        elif "_tgc.npy" in numpy_file.name:
            file_suffix = "_tgc"
        else:
            file_suffix = ""
        
        # Process each frame
        for frame in frames_to_process:
            logger.info("Processing frame %d/%d", frame + 1, n_frames)
            
            # Extract single frame
            rf_frame = rf_data[:, :, frame]
            
            # Create B-mode image
            bmode_image = create_bmode_image(
                rf_frame, clip_fact=clip_fact, dyn_range=dyn_range
            )
            
            # Transpose for display (samples -> rows, lines -> columns)
            bmode_image = bmode_image.T
            
            # Resize to square format
            from scipy.ndimage import zoom
            height, width = bmode_image.shape
            # Determine target size (use the larger dimension to make it square)
            target_size = max(height, width)
            
            # Calculate zoom factors
            zoom_height = target_size / height
            zoom_width = target_size / width
            
            # Resize image to square using interpolation
            bmode_image_square = zoom(bmode_image, (zoom_height, zoom_width), order=1)
            
            # Ensure it's exactly square (in case of rounding issues)
            if bmode_image_square.shape[0] != bmode_image_square.shape[1]:
                min_dim = min(bmode_image_square.shape[0], bmode_image_square.shape[1])
                bmode_image_square = bmode_image_square[:min_dim, :min_dim]
            
            # Save square image with labels and title
            image_filename = images_dir / f"frame_{frame:03d}{file_suffix}.png"
            try:
                # Create square figure
                fig_size = 8.0
                fig, ax = plt.subplots(figsize=(fig_size, fig_size))
                
                # Display square image
                im = ax.imshow(bmode_image_square, cmap="gray", aspect="equal", interpolation="bilinear")
                
                # Add labels and title
                ax.set_xlabel("Lateral Position (Lines)", fontsize=12, fontweight="bold")
                ax.set_ylabel("Depth (Samples)", fontsize=12, fontweight="bold")
                
                # Create title with frame and folder info
                folder_name = extracted_folder.name
                tgc_label = "TGC" if "_tgc" in numpy_file.name else "No TGC"
                title = f"B-Mode Image - {folder_name} - Frame {frame} - {tgc_label}"
                ax.set_title(title, fontsize=14, fontweight="bold", pad=10)
                
                # Add axis ticks with data points
                square_size = bmode_image_square.shape[0]
                original_height, original_width = bmode_image.shape
                
                # Calculate tick positions and labels
                # X-axis: show original width positions
                num_ticks_x = 5
                x_tick_positions = np.linspace(0, square_size - 1, num_ticks_x)
                x_tick_labels = [f"{int(pos * original_width / square_size)}" for pos in x_tick_positions]
                ax.set_xticks(x_tick_positions)
                ax.set_xticklabels(x_tick_labels, fontsize=10)
                
                # Y-axis: show original height positions
                num_ticks_y = 5
                y_tick_positions = np.linspace(0, square_size - 1, num_ticks_y)
                y_tick_labels = [f"{int(pos * original_height / square_size)}" for pos in y_tick_positions]
                ax.set_yticks(y_tick_positions)
                ax.set_yticklabels(y_tick_labels, fontsize=10)
                
                plt.tight_layout()
                plt.savefig(image_filename, dpi=100, bbox_inches="tight", format="png")
                plt.close(fig)
                logger.info("Saved square B-mode image: %s (original shape: %s, square shape: %s)", 
                           image_filename, bmode_image.shape, bmode_image_square.shape)
            except Exception as e:
                logger.error("Failed to save image %s: %s", image_filename, e)


def main(args: Sequence[str] | None = None) -> None:
    cli_args = parse_args(args)
    configure_logging(cli_args.verbose)
    
    # Get samples directory path
    samples_path = cli_args.samples_path
    if not samples_path.exists():
        raise FileNotFoundError(f"Samples directory not found: {samples_path}")
    
    if not samples_path.is_dir():
        raise ValueError(f"Path is not a directory: {samples_path}")
    
    # Find all extracted folders
    extracted_folders = find_extracted_folders(samples_path)
    
    if not extracted_folders:
        logger.warning("No extracted folders found in %s", samples_path)
        return
    
    logger.info(
        "Found %d extracted folder(s). Starting B-mode image creation...",
        len(extracted_folders),
    )
    
    # Process each extracted folder
    for extracted_folder in extracted_folders:
        logger.info("\n" + "=" * 60)
        logger.info("Processing extracted folder: %s", extracted_folder.name)
        logger.info("=" * 60)
        
        try:
            process_extracted_folder(
                extracted_folder,
                use_tgc=cli_args.use_tgc,
                clip_fact=cli_args.clip_fact,
                dyn_range=cli_args.dyn_range,
                frame_idx=cli_args.frame,
                all_frames=cli_args.all_frames,
                create_both=cli_args.create_both,
            )
        except Exception as e:
            logger.error(
                "Error processing folder %s: %s", extracted_folder, e, exc_info=True
            )
            continue
    
    logger.info("\n" + "=" * 60)
    logger.info("B-mode image creation completed!")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()

