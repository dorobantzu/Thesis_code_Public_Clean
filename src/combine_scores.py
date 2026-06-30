"""
Score combination script.

Merges ROUGE-L and BERTScore results and computes a composite score:
  Composite Score = 0.5 * ROUGE-L_F1_overall + 0.5 * BERTScore_F1_overall

Saves results to results/composite_scores.csv.

Usage:
    python src/combine_scores.py
    python src/combine_scores.py --results-dir results/
"""

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import RESULTS_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_combine(results_dir: Path) -> None:
    rouge_path = results_dir / "rouge_scores.csv"
    bert_path = results_dir / "bertscore_scores.csv"

    if not rouge_path.exists():
        logger.error("ROUGE scores file not found: %s", rouge_path)
        sys.exit(1)
    if not bert_path.exists():
        logger.error("BERTScore file not found: %s", bert_path)
        sys.exit(1)

    rouge_df = pd.read_csv(rouge_path)
    bert_df = pd.read_csv(bert_path)

    merged = pd.merge(
        rouge_df,
        bert_df,
        on=["file_stem", "variant"],
        how="outer",
        suffixes=("_rouge", "_bert"),
    )

    # Compute composite score where both values are available
    rouge_col = "rougeL_F1_overall"
    bert_col = "bertscore_F1_overall"

    merged["composite_score"] = None
    mask = merged[rouge_col].notna() & merged[bert_col].notna()
    merged.loc[mask, "composite_score"] = (
        0.5 * merged.loc[mask, rouge_col] + 0.5 * merged.loc[mask, bert_col]
    ).round(4)

    # Reorder columns: identifiers first, then key metrics, then per-section
    core_cols = [
        "file_stem", "variant",
        rouge_col, bert_col, "composite_score",
        "bertscore_P_overall", "bertscore_R_overall",
    ]
    section_cols = [c for c in merged.columns if c not in core_cols]
    ordered_cols = core_cols + [c for c in section_cols if c in merged.columns]
    merged = merged[[c for c in ordered_cols if c in merged.columns]]

    out_path = results_dir / "composite_scores.csv"
    merged.to_csv(out_path, index=False, encoding="utf-8")

    logger.info("Composite scores saved to %s", out_path)

    # Print a quick summary table
    if not merged.empty:
        summary = (
            merged.groupby("variant")[["rougeL_F1_overall", "bertscore_F1_overall", "composite_score"]]
            .mean()
            .round(4)
        )
        logger.info("\nMean scores per variant:\n%s", summary.to_string())


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Combine ROUGE-L and BERTScore results into composite scores."
    )
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    run_combine(args.results_dir)


if __name__ == "__main__":
    main()
