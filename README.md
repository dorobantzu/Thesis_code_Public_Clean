# Romanian SOAP Report Generation Pipeline

This repository contains the code pipeline for a bachelor thesis on generating
Romanian SOAP medical reports from doctor-patient consultation transcripts with
a large language model.

The thesis evaluates whether an LLM can transform Romanian consultation
transcripts into structured SOAP reports and compares prompt variants with
automatic metrics and structural checks. The original experiment used a small,
confidential corpus of otitis-related consultations translated into Romanian,
with corresponding clinician-written SOAP reports.

This is research code only. It is not a clinical decision support system and
must not be used to generate patient documentation without expert review.

## What Is Included

- DOCX preprocessing code for extracting transcripts and reference SOAP reports.
- Prompt template construction for the thesis two-shot variants.
- Report generation code using the Anthropic Messages API.
- Structural sanity checks for generated SOAP outputs.
- ROUGE-L evaluation against reference SOAP reports.
- BERTScore evaluation with a multilingual model.
- Score-combination utilities.
- Public prompt templates with placeholders only.
- Public quantitative score tables from the thesis experiment.

## What Is Not Included

The clinical corpus is confidential and is intentionally excluded from this
public repository. The repository does not include:

- Raw DOC/DOCX/PDF consultation files.
- Extracted transcripts.
- Gold/reference SOAP reports.
- Generated SOAP reports.
- Prompts filled with real transcript text.
- Qualitative review documents containing clinical content.
- API keys or private environment files.

Because these materials are not public, this repository documents and preserves
the code pipeline, but it cannot fully reproduce the thesis experiment without
authorized access to the confidential corpus.

## Repository Structure

```text
.
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── prompts/
│   ├── variant_A_minimal_ro_twoshot.txt
│   ├── variant_B_structured_ro_twoshot.txt
│   └── variant_C_structured_en_twoshot.txt
├── results/
│   ├── quantitative_scores.csv
│   └── section_scores.csv
└── src/
    ├── config.py
    ├── docx_extract.py
    ├── preprocess_dataset.py
    ├── build_prompts.py
    ├── generate_reports.py
    ├── sanity_check_outputs.py
    ├── evaluate_rouge.py
    ├── evaluate_bertscore.py
    └── combine_scores.py
```

Runtime folders such as `data/`, `processed/`, `outputs/`, `logs/`, and
`private_data/` are ignored by Git.

## Installation

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

BERTScore may download the selected transformer model on first use. The default
backend is `xlm-roberta-base`.

## Configuration

Copy the example environment file and fill in local values:

```bash
cp .env.example .env
```

Set:

- `ANTHROPIC_API_KEY`: your Anthropic API key.
- `ANTHROPIC_MODEL`: the model ID used for generation.
- `DATA_DIR`: local path to the confidential DOCX corpus.
- `EXAMPLE_FILE_1` and `EXAMPLE_FILE_2`: two local DOCX files used as two-shot examples.

Do not commit `.env`, API keys, raw data, generated outputs, or filled prompts.

## Pipeline Order

1. Preprocess the confidential DOCX files:

```bash
python src/preprocess_dataset.py
```

Optionally specify a data directory:

```bash
python src/preprocess_dataset.py --data-dir /path/to/confidential_docx_folder
```

2. Build prompts without calling the API:

```bash
python src/generate_reports.py --dry-run
```

This writes filled prompts to `logs/prompts_used/`. These prompts may contain
clinical transcript text and must remain private.

3. Generate SOAP reports:

```bash
python src/generate_reports.py
```

Run selected variants if needed:

```bash
python src/generate_reports.py --variants A B C
```

4. Run structural sanity checks:

```bash
python src/sanity_check_outputs.py
```

5. Evaluate with ROUGE-L:

```bash
python src/evaluate_rouge.py
```

6. Evaluate with BERTScore:

```bash
python src/evaluate_bertscore.py
```

7. Combine scores:

```bash
python src/combine_scores.py
```

The generated runtime files are private by default and ignored by Git. Only
public quantitative score tables are included in this public version.

## Public Results

The `results/` directory contains public quantitative tables. Case identifiers
remain replaced with `case_01`, `case_02`, and so on as an NDA-conservative
default. These CSVs contain metric values only and do not contain transcript
text, reference SOAP text, generated SOAP text, or source filenames.
