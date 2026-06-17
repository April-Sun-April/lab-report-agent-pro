# Architecture Overview

## High-level flow

1. Agent receives three local contexts: PDF guide, repository path, screenshot directory.
2. LLM function-calling loop decides tool sequence and arguments.
3. Tool outputs are validated and stored in execution history.
4. Evidence builder maps requirements to code/screenshot evidence.
5. Output writer emits:
   - `outputs/report_payload.json`
   - `outputs/report_draft.md`

## Tooling requirements coverage

- Distinct skill 1: `parse_lab_pdf`
- Distinct skill 2: `analyze_repo`
- Distinct skill 3: `analyze_screenshots`
- Optional skill 4: `fetch_web_context`

## Context bridge

Two standards are implemented:

1. Function-calling bridge (OpenAI chat tools)
2. MCP bridge (`lab_report_agent.mcp.server`)

## Reliability decisions

- Pydantic models validate tool arguments before execution.
- Agent enforces fallback tool execution if model skips required tools.
- Evidence-linked payload prevents unsupported claims.
- Risk notes surface low-confidence OCR and missing requirement matches.
