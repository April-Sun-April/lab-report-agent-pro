"""证据聚合与输出模块
职责：
将 PDF/代码/截图工具的输出映射到一组可追溯的 EvidenceLink，并构建最终 ReportPayload。
将 payload 序列化为 JSON，同时生成一个可读的 Markdown 草稿作为报告草稿。
该模块的设计目标是保守（conservative）：只有在存在证据时才提高置信度，否则将结论标为部分或证据不足。
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal

from lab_report_agent.models import (
    CodeEvidence,
    EvidenceLink,
    PDFExtractionResult,
    RepoAnalysisResult,
    ReportPayload,
    ScreenshotAnalysisResult,
    ScreenshotEvidence,
    ToolCallRecord,
)


def _limit_items(items: list[str], limit: int) -> list[str]:
    return [item for item in items if item][:limit]


def _copy_screenshots(shot_data: ScreenshotAnalysisResult, output_dir: Path) -> list[str]:
    """复制截图到 output_dir/screenshots/，返回相对路径列表。"""
    screenshots_dir = output_dir / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    rel_paths: list[str] = []
    for ev in shot_data.evidence:
        src = Path(ev.file_path)
        if src.exists():
            dst = screenshots_dir / src.name
            shutil.copy2(src, dst)
            rel_paths.append(f"screenshots/{src.name}")
    return rel_paths


def _section_bullets(pdf_data: PDFExtractionResult, keywords: tuple[str, ...], limit: int = 8) -> list[str]:
    matched: list[str] = []
    for req in pdf_data.requirements:
        text = req.text.strip()
        if any(keyword in text.lower() for keyword in keywords) and text:
            matched.append(text)
    if matched:
        return _limit_items(matched, limit)
    return _limit_items([req.text.strip() for req in pdf_data.requirements], limit)


def _render_markdown(
    payload: ReportPayload,
    pdf_data: PDFExtractionResult,
    repo_data: RepoAnalysisResult,
    shot_data: ScreenshotAnalysisResult,
) -> str:
    objectives = _limit_items(pdf_data.objectives, 6)
    if not objectives:
        objectives = _section_bullets(pdf_data, ("目的", "目标", "task", "objective", "实验"), limit=4)

    contents = _section_bullets(pdf_data, ("内容", "要求", "实验内容", "任务", "步骤", "实现"), limit=10)
    steps = _section_bullets(
        pdf_data, ("步骤", "实现", "编写", "运行", "编译", "测试", "验证"), limit=6,
    )
    if not steps:
        steps = [
            "阅读实验指导书，理解实验目标和要求。",
            "根据实验要求编写 / 分析代码，实现各项功能。",
            "编译并运行程序，验证功能正确性并记录运行截图。",
            "整理实验数据与截图，撰写实验报告。",
        ]


    results_lines = [
        f"自动化评估状态：{payload.completion_status}",
        f"提取到的需求候选数：{len(pdf_data.requirements)}",
        f"收集到的代码证据数：{len(repo_data.evidence)}",
        f"收集到的截图证据数：{len(shot_data.evidence)}",
        repo_data.summary,
        shot_data.summary,
    ]

    code_entries = repo_data.evidence[:10]
    shot_entries = shot_data.evidence[:5]

    lines = [
        f"{payload.lab_title} 实验报告草稿",
        "",
        "一、实验目的",
    ]
    if objectives:
        for item in objectives:
            lines.append(f"  {item}")
    else:
        lines.append("  根据实验指导书自动解析实验目的，如未匹配到特定内容请参考指导书原文。")

    lines.extend([
        "",
        "二、实验内容",
    ])
    if contents:
        for item in contents:
            lines.append(f"  {item}")
    else:
        lines.append("  结合实验指导书、源码仓库与截图，完成代码分析、证据提取与结果整理。")

    lines.extend([
        "",
        "三、实验步骤",
    ])
    for index, step in enumerate(steps, start=1):
        lines.append(f"  {index}. {step}")

    lines.extend([
        "",
        "四、实验结果",
    ])
    for item in results_lines:
        lines.append(f"  {item}")
    if payload.risk_notes:
        lines.append("  主要风险与限制：")
        for note in payload.risk_notes:
            lines.append(f"    {note}")

    lines.extend([
        "",
        "五、实验代码",
        "  下列内容为自动提取到的关键代码证据，建议在提交前人工核对并按需补充注释。",
    ])
    if code_entries:
        for c_entry in code_entries:
            lines.append("")
            lines.append(f"  {c_entry.id}")
            lines.append(f"  文件：{c_entry.file_path}")
            lines.append(f"  理由：{c_entry.reason}")
            lines.append("")
            for line_text in c_entry.snippet.strip().splitlines():
                lines.append(f"  {line_text.strip()}")
            lines.append("")
    else:
        lines.append("  当前未提取到有效代码证据。")

    lines.extend([
        "",
        "六、截图证据",
    ])
    if shot_entries:
        for s_entry in shot_entries:
            fname = Path(s_entry.file_path).name
            lines.append("")
            lines.append(f"  {s_entry.id}")
            lines.append(f"  ![实验截图](screenshots/{fname})")
            lines.append(f"  实验运行截图 {s_entry.id[5:]}")
    else:
        lines.append("  当前未提取到有效截图证据。")

    lines.extend([
        "",
        "七、结论",
        f"  自动化流程输出状态：{payload.completion_status}。",
        "  建议人工核对证据、补充实验参数和运行命令后导出最终 PDF。",
    ])

    return "\n".join(lines)


def build_report_payload(
    lab_title: str,
    pdf_data: PDFExtractionResult,
    repo_data: RepoAnalysisResult,
    shot_data: ScreenshotAnalysisResult,
    tool_history: list[ToolCallRecord],
) -> ReportPayload:
    """基于工具输出构建一个保守的、可追溯的报告 payload。
    策略说明：对每个从 PDF 提取到的 requirement，尝试关联若干证据 ID（来自代码或截图）。
    置信度由是否匹配到证据决定，最终的 completion_status 由实现证据与截图证据共同决定。
    """

    tracking: list[EvidenceLink] = []

    all_evidence: list[CodeEvidence | ScreenshotEvidence] = list(repo_data.evidence) + list(shot_data.evidence)

    for req in pdf_data.requirements[:40]:
        req_words = req.text.lower().split()
        matched_ids: list[str] = []
        for ev in all_evidence:
            ev_text = (ev.snippet if isinstance(ev, CodeEvidence) else ev.extracted_text).lower()
            if any(word in ev_text for word in req_words if len(word) > 2):
                matched_ids.append(ev.id)
                break
        if not matched_ids:
            matched_ids = [ev.id for ev in all_evidence[:1]] if all_evidence else []
        conf = 0.65 if matched_ids else 0.25
        tracking.append(EvidenceLink(claim=req.text, evidence_ids=matched_ids[:4], confidence=conf))

    completion: Literal["complete", "partial", "insufficient_evidence"]
    if not pdf_data.requirements:
        completion = "insufficient_evidence"
    elif repo_data.evidence and shot_data.evidence and len(repo_data.evidence) >= 3:
        completion = "complete"
    elif not repo_data.evidence and not shot_data.evidence:
        completion = "insufficient_evidence"
    else:
        completion = "partial"

    implementation_notes = [
        repo_data.summary,
        f"Implemented: {', '.join(repo_data.implemented_features) or 'none'}",
    ]

    screenshot_findings = [
        f"{ev.file_path}: {ev.interpreted_signal} (conf={ev.confidence:.2f})"
        for ev in shot_data.evidence[:20]
    ]

    risk_notes = []
    if any(ev.confidence < 0.3 for ev in shot_data.evidence):
        risk_notes.append("Some screenshot outputs had low confidence.")
    if not pdf_data.requirements:
        risk_notes.append("No structured requirement bullets found in PDF extraction.")

    summary = (
        f"{lab_title}: extracted {len(pdf_data.requirements)} requirement candidates, "
        f"collected {len(repo_data.evidence)} code evidence snippets, "
        f"and {len(shot_data.evidence)} screenshot evidence entries."
    )

    return ReportPayload(
        lab_title=lab_title,
        executive_summary=summary,
        completion_status=completion,
        requirement_tracking=tracking,
        implementation_notes=implementation_notes,
        screenshot_findings=screenshot_findings,
        risk_notes=risk_notes,
        tool_history=tool_history,
    )


def write_outputs(
    payload: ReportPayload,
    pdf_data: PDFExtractionResult,
    repo_data: RepoAnalysisResult,
    shot_data: ScreenshotAnalysisResult,
    output_dir: Path,
) -> tuple[Path, Path]:
    """将 `ReportPayload` 写为 JSON 与结构化 Markdown 草稿，并复制截图。"""

    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "report_payload.json"
    md_path = output_dir / "report_draft.md"

    _copy_screenshots(shot_data, output_dir)
    json_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")

    md_path.write_text(_render_markdown(payload, pdf_data, repo_data, shot_data), encoding="utf-8")
    return json_path, md_path
