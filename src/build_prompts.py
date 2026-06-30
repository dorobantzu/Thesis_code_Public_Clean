"""
Prompt building module.

Loads prompt templates and fills in placeholders with:
  - two few-shot example transcript + SOAP pairs
  - the target transcript

Placeholders used in template files:
  {EXAMPLE_1_TRANSCRIPT}
  {EXAMPLE_1_SOAP}
  {EXAMPLE_2_TRANSCRIPT}
  {EXAMPLE_2_SOAP}
  {TARGET_TRANSCRIPT}
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ALL_VARIANTS,
    EXAMPLE_FILE_1,
    EXAMPLE_FILE_2,
    FEW_SHOT_DIR,
    PROMPT_TEMPLATE_FILES,
    VARIANTS,
)
from docx_extract import extract_docx

logger = logging.getLogger(__name__)


def _load_few_shot_texts(
    few_shot_dir: Path,
    example_file_1: Path,
    example_file_2: Path,
) -> tuple[str, str, str, str]:
    """
    Load example transcript and SOAP texts.

    Tries processed/few_shot_examples/ first (pre-extracted cache).
    Falls back to extracting directly from the DOCX files.

    Returns: (ex1_transcript, ex1_soap, ex2_transcript, ex2_soap)
    """
    ex1_t_path = few_shot_dir / "example_1_transcript.txt"
    ex1_s_path = few_shot_dir / "example_1_soap.txt"
    ex2_t_path = few_shot_dir / "example_2_transcript.txt"
    ex2_s_path = few_shot_dir / "example_2_soap.txt"

    cache_exists = all(
        p.exists() for p in [ex1_t_path, ex1_s_path, ex2_t_path, ex2_s_path]
    )

    if cache_exists:
        logger.debug("Loading few-shot examples from cache: %s", few_shot_dir)
        ex1_transcript = ex1_t_path.read_text(encoding="utf-8").strip()
        ex1_soap = ex1_s_path.read_text(encoding="utf-8").strip()
        ex2_transcript = ex2_t_path.read_text(encoding="utf-8").strip()
        ex2_soap = ex2_s_path.read_text(encoding="utf-8").strip()
    else:
        logger.info(
            "Few-shot cache not found. Extracting directly from DOCX files. "
            "Run preprocess_dataset.py first to cache extracted examples."
        )
        doc1 = extract_docx(example_file_1)
        doc2 = extract_docx(example_file_2)
        ex1_transcript = doc1["transcript"]
        ex1_soap = doc1["soap_text"]
        ex2_transcript = doc2["transcript"]
        ex2_soap = doc2["soap_text"]

    return ex1_transcript, ex1_soap, ex2_transcript, ex2_soap


def build_prompt(
    variant: str,
    target_transcript: str,
    example_file_1: Path | None = None,
    example_file_2: Path | None = None,
    few_shot_dir: Path | None = None,
) -> str:
    """
    Build a filled prompt for a given variant and target transcript.

    Two-shot variants (A, B, C): inserts two example transcript+SOAP pairs.

    Returns:
        The complete prompt string ready to send to the API.
    """
    if variant not in ALL_VARIANTS:
        raise ValueError(f"Unknown variant '{variant}'. Must be one of {ALL_VARIANTS}.")

    template_path = PROMPT_TEMPLATE_FILES[variant]
    if not template_path.exists():
        raise FileNotFoundError(f"Prompt template not found: {template_path}")

    template = template_path.read_text(encoding="utf-8")

    # Two-shot: load examples and fill all placeholders
    ex1_file = example_file_1 or EXAMPLE_FILE_1
    ex2_file = example_file_2 or EXAMPLE_FILE_2
    fs_dir = few_shot_dir or FEW_SHOT_DIR

    ex1_t, ex1_s, ex2_t, ex2_s = _load_few_shot_texts(fs_dir, ex1_file, ex2_file)

    prompt = template.replace("{EXAMPLE_1_TRANSCRIPT}", ex1_t)
    prompt = prompt.replace("{EXAMPLE_1_SOAP}", ex1_s)
    prompt = prompt.replace("{EXAMPLE_2_TRANSCRIPT}", ex2_t)
    prompt = prompt.replace("{EXAMPLE_2_SOAP}", ex2_s)
    prompt = prompt.replace("{TARGET_TRANSCRIPT}", target_transcript.strip())

    return prompt


def build_all_prompts(
    target_transcript: str,
    example_file_1: Path | None = None,
    example_file_2: Path | None = None,
    few_shot_dir: Path | None = None,
    variants: list[str] | None = None,
) -> dict[str, str]:
    """
    Build prompts for all (or selected) variants for a given target transcript.

    Returns: dict mapping variant letter -> filled prompt string.
    """
    selected = variants or VARIANTS
    return {
        v: build_prompt(
            v,
            target_transcript,
            example_file_1=example_file_1,
            example_file_2=example_file_2,
            few_shot_dir=few_shot_dir,
        )
        for v in selected
    }
