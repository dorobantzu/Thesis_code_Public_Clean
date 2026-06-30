"""
Sanity check for generated SOAP outputs.

Checks each generated .txt file in outputs/ for:
  - Non-empty content
  - Presence of all four SOAP section headers (S, O, A, P)
  - Correct section order (S before O before A before P)
  - No obvious English boilerplate ("Here is", "Certainly", etc.)
  - No stray Markdown headings (##, ###, etc.)

Writes results to results/sanity_check.csv.

Usage:
    python src/sanity_check_outputs.py
    python src/sanity_check_outputs.py --output-dir outputs/ --results-dir results/
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import OUTPUTS_DIR, RESULTS_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Patterns for checks
SECTION_HEADERS = ["S", "O", "A", "P"]
SECTION_RE = {s: re.compile(rf"^\s*{s}\s*[:\.\-]", re.MULTILINE) for s in SECTION_HEADERS}

ENGLISH_BOILERPLATE = re.compile(
    r"\b(here is|here's|certainly|of course|sure,|as requested|below is|"
    r"the soap report|i have generated|the following|please note)\b",
    re.IGNORECASE,
)

MARKDOWN_HEADING = re.compile(r"^#{2,}\s+", re.MULTILINE)

FILENAME_PATTERN = re.compile(r"^(.+)__variant_([ABC])\.txt$")


def check_output(text: str, file_path: Path) -> dict:
    """Run all sanity checks on a generated output text."""
    fname = file_path.name
    match = FILENAME_PATTERN.match(fname)
    file_stem = match.group(1) if match else fname
    variant = match.group(2) if match else "?"

    result = {
        "file_stem": file_stem,
        "variant": variant,
        "file": fname,
        "not_empty": bool(text.strip()),
        "has_S": bool(SECTION_RE["S"].search(text)),
        "has_O": bool(SECTION_RE["O"].search(text)),
        "has_A": bool(SECTION_RE["A"].search(text)),
        "has_P": bool(SECTION_RE["P"].search(text)),
        "all_sections_present": False,
        "correct_order": False,
        "no_english_boilerplate": not bool(ENGLISH_BOILERPLATE.search(text)),
        "no_extra_markdown": not bool(MARKDOWN_HEADING.search(text)),
        "overall_pass": False,
        "issues": "",
    }

    result["all_sections_present"] = all(
        result[f"has_{s}"] for s in SECTION_HEADERS
    )

    # Check order by finding first occurrence of each section
    if result["all_sections_present"]:
        positions = {}
        for s in SECTION_HEADERS:
            m = SECTION_RE[s].search(text)
            positions[s] = m.start() if m else float("inf")
        result["correct_order"] = (
            positions["S"] < positions["O"] < positions["A"] < positions["P"]
        )

    issues = []
    if not result["not_empty"]:
        issues.append("EMPTY OUTPUT")
    if not result["has_S"]:
        issues.append("missing S")
    if not result["has_O"]:
        issues.append("missing O")
    if not result["has_A"]:
        issues.append("missing A")
    if not result["has_P"]:
        issues.append("missing P")
    if result["all_sections_present"] and not result["correct_order"]:
        issues.append("wrong section order")
    if not result["no_english_boilerplate"]:
        issues.append("English boilerplate detected")
    if not result["no_extra_markdown"]:
        issues.append("extra Markdown headings")

    result["issues"] = "; ".join(issues) if issues else "OK"
    result["overall_pass"] = len(issues) == 0

    return result


def run_sanity_check(output_dir: Path, results_dir: Path) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    out_files = sorted(output_dir.glob("*.txt"))

    # Ignore .gitkeep
    out_files = [f for f in out_files if f.name != ".gitkeep"]

    if not out_files:
        logger.warning("No output .txt files found in %s", output_dir)
        return

    rows = []
    for fpath in out_files:
        text = fpath.read_text(encoding="utf-8")
        row = check_output(text, fpath)
        rows.append(row)
        status = "PASS" if row["overall_pass"] else f"FAIL ({row['issues']})"
        logger.info("%s: %s", fpath.name, status)

    csv_path = results_dir / "sanity_check.csv"
    fieldnames = [
        "file_stem", "variant", "file",
        "not_empty", "has_S", "has_O", "has_A", "has_P",
        "all_sections_present", "correct_order",
        "no_english_boilerplate", "no_extra_markdown",
        "overall_pass", "issues",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    passed = sum(1 for r in rows if r["overall_pass"])
    logger.info(
        "\nSanity check complete: %d / %d passed. Results saved to %s",
        passed, len(rows), csv_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run sanity checks on generated SOAP report outputs."
    )
    parser.add_argument(
        "--output-dir", type=Path, default=OUTPUTS_DIR,
        help="Directory containing generated .txt files.",
    )
    parser.add_argument(
        "--results-dir", type=Path, default=RESULTS_DIR,
        help="Directory to write sanity_check.csv.",
    )
    args = parser.parse_args()
    run_sanity_check(args.output_dir, args.results_dir)


if __name__ == "__main__":
    main()
