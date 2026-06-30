"""
Generation script.

Generates Romanian SOAP reports for each target DOCX file using all three
prompt variants via the Anthropic Messages API (Claude Opus 4.7).

Usage:
    python src/generate_reports.py
    python src/generate_reports.py --dry-run
    python src/generate_reports.py --variants A B
    python src/generate_reports.py --data-dir /path/to/data --output-dir outputs/
    python src/generate_reports.py --include-examples true   # also run on example files
"""

import argparse
import csv
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ALL_VARIANTS,
    DATA_DIR,
    EXAMPLE_FILE_1,
    EXAMPLE_FILE_2,
    FEW_SHOT_DIR,
    LOGS_DIR,
    MAX_TOKENS,
    OUTPUTS_DIR,
    PROMPTS_USED_DIR,
    VARIANTS,
    require_api_credentials,
)
from build_prompts import build_all_prompts
from docx_extract import extract_docx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Retry settings for transient API errors
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 5  # seconds


def _call_api(
    client: anthropic.Anthropic,
    prompt: str,
    model: str,
    max_tokens: int,
) -> tuple[str, int, int]:
    """
    Call the Anthropic Messages API with retry logic.

    Returns: (generated_text, input_tokens, output_tokens)
    Raises on non-recoverable errors.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.content[0].text if response.content else ""
            input_tok = response.usage.input_tokens
            output_tok = response.usage.output_tokens
            return text, input_tok, output_tok

        except anthropic.RateLimitError as exc:
            wait = RETRY_BACKOFF_BASE * attempt
            logger.warning(
                "Rate limit hit (attempt %d/%d). Waiting %ds. %s",
                attempt, MAX_RETRIES, wait, exc,
            )
            if attempt == MAX_RETRIES:
                raise
            time.sleep(wait)

        except anthropic.APIStatusError as exc:
            # Retry on server-side 5xx errors only
            if exc.status_code and exc.status_code >= 500:
                wait = RETRY_BACKOFF_BASE * attempt
                logger.warning(
                    "Server error %d (attempt %d/%d). Waiting %ds.",
                    exc.status_code, attempt, MAX_RETRIES, wait,
                )
                if attempt == MAX_RETRIES:
                    raise
                time.sleep(wait)
            else:
                raise

    # Should not reach here
    raise RuntimeError("Exhausted retries without a successful API response.")


def _write_csv_row(log_path: Path, row: dict) -> None:
    """Append one row to the CSV generation log, creating the file/header if needed."""
    fieldnames = [
        "timestamp", "file_stem", "variant", "model",
        "output_path", "prompt_path", "input_tokens", "output_tokens",
        "status", "error_message",
    ]
    write_header = not log_path.exists()
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def run_generation(
    data_dir: Path,
    example_file_1: Path,
    example_file_2: Path,
    output_dir: Path,
    prompts_used_dir: Path,
    few_shot_dir: Path,
    log_path: Path,
    selected_variants: list[str],
    include_examples: bool,
    dry_run: bool,
    max_tokens: int,
    overwrite: bool = False,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    prompts_used_dir.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    if dry_run:
        model = "DRY_RUN_NO_API_CALL"
        client: anthropic.Anthropic | None = None
    else:
        api_key, model = require_api_credentials()
        client = anthropic.Anthropic(api_key=api_key)

    # Collect all DOCX files
    all_docx = sorted(data_dir.glob("*.docx"))
    if not all_docx:
        logger.error("No .docx files found in %s", data_dir)
        sys.exit(1)

    # Determine which files to exclude (the two few-shot examples)
    exclude = set()
    if not include_examples:
        exclude.add(example_file_1.resolve())
        exclude.add(example_file_2.resolve())
        logger.info(
            "Excluding few-shot example files from generation: %s, %s",
            example_file_1.name, example_file_2.name,
        )

    target_files = [f for f in all_docx if f.resolve() not in exclude]
    logger.info(
        "Target files for generation: %d / %d",
        len(target_files), len(all_docx),
    )

    if dry_run:
        logger.info("*** DRY RUN — API will NOT be called ***")

    for fpath in target_files:
        try:
            doc = extract_docx(fpath)
        except Exception as exc:
            logger.error("Failed to extract %s: %s", fpath.name, exc)
            continue

        stem = doc["file_stem"]
        transcript = doc["transcript"]

        if not transcript.strip():
            logger.warning("Empty transcript for %s — skipping.", stem)
            continue

        prompts = build_all_prompts(
            target_transcript=transcript,
            example_file_1=example_file_1,
            example_file_2=example_file_2,
            few_shot_dir=few_shot_dir,
            variants=selected_variants,
        )

        for variant, prompt in prompts.items():
            out_path = output_dir / f"{stem}__variant_{variant}.txt"
            prompt_log_path = prompts_used_dir / f"{stem}__variant_{variant}_prompt.txt"
            ts = datetime.now(timezone.utc).isoformat()

            # Always save the prompt for reproducibility
            prompt_log_path.write_text(prompt, encoding="utf-8")

            if dry_run:
                logger.info("[DRY RUN] %s / variant %s — prompt saved.", stem, variant)
                continue

            if out_path.exists() and not overwrite:
                logger.info("SKIP (exists) %s / variant %s — use --overwrite to replace.", stem, variant)
                continue

            try:
                logger.info("Generating: %s / variant %s ...", stem, variant)
                generated, input_tok, output_tok = _call_api(
                    client, prompt, model, max_tokens
                )
                out_path.write_text(generated, encoding="utf-8")
                logger.info(
                    "  -> Saved output (%d output tokens): %s", output_tok, out_path.name
                )
                _write_csv_row(
                    log_path,
                    {
                        "timestamp": ts,
                        "file_stem": stem,
                        "variant": variant,
                        "model": model,
                        "output_path": str(out_path),
                        "prompt_path": str(prompt_log_path),
                        "input_tokens": input_tok,
                        "output_tokens": output_tok,
                        "status": "success",
                        "error_message": "",
                    },
                )

            except Exception as exc:
                err = str(exc)
                logger.error("  [FAIL] %s / variant %s: %s", stem, variant, err)
                _write_csv_row(
                    log_path,
                    {
                        "timestamp": ts,
                        "file_stem": stem,
                        "variant": variant,
                        "model": model,
                        "output_path": str(out_path),
                        "prompt_path": str(prompt_log_path),
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "status": "error",
                        "error_message": err,
                    },
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate Romanian SOAP reports using Claude via Anthropic API."
    )
    parser.add_argument(
        "--data-dir", type=Path, default=DATA_DIR,
        help="Directory with DOCX input files.",
    )
    parser.add_argument(
        "--example-files", type=Path, nargs=2,
        default=[EXAMPLE_FILE_1, EXAMPLE_FILE_2],
        metavar=("EXAMPLE_1", "EXAMPLE_2"),
        help="Exactly two DOCX files used as few-shot examples.",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=OUTPUTS_DIR,
        help="Directory to save generated SOAP report .txt files.",
    )
    parser.add_argument(
        "--variants", nargs="+", choices=ALL_VARIANTS, default=VARIANTS,
        help="Which two-shot prompt variants to run (default: A B C).",
    )
    parser.add_argument(
        "--include-examples",
        type=lambda x: x.lower() in ("true", "1", "yes"),
        default=False,
        help="If true, also run generation on the two example files.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Build and save prompts but do not call the API.",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Overwrite existing output files. Default: skip files that already exist.",
    )
    args = parser.parse_args()

    run_generation(
        data_dir=args.data_dir,
        example_file_1=args.example_files[0],
        example_file_2=args.example_files[1],
        output_dir=args.output_dir,
        prompts_used_dir=PROMPTS_USED_DIR,
        few_shot_dir=FEW_SHOT_DIR,
        log_path=LOGS_DIR / "generation_log.csv",
        selected_variants=args.variants,
        include_examples=args.include_examples,
        dry_run=args.dry_run,
        max_tokens=MAX_TOKENS,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
