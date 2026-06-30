"""
ROUGE-L evaluation script.

Compares each generated SOAP output against the gold SOAP report
extracted from the same DOCX file.

Computes:
  - Overall ROUGE-L F1 (full SOAP text)
  - Per-section ROUGE-L F1 (S, O, A, P individually)

Saves results to results/rouge_scores.csv.

Usage:
    python src/evaluate_rouge.py
    python src/evaluate_rouge.py --output-dir outputs/ --gold-dir processed/gold_soap/
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

from rouge_score import rouge_scorer

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import GOLD_SOAP_DIR, OUTPUTS_DIR, RESULTS_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(r"^(.+)__variant_([ABC])\.txt$")
SECTION_SPLIT = re.compile(
    r"^\s*([SOAP])\s*[:\.\-]\s*", re.MULTILINE
)


def _extract_sections(text: str) -> dict[str, str]:
    """Extract S/O/A/P section texts from a formatted SOAP string."""
    sections: dict[str, str] = {"S": "", "O": "", "A": "", "P": ""}
    current = None
    lines = text.splitlines()
    for line in lines:
        m = re.match(r"^\s*([SOAP])\s*[:\.\-]\s*(.*)", line)
        if m:
            current = m.group(1)
            rest = m.group(2).strip()
            if current in sections:
                sections[current] = rest
        elif current and current in sections:
            sections[current] += ("\n" + line) if sections[current] else line
    return {k: v.strip() for k, v in sections.items()}


def compute_rouge_l(hypothesis: str, reference: str) -> float:
    """Compute ROUGE-L F1 between hypothesis and reference strings."""
    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=False)
    scores = scorer.score(reference, hypothesis)
    return round(scores["rougeL"].fmeasure, 4)


def run_rouge_evaluation(
    output_dir: Path,
    gold_dir: Path,
    results_dir: Path,
) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    out_files = sorted(f for f in output_dir.glob("*.txt") if f.name != ".gitkeep")

    if not out_files:
        logger.warning("No output files found in %s", output_dir)
        return

    rows = []
    for fpath in out_files:
        match = FILENAME_PATTERN.match(fpath.name)
        if not match:
            logger.warning("Skipping unexpected filename: %s", fpath.name)
            continue

        file_stem = match.group(1)
        variant = match.group(2)

        gold_path = gold_dir / f"{file_stem}_gold_soap.txt"
        if not gold_path.exists():
            logger.warning("Gold SOAP not found for %s — skipping.", file_stem)
            continue

        generated = fpath.read_text(encoding="utf-8").strip()
        gold = gold_path.read_text(encoding="utf-8").strip()

        if not generated:
            logger.warning("Empty output for %s variant %s — skipping.", file_stem, variant)
            continue

        # Overall score
        overall = compute_rouge_l(generated, gold)

        # Per-section scores
        gen_sections = _extract_sections(generated)
        gold_sections = _extract_sections(gold)

        section_scores = {}
        for sec in ["S", "O", "A", "P"]:
            gen_sec = gen_sections.get(sec, "")
            gold_sec = gold_sections.get(sec, "")
            if gen_sec and gold_sec:
                section_scores[f"rougeL_F1_{sec}"] = compute_rouge_l(gen_sec, gold_sec)
            else:
                section_scores[f"rougeL_F1_{sec}"] = None
                if not gold_sec:
                    logger.warning(
                        "Gold section %s missing for %s — per-section score will be null.",
                        sec, file_stem,
                    )

        row = {
            "file_stem": file_stem,
            "variant": variant,
            "rougeL_F1_overall": overall,
            **section_scores,
        }
        rows.append(row)
        logger.info(
            "%s / variant %s — ROUGE-L overall: %.4f", file_stem, variant, overall
        )

    if not rows:
        logger.error("No valid pairs found for ROUGE evaluation.")
        return

    csv_path = results_dir / "rouge_scores.csv"
    fieldnames = [
        "file_stem", "variant", "rougeL_F1_overall",
        "rougeL_F1_S", "rougeL_F1_O", "rougeL_F1_A", "rougeL_F1_P",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    logger.info("ROUGE-L scores saved to %s", csv_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate generated SOAP reports with ROUGE-L."
    )
    parser.add_argument("--output-dir", type=Path, default=OUTPUTS_DIR)
    parser.add_argument("--gold-dir", type=Path, default=GOLD_SOAP_DIR)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    run_rouge_evaluation(args.output_dir, args.gold_dir, args.results_dir)


if __name__ == "__main__":
    main()
