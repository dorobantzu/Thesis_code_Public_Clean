"""
BERTScore evaluation script.

Compares each generated SOAP output against the gold SOAP report.
Uses XLM-RoBERTa as the multilingual backend (suitable for Romanian).

Computes:
  - Overall BERTScore precision, recall, F1 (full SOAP text)
  - Per-section BERTScore F1 (S, O, A, P individually)

Saves results to results/bertscore_scores.csv.

Usage:
    python src/evaluate_bertscore.py
    python src/evaluate_bertscore.py --model xlm-roberta-large
    python src/evaluate_bertscore.py --output-dir outputs/ --gold-dir processed/gold_soap/

Note: First run will download the model (~1-2 GB). Subsequent runs use cache.
      Use --model to select a lighter model if compute is constrained.
      # TODO: Consider bert-base-multilingual-cased as a lighter alternative.
"""

import argparse
import csv
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import GOLD_SOAP_DIR, OUTPUTS_DIR, RESULTS_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(r"^(.+)__variant_([ABC])\.txt$")

# Default multilingual model — good for Romanian
DEFAULT_BERTSCORE_MODEL = "xlm-roberta-base"


def _extract_sections(text: str) -> dict[str, str]:
    """Extract S/O/A/P section texts from a formatted SOAP string."""
    sections: dict[str, str] = {"S": "", "O": "", "A": "", "P": ""}
    current = None
    for line in text.splitlines():
        m = re.match(r"^\s*([SOAP])\s*[:\.\-]\s*(.*)", line)
        if m:
            current = m.group(1)
            rest = m.group(2).strip()
            if current in sections:
                sections[current] = rest
        elif current and current in sections:
            sections[current] += ("\n" + line) if sections[current] else line
    return {k: v.strip() for k, v in sections.items()}


def _bertscore(
    hypotheses: list[str],
    references: list[str],
    model_type: str,
) -> tuple[list[float], list[float], list[float]]:
    """
    Compute BERTScore for a batch of hypothesis/reference pairs.
    Returns (precisions, recalls, f1s).
    """
    from bert_score import score as bert_score_fn

    P, R, F1 = bert_score_fn(
        hypotheses,
        references,
        model_type=model_type,
        lang="ro",
        verbose=False,
    )
    return (
        [round(float(p), 4) for p in P],
        [round(float(r), 4) for r in R],
        [round(float(f), 4) for f in F1],
    )


def run_bertscore_evaluation(
    output_dir: Path,
    gold_dir: Path,
    results_dir: Path,
    model_type: str,
) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    out_files = sorted(f for f in output_dir.glob("*.txt") if f.name != ".gitkeep")

    if not out_files:
        logger.warning("No output files found in %s", output_dir)
        return

    # Collect valid pairs
    pairs: list[tuple[str, str, str, str]] = []  # (file_stem, variant, generated, gold)
    for fpath in out_files:
        match = FILENAME_PATTERN.match(fpath.name)
        if not match:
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
            logger.warning("Empty output: %s variant %s", file_stem, variant)
            continue
        pairs.append((file_stem, variant, generated, gold))

    if not pairs:
        logger.error("No valid pairs for BERTScore evaluation.")
        return

    logger.info(
        "Running BERTScore on %d pairs with model: %s", len(pairs), model_type
    )

    # Batch overall scores
    hyps = [p[2] for p in pairs]
    refs = [p[3] for p in pairs]
    prec_list, rec_list, f1_list = _bertscore(hyps, refs, model_type)

    rows = []
    for i, (file_stem, variant, generated, gold) in enumerate(pairs):
        row: dict = {
            "file_stem": file_stem,
            "variant": variant,
            "bertscore_P_overall": prec_list[i],
            "bertscore_R_overall": rec_list[i],
            "bertscore_F1_overall": f1_list[i],
        }

        # Per-section scores (one pair at a time — small dataset so this is fine)
        gen_secs = _extract_sections(generated)
        gold_secs = _extract_sections(gold)
        for sec in ["S", "O", "A", "P"]:
            gen_sec = gen_secs.get(sec, "")
            gold_sec = gold_secs.get(sec, "")
            if gen_sec and gold_sec:
                _, _, sec_f1 = _bertscore([gen_sec], [gold_sec], model_type)
                row[f"bertscore_F1_{sec}"] = sec_f1[0]
            else:
                row[f"bertscore_F1_{sec}"] = None

        rows.append(row)
        logger.info(
            "%s / variant %s — BERTScore F1: %.4f",
            file_stem, variant, f1_list[i],
        )

    csv_path = results_dir / "bertscore_scores.csv"
    fieldnames = [
        "file_stem", "variant",
        "bertscore_P_overall", "bertscore_R_overall", "bertscore_F1_overall",
        "bertscore_F1_S", "bertscore_F1_O", "bertscore_F1_A", "bertscore_F1_P",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    logger.info("BERTScore results saved to %s", csv_path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate generated SOAP reports with BERTScore (multilingual)."
    )
    parser.add_argument("--output-dir", type=Path, default=OUTPUTS_DIR)
    parser.add_argument("--gold-dir", type=Path, default=GOLD_SOAP_DIR)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_BERTSCORE_MODEL,
        help=(
            "BERTScore model type. Default: xlm-roberta-base (multilingual, good for Romanian). "
            "Use xlm-roberta-large for better scores (heavier). "
            "Use bert-base-multilingual-cased as a lightweight alternative."
        ),
    )
    args = parser.parse_args()
    run_bertscore_evaluation(
        args.output_dir, args.gold_dir, args.results_dir, args.model
    )


if __name__ == "__main__":
    main()
