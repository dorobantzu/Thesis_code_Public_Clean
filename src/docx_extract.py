"""
DOCX extraction module.

Reads a Romanian medical consultation DOCX file and returns:
  - transcript text (everything before the SOAP report heading)
  - gold/reference SOAP report split into S, O, A, P sections

The DOCX files each contain:
  1. A Romanian doctor-patient transcript.
  2. A Romanian reference SOAP report, introduced by a heading like
     "Raport", "Raport MB", "Rapportage", or similar.
"""

import logging
import re
from pathlib import Path
from typing import TypedDict

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

logger = logging.getLogger(__name__)

# Headings that mark the start of the SOAP report section
REPORT_HEADING_PATTERNS = re.compile(
    r"^\s*(raport|rapportage|soap report|medical report)\b",
    re.IGNORECASE,
)

# SOAP section headers — matches lines like "S:", "S :", "S.\n", "Subiectiv:", etc.
# We only want the canonical S/O/A/P labels.
SOAP_SECTION_PATTERN = re.compile(
    r"^\s*([SOAP])\s*[:\.\-]\s*",
    re.IGNORECASE,
)

# Dutch SOEP → Romanian SOAP mapping
SECTION_MAP = {
    "S": "S",
    "O": "O",
    "E": "A",  # Dutch "Evaluatie" maps to Assessment
    "A": "A",
    "P": "P",
}


class SoapSections(TypedDict):
    S: str
    O: str
    A: str
    P: str


class ExtractedDocument(TypedDict):
    file_path: str
    file_stem: str
    transcript: str
    soap: SoapSections
    soap_text: str


def _iter_block_texts(doc: Document) -> list[str]:
    """
    Return all text blocks from the document in order, including table cells.
    Each paragraph and each table cell is one entry.
    """
    blocks: list[str] = []
    for element in doc.element.body:
        tag = element.tag.split("}")[-1] if "}" in element.tag else element.tag
        if tag == "p":
            para = Paragraph(element, doc)
            text = para.text.strip()
            if text:
                blocks.append(text)
        elif tag == "tbl":
            table = Table(element, doc)
            for row in table.rows:
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text:
                        blocks.append(cell_text)
    return blocks


def _find_report_start(blocks: list[str]) -> int:
    """Return the index of the block that starts the SOAP report section, or -1."""
    for i, block in enumerate(blocks):
        if REPORT_HEADING_PATTERNS.match(block):
            return i
    # Fallback: look for a block that is exactly one of the SOAP section markers
    for i, block in enumerate(blocks):
        if re.match(r"^\s*S\s*[:\.\-]\s*", block):
            return i
    return -1


def _parse_soap_sections(blocks: list[str]) -> SoapSections:
    """
    Parse SOAP sections from a list of text blocks.
    Handles both inline format ("S: text here") and heading + following blocks.
    """
    soap: dict[str, list[str]] = {"S": [], "O": [], "A": [], "P": []}
    current_section: str | None = None

    for block in blocks:
        # Check if this block starts with a SOAP section marker
        match = re.match(r"^\s*([SOEAePp])\s*[:\.\-]\s*(.*)", block, re.DOTALL)
        if match:
            raw_key = match.group(1).upper()
            mapped_key = SECTION_MAP.get(raw_key)
            if mapped_key in soap:
                current_section = mapped_key
                rest = match.group(2).strip()
                if rest:
                    soap[current_section].append(rest)
                continue

        # Also handle a block that IS just "S", "O", "A", "P" as a heading
        solo = re.match(r"^\s*([SOEAePp])\s*$", block)
        if solo:
            raw_key = solo.group(1).upper()
            mapped_key = SECTION_MAP.get(raw_key)
            if mapped_key in soap:
                current_section = mapped_key
                continue

        # Append to current section
        if current_section is not None:
            soap[current_section].append(block)

    result: SoapSections = {
        "S": "\n".join(soap["S"]).strip(),
        "O": "\n".join(soap["O"]).strip(),
        "A": "\n".join(soap["A"]).strip(),
        "P": "\n".join(soap["P"]).strip(),
    }

    # Warn on missing sections
    for key in ["S", "O", "A", "P"]:
        if not result[key]:  # type: ignore[literal-required]
            logger.warning("SOAP section '%s' is empty or missing.", key)

    return result


def _soap_to_text(soap: SoapSections) -> str:
    parts = []
    for key in ["S", "O", "A", "P"]:
        parts.append(f"{key}:\n{soap[key]}")  # type: ignore[literal-required]
    return "\n\n".join(parts)


def extract_docx(file_path: str | Path) -> ExtractedDocument:
    """
    Extract transcript and reference SOAP report from a Romanian medical DOCX file.

    Returns a dict with keys:
      file_path, file_stem, transcript, soap (dict S/O/A/P), soap_text.

    Raises FileNotFoundError if the file does not exist.
    Logs warnings for missing SOAP sections; does not invent content.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"DOCX file not found: {path}")

    logger.info("Extracting: %s", path.name)
    doc = Document(str(path))
    blocks = _iter_block_texts(doc)

    if not blocks:
        raise ValueError(f"No text found in {path.name}")

    report_start = _find_report_start(blocks)

    if report_start == -1:
        logger.warning(
            "Could not find a report heading in %s. "
            "Will attempt to parse SOAP from the entire document.",
            path.name,
        )
        transcript_blocks = []
        soap_blocks = blocks
    else:
        transcript_blocks = blocks[:report_start]
        soap_blocks = blocks[report_start:]

    transcript = "\n\n".join(transcript_blocks).strip()
    soap = _parse_soap_sections(soap_blocks)
    soap_text = _soap_to_text(soap)

    return ExtractedDocument(
        file_path=str(path),
        file_stem=path.stem,
        transcript=transcript,
        soap=soap,
        soap_text=soap_text,
    )
