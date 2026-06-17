from datetime import UTC, datetime

from lab_report_agent.models import (
    CodeEvidence,
    PDFExtractionResult,
    RepoAnalysisResult,
    RequirementItem,
    ScreenshotAnalysisResult,
    ScreenshotEvidence,
    ToolCallRecord,
)
from lab_report_agent.orchestration.evidence import build_report_payload


def test_build_report_payload() -> None:
    pdf = PDFExtractionResult(
        title="Lab",
        objectives=["Build agent"],
        requirements=[
            RequirementItem(id="REQ-1", text="Implement tool calls", section="A", priority="must")
        ],
        grading_rubric=["Execution"],
        raw_excerpt="content",
    )

    repo = RepoAnalysisResult(
        summary="ok",
        implemented_features=["tool calls"],
        missing_features=[],
        evidence=[
            CodeEvidence(
                id="CODE-1",
                file_path="src/main.py",
                snippet="def main(): pass",
                reason="pattern",
            )
        ],
    )

    shots = ScreenshotAnalysisResult(
        summary="ok",
        evidence=[
            ScreenshotEvidence(
                id="SHOT-1",
                file_path="shot.png",
                extracted_text="success",
                confidence=0.8,
                interpreted_signal="execution_status_detected",
            )
        ],
    )

    history = [
        ToolCallRecord(
            tool_name="parse_lab_pdf",
            arguments={"pdf_path": "x.pdf"},
            status="ok",
            message="done",
            timestamp=datetime.now(UTC),
        )
    ]

    payload = build_report_payload("Lab 3", pdf, repo, shots, history)

    assert payload.lab_title == "Lab 3"
    assert payload.completion_status in {"complete", "partial", "insufficient_evidence"}
    assert payload.requirement_tracking
