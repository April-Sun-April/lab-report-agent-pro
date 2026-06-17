# Lab Report Agent Pro

A production-style single-purpose AI agent that creates evidence-driven lab report drafts from:

- Lab guide PDFs
- Local experiment code repositories
- Execution screenshots

The project includes both:

- LLM function-calling orchestration
- MCP server exposing the same tools

## Core capabilities

1. Parse and structure requirements from a PDF lab manual.
2. Analyze source code to extract implemented features and evidence.
3. Extract textual evidence from screenshots via OCR and image metadata.
4. Build a traceable report payload where every conclusion links to evidence.

## Quick start

1. Create and activate a Python 3.11+ virtual environment.
2. Install dependencies:

   pip install -e .[dev]

3. Create environment file:

   copy .env.example .env

4. Set your API key in `.env`.

## Run agent

lab-agent run --pdf path/to/guide.pdf --repo path/to/repo --shots path/to/screenshots

Outputs are saved to the configured output directory (default `outputs/`).

## Run MCP server

lab-agent mcp

The MCP server exposes the same tools so other MCP-compatible clients can call them.

## Run tests

pytest -q

## Suggested folder inputs

- PDF: one experiment instruction document
- Repo: project folder containing source code
- Screenshots: 3-10 images showing execution results
