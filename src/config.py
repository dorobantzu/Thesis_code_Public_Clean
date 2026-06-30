"""
Central configuration loader.
Reads all settings from .env and exposes them as typed constants.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (one level above src/)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")


def require_api_credentials() -> tuple[str, str]:
    """
    Validate and return (ANTHROPIC_API_KEY, ANTHROPIC_MODEL).

    Call this once at the start of generate_reports.py (the only script
    that talks to the Anthropic API). All other scripts can import config
    freely without needing these values in .env.
    """
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not key or key == "put_your_key_here":
        raise EnvironmentError(
            "ANTHROPIC_API_KEY is not set in your .env file.\n"
            "Copy .env.example to .env and fill in your Anthropic API key."
        )

    model = os.getenv("ANTHROPIC_MODEL", "").strip()
    model_placeholders = {
        "put_model_id_here",
        "put_official_claude_opus_4_7_model_id_here",
    }
    if not model or model in model_placeholders:
        raise EnvironmentError(
            "ANTHROPIC_MODEL is not set in your .env file.\n"
            "Please set it to the Anthropic model ID you intend to use."
        )

    return key, model


# --- Anthropic (read lazily — validated only in generate_reports.py) ---
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "")

# --- Data paths ---
DATA_DIR: Path = Path(os.getenv("DATA_DIR", "data"))
EXAMPLE_FILE_1: Path = Path(
    os.getenv(
        "EXAMPLE_FILE_1",
        str(DATA_DIR / "example_file_1.docx"),
    )
)
EXAMPLE_FILE_2: Path = Path(
    os.getenv(
        "EXAMPLE_FILE_2",
        str(DATA_DIR / "example_file_2.docx"),
    )
)

# --- Generation parameters ---
MAX_TOKENS: int = int(os.getenv("MAX_TOKENS", "1000"))
TEMPERATURE: float = float(os.getenv("TEMPERATURE", "0"))

# --- Project-relative output dirs ---
PROCESSED_DIR: Path = _PROJECT_ROOT / "processed"
TRANSCRIPTS_DIR: Path = PROCESSED_DIR / "transcripts"
GOLD_SOAP_DIR: Path = PROCESSED_DIR / "gold_soap"
EXTRACTED_JSON_DIR: Path = PROCESSED_DIR / "extracted_json"
FEW_SHOT_DIR: Path = PROCESSED_DIR / "few_shot_examples"
OUTPUTS_DIR: Path = _PROJECT_ROOT / "outputs"
RESULTS_DIR: Path = _PROJECT_ROOT / "results"
LOGS_DIR: Path = _PROJECT_ROOT / "logs"
PROMPTS_USED_DIR: Path = LOGS_DIR / "prompts_used"
PROMPTS_TEMPLATES_DIR: Path = _PROJECT_ROOT / "prompts"

# Two-shot variants (default)
VARIANTS: list[str] = ["A", "B", "C"]

# All supported variants — used for argparse choices validation
ALL_VARIANTS: list[str] = VARIANTS

PROMPT_TEMPLATE_FILES: dict[str, Path] = {
    "A":  PROMPTS_TEMPLATES_DIR / "variant_A_minimal_ro_twoshot.txt",
    "B":  PROMPTS_TEMPLATES_DIR / "variant_B_structured_ro_twoshot.txt",
    "C":  PROMPTS_TEMPLATES_DIR / "variant_C_structured_en_twoshot.txt",
}
