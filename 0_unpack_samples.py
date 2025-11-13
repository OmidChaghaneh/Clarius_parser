"""
Utility script for unpacking Clarius sample folders.

This module wraps the `ClariusDataUnpacker` class with a small command-line
interface so that datasets can be unpacked without using the accompanying
notebook.  It mirrors the workflow demonstrated in `notebook/unpacker.ipynb`:

1. Find the target samples directory (defaults to `data/samples`).
2. Process all sample folders found in the samples directory.
3. Extract all tar files found in each sample folder.
4. Report which folders were processed and highlight any missing artifacts.

Run it from the project root:

```
python unpack_samples.py
```

Or with a custom samples path:

```
python unpack_samples.py --samples-path data/samples
```
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence

from scr.clarius.main import ClariusDataUnpacker

# Default samples directory path
DEFAULT_SAMPLES_PATH = Path("data/samples")

logger = logging.getLogger(__name__)


@dataclass
class SampleReport:
    """Container for summarising the unpacking status of a single sample."""

    name: str
    tar_count: int
    extracted_folders: List[Path]
    valid_folders: List[Path]
    invalid_folders: List[Path]

    @property
    def has_data(self) -> bool:
        return bool(self.extracted_folders)

    @property
    def missing_tar_files(self) -> bool:
        return self.tar_count == 0

    def to_log_message(self) -> str:
        lines = [
            f"Sample: {self.name}",
            f"  tar files: {self.tar_count}",
            f"  extracted folders: {len(self.extracted_folders)}",
        ]
        if self.valid_folders:
            names = ", ".join(f.name for f in self.valid_folders)
            lines.append(f"  valid extracted folders: {names}")
        if self.invalid_folders:
            names = ", ".join(f.name for f in self.invalid_folders)
            lines.append(f"  invalid extracted folders: {names}")
        if not self.extracted_folders:
            lines.append("  status: no extracted folders found")
        return "\n".join(lines)


def parse_args(args: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Unpack Clarius tar archives for a folder of samples."
    )
    parser.add_argument(
        "--samples-path",
        type=Path,
        default=DEFAULT_SAMPLES_PATH,
        help=f"Path to the samples directory (default: {DEFAULT_SAMPLES_PATH}).",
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


def find_sample_directories(samples_path: Path) -> List[Path]:
    return sorted([path for path in samples_path.iterdir() if path.is_dir()])


def validate_extracted_folders(
    unpacker: ClariusDataUnpacker, extracted_folders: Iterable[Path]
) -> tuple[List[Path], List[Path]]:
    """Use the unpacker's validation helper to split folders into valid/invalid."""
    valid: List[Path] = []
    invalid: List[Path] = []

    for folder in extracted_folders:
        try:
            if unpacker._validate_extracted_folder(folder):  # noqa: SLF001
                valid.append(folder)
            else:
                invalid.append(folder)
        except Exception as err:  # pragma: no cover - defensive logging
            logger.error("Failed to validate extracted folder %s: %s", folder, err)
            invalid.append(folder)

    return valid, invalid


def build_sample_report(
    unpacker: ClariusDataUnpacker, sample_dir: Path
) -> SampleReport:
    tar_files = list(sample_dir.glob("*.tar"))
    extracted_folders = [path for path in sample_dir.glob("*_extracted") if path.is_dir()]
    valid, invalid = validate_extracted_folders(unpacker, extracted_folders)

    return SampleReport(
        name=sample_dir.name,
        tar_count=len(tar_files),
        extracted_folders=extracted_folders,
        valid_folders=valid,
        invalid_folders=invalid,
    )


def log_summary(reports: Sequence[SampleReport]) -> None:
    if not reports:
        logger.warning("No sample folders were found.")
        return

    logger.info("---- Unpacking summary ----")
    for report in reports:
        logger.info("\n%s", report.to_log_message())

    problematic = [
        report
        for report in reports
        if report.missing_tar_files or not report.has_data or report.invalid_folders
    ]
    if problematic:
        logger.warning(
            "Detected %d sample(s) that need attention.",
            len(problematic),
        )
    else:
        logger.info("All samples contain extracted data and required metadata.")


def main(args: Sequence[str] | None = None) -> None:
    cli_args = parse_args(args)
    configure_logging(cli_args.verbose)

    # Get samples directory path
    samples_path = cli_args.samples_path
    if not samples_path.exists():
        raise FileNotFoundError(f"Samples directory not found: {samples_path}")

    if not samples_path.is_dir():
        raise ValueError(f"Path is not a directory: {samples_path}")

    # Find all sample directories
    sample_dirs = find_sample_directories(samples_path)

    if not sample_dirs:
        logger.warning("No sample folders found in %s", samples_path)
        return

    logger.info(
        "Found %d sample folder(s) in %s. Starting unpacking...",
        len(sample_dirs),
        samples_path.resolve(),
    )

    # Log all tar files found before processing
    total_tar_files = 0
    for sample_dir in sample_dirs:
        tar_files = list(sample_dir.glob("*.tar"))
        total_tar_files += len(tar_files)
        if tar_files:
            tar_names = [f.name for f in tar_files]
            logger.info(
                "Sample '%s' contains %d tar file(s): %s",
                sample_dir.name,
                len(tar_files),
                ", ".join(tar_names),
            )
        else:
            logger.warning("Sample '%s' contains no tar files", sample_dir.name)

    logger.info("Total tar files found across all samples: %d", total_tar_files)

    # Process all sample folders using multiple_samples mode
    # This will extract all tar files in each sample directory
    unpacker = ClariusDataUnpacker()
    unpack_result = unpacker.unpack_data(
        path=samples_path, extraction_mode="multiple_samples"
    )

    if unpack_result is None or not getattr(
        unpack_result, "extracted_folders_path_list", None
    ):
        logger.error("No data was extracted. Please check the logs for details.")
        return

    logger.info(
        "Finished unpacking %d extracted folder(s) across all samples.",
        len(unpack_result.extracted_folders_path_list),
    )

    # Verify all tar files were extracted
    logger.info("Verifying extraction results...")
    for sample_dir in sample_dirs:
        tar_files = list(sample_dir.glob("*.tar"))
        extracted_folders = [
            path for path in sample_dir.glob("*_extracted") if path.is_dir()
        ]
        logger.info(
            "Sample '%s': %d tar file(s) -> %d extracted folder(s)",
            sample_dir.name,
            len(tar_files),
            len(extracted_folders),
        )
        if len(tar_files) != len(extracted_folders):
            logger.warning(
                "Sample '%s': Mismatch! Expected %d extracted folders but found %d",
                sample_dir.name,
                len(tar_files),
                len(extracted_folders),
            )
            # List which tar files might be missing extracted folders
            extracted_names = {f.stem for f in extracted_folders}
            for tar_file in tar_files:
                expected_extracted = tar_file.stem + "_extracted"
                if expected_extracted not in extracted_names:
                    logger.warning(
                        "  Missing extracted folder for: %s (expected: %s)",
                        tar_file.name,
                        expected_extracted,
                    )

    # Build reports for all sample directories
    reports = [build_sample_report(unpacker, sample_dir) for sample_dir in sample_dirs]
    log_summary(reports)


if __name__ == "__main__":
    main()

