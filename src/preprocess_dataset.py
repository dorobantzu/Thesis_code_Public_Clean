"""
Preprocessing script.

Reads all DOCX files from DATA_DIR, extracts transcripts and gold SOAP reports,
and saves them to processed/ for manual inspection before running generation.

Also saves the two few-shot example files to processed/few_shot_examples/.

Usage:
    python src/preprocess_dataset.py
    python src/preprocess_dataset.py --data-dir /path/to/docx/files
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    DATA_DIR,
    EXAMPLE_FILE_1,
    EXAMPLE_FILE_2,
    EXTRACTED_JSON_DIR,
    FEW_SHOT_DIR,
    GOLD_SOAP_DIR,
    TRANSCRIPTS_DIR,
)
from docx_extract import extract_docx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def save_few_shot_examples(
    example_file_1: Path,
    example_file_2: Path,
    output_dir: Path,
) -> None:
    """Extract and save the two few-shot example transcript/SOAP pairs."""
    output_dir.mkdir(parents=True, exist_ok=True)

    for idx, fpath in enumerate([example_file_1, example_file_2], start=1):
        logger.info("Extracting few-shot example %d: %s", idx, fpath.name)
        doc = extract_docx(fpath)

        transcript_out = output_dir / f"example_{idx}_transcript.txt"
        soap_out = output_dir / f"example_{idx}_soap.txt"

        transcript_out.write_text(doc["transcript"], encoding="utf-8")
        soap_out.write_text(doc["soap_text"], encoding="utf-8")

        logger.info("  -> Saved %s", transcript_out.name)
        logger.info("  -> Saved %s", soap_out.name)


def preprocess_all(
    data_dir: Path,
    transcripts_dir: Path,
    gold_soap_dir: Path,
    extracted_json_dir: Path,
    few_shot_dir: Path,
    example_file_1: Path,
    example_file_2: Path,
) -> None:
    """Main preprocessing loop."""
    # Ensure output dirs exist
    for d in [transcripts_dir, gold_soap_dir, extracted_json_dir, few_shot_dir]:
        d.mkdir(parents=True, exist_ok=True)

    docx_files = sorted(data_dir.glob("*.docx"))
    if not docx_files:
        logger.error("No .docx files found in %s", data_dir)
        sys.exit(1)

    logger.info("Found %d DOCX files in %s", len(docx_files), data_dir)

    # Resolve example file paths for comparison
    ex1 = example_file_1.resolve()
    ex2 = example_file_2.resolve()

    processed_count = 0
    for fpath in docx_files:
        try:
            doc = extract_docx(fpath)
            stem = doc["file_stem"]

            # Save transcript
            t_out = transcripts_dir / f"{stem}.txt"
            t_out.write_text(doc["transcript"], encoding="utf-8")

            # Save gold SOAP
            s_out = gold_soap_dir / f"{stem}_gold_soap.txt"
            s_out.write_text(doc["soap_text"], encoding="utf-8")

            # Save JSON
            j_out = extracted_json_dir / f"{stem}.json"
            payload = {
                "file_stem": stem,
                "source_docx": str(fpath),
                "transcript": doc["transcript"],
                "soap": doc["soap"],
                "soap_text": doc["soap_text"],
            }
            j_out.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            logger.info("[OK] %s -> transcript, gold_soap, json", stem)
            processed_count += 1

        except Exception as exc:
            logger.error("[FAIL] %s: %s", fpath.name, exc)

    logger.info("Processed %d / %d files.", processed_count, len(docx_files))

    # Save few-shot examples
    logger.info("Saving few-shot example files...")
    try:
        save_few_shot_examples(ex1, ex2, few_shot_dir)
    except Exception as exc:
        logger.error("Failed to save few-shot examples: %s", exc)

    logger.info(
        "\nDone. Inspect extracted files in:\n"
        "  processed/transcripts/\n"
        "  processed/gold_soap/\n"
        "  processed/few_shot_examples/\n"
        "before running generation."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preprocess DOCX files: extract transcripts and gold SOAP reports."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DATA_DIR,
        help="Directory containing the DOCX files.",
    )
    parser.add_argument(
        "--example-file-1",
        type=Path,
        default=EXAMPLE_FILE_1,
        help="Path to the first few-shot example DOCX.",
    )
    parser.add_argument(
        "--example-file-2",
        type=Path,
        default=EXAMPLE_FILE_2,
        help="Path to the second few-shot example DOCX.",
    )
    args = parser.parse_args()

    preprocess_all(
        data_dir=args.data_dir,
        transcripts_dir=TRANSCRIPTS_DIR,
        gold_soap_dir=GOLD_SOAP_DIR,
        extracted_json_dir=EXTRACTED_JSON_DIR,
        few_shot_dir=FEW_SHOT_DIR,
        example_file_1=args.example_file_1,
        example_file_2=args.example_file_2,
    )


if __name__ == "__main__":
    main()
