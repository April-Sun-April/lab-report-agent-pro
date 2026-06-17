"""PDF 解析工具
功能：从实验指导书（PDF）中提取结构化信息：实验目标、要求条目与评分要点。
实现说明：
使用 pypdf.PdfReader 读取文本，合并为一个长字符串后截取 max_chars 作为预览。
简单基于正则与关键字匹配提取候选的 requirement 列表，并对优先级做启发式判断（must/should/optional）。
注意：该解析器为轻量实现，适合作为上游证据来源；遇到复杂布局或表格时可能需要更强的 OCR/布局解析工具。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from lab_report_agent.models import PDFExtractionResult, RequirementItem


def parse_lab_pdf(pdf_path: str, max_chars: int = 80_000) -> dict[str, Any]:
    """解析 PDF 并返回序列化的 PDFExtractionResult。
    返回值为 dict，便于通过工具注册表直接传递给上层流程。
    """

    path = Path(pdf_path)
    if not path.exists() or path.suffix.lower() != ".pdf":
        raise FileNotFoundError(f"Invalid PDF path: {pdf_path}")

    reader = PdfReader(str(path))
    chunks: list[str] = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            chunks.append(page_text.strip())

    raw_text = "\n\n".join(chunks)
    raw_excerpt = raw_text[:max_chars]

    lines = [ln.strip() for ln in raw_excerpt.splitlines() if ln.strip()]
    objectives: list[str] = []
    rubric: list[str] = []
    requirements: list[RequirementItem] = []

    for idx, line in enumerate(lines):
        lower = line.lower()
        if "objective" in lower or "实验目标" in line:
            objectives.append(line)
        if "评分" in line or "rubric" in lower or "grade" in lower:
            rubric.append(line)
        if re.search(r"^(\d+[\.)]|[-*])\s+", line):
            priority = "must"
            if any(k in lower for k in ["optional", "可选"]):
                priority = "optional"
            elif any(k in lower for k in ["should", "建议"]):
                priority = "should"
            requirements.append(
                RequirementItem(
                    id=f"REQ-{idx+1}",
                    text=line,
                    section="extracted-list",
                    priority=priority,  # type: ignore[arg-type]
                )
            )

    result = PDFExtractionResult(
        title=lines[0] if lines else None,
        objectives=objectives[:20],
        requirements=requirements[:120],
        grading_rubric=rubric[:60],
        raw_excerpt=raw_excerpt,
    )
    return result.model_dump()
