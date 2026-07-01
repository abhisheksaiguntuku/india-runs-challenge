# Intelligent Candidate Discovery & Ranking Pipeline (Track 1)

This repository contains the solution for the **Intelligent Candidate Discovery & Ranking Challenge** (Track 1) under the **INDIA RUNS** hiring initiative by Redrob AI.

## Project Structure
*   `rank.py` - Standard command-line interface to parse the candidate pool, screen for honeypots, apply filters, score and rank candidates.
*   `submission.csv` - Generated top 100 candidate ranking in the required CSV structure.
*   `submission.xlsx` - Excel version of the submission file.
*   `submission_metadata.yaml` - Mandatory metadata file outlining team composition, methodologies, and environmental stats.
*   `requirements.txt` - Project dependencies list.

## Installation
Make sure you have Python 3.8+ installed. You can install the required dependencies (mainly `pandas` and `openpyxl`) via:

```bash
pip install -r requirements.txt
```

## How to Reproduce the Submission
To run the ranking pipeline on the candidate dataset, execute the following command:

```bash
python rank.py --candidates ./path/to/candidates.jsonl --out ./submission.csv
```

Example (using the default relative path of the dataset):
```bash
python rank.py --candidates "./[PUB] India_runs_data_and_ai_challenge/India_runs_data_and_ai_challenge/candidates.jsonl" --out "./submission.csv"
```

## Methodology Highlights
1.  **Honeypot Exclusion:** We screen the candidate pool to identify and exclude profiles containing logical inconsistencies. This includes detecting candidates claiming expert proficiency in 5+ skills with 0 months of use, or whose career history indicates they worked at startups prior to their actual founding years (e.g. CRED founded in 2018, Sarvam AI in 2023).
2.  **Hard Constraint Filtering:** We disqualify candidates with consulting-only backgrounds (no product/startup experience), pure vision/speech specialists who lack NLP exposure, or candidates who have shifted into pure manager/executive roles.
3.  **Core Relevance Scoring:** Candidates are scored against the founding Senior AI Engineer requirements, prioritizing candidates with 5-9 years of experience, hands-on coding expertise, and production-level NLP, Information Retrieval (IR), and Vector Database skills.
4.  **Behavioral Signal Adjustments:** Multiplicative modifiers reward candidates who are open-to-work, active on the platform, and responsive to recruiter outreach, while penalizing long notice periods (e.g. >90 days).
