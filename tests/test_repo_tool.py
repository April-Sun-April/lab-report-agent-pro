from pathlib import Path

from lab_report_agent.tools.repo_tool import analyze_repo


def test_analyze_repo_collects_evidence(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        """
def compute_score(x):
    return x + 1

class Runner:
    pass
""",
        encoding="utf-8",
    )

    result = analyze_repo(str(tmp_path), requirement_hints=["compute_score"], max_files=20)

    assert result["summary"]
    assert len(result["evidence"]) >= 1
    assert "compute_score" in result["implemented_features"]
