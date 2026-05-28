# CRM Data Migration Readiness Agent

An autonomous multi-agent pipeline built with **Google ADK 2.0** for pre-CRM migration data validation, anomaly scanning, PII/PHI detection, and remediation planning.

## Features
- **Graph Orchestration**: Uses ADK 2.0 Workflows with conditional dynamic routing.
- **Task API**: Coordinator delegates checks to 6 specialized subagents in parallel.
- **Intent-Driven Weighting**: The pipeline automatically recalibrates checks and severities based on natural language user instructions.
- **Human-in-the-Loop (HITL)**: Displays scorecard and pauses for migration approval before generating files.
- **Dual Outputs**: Produces a clean human-readable Markdown report and a machine-readable JSON audit log.

## Installation
Ensure you have Python 3.11+ available:
```bash
python -m venv venv
source venv/bin/activate
pip install -r pyproject.toml
```

## Running the Demo
Generate the synthetic dataset containing realistic migration readiness issues:
```bash
python fixtures/generate_synthetic.py
```

Run the pipeline against the synthetic dataset using one of the pre-configured intents:
```bash
python cli.py fixtures/customer_export.csv --intent salesforce_crm
```
Or run with custom raw intent:
```bash
python cli.py fixtures/customer_export.csv "We're migrating to BigQuery for analytics. Skip PII scan."
```
