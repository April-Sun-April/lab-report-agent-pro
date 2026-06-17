"""核心数据模型（Pydantic）
此模块定义了 Agent 在各阶段使用的结构化模型：输入、PDF 解析结果、仓库分析结果、截图分析结果、
工具调用记录、证据链接与最终的报告 payload。所有工具返回值都被序列化为这些模型对应的 dict。
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentInput(BaseModel):
    """Agent 的输入参数集合（来自 CLI 或示例 JSON）。"""

    lab_title: str = Field(..., min_length=3)
    pdf_path: Path
    repo_path: Path
    screenshots_dir: Path


class RequirementItem(BaseModel):
    """表示从 PDF 中抽取到的一条 requirement/步骤候选项。"""

    id: str
    text: str
    section: str
    priority: Literal["must", "should", "optional"] = "must"


class PDFExtractionResult(BaseModel):
    """PDF 解析结果，包含目标、候选 requirement 列表与摘录文本。"""

    title: str | None = None
    objectives: list[str] = Field(default_factory=list)
    requirements: list[RequirementItem] = Field(default_factory=list)
    grading_rubric: list[str] = Field(default_factory=list)
    raw_excerpt: str


class CodeEvidence(BaseModel):
    """代码证据条目：文件路径、上下文片段与匹配理由。"""

    id: str
    file_path: str
    snippet: str
    reason: str


class RepoAnalysisResult(BaseModel):
    """仓库分析汇总：概要、实现/未实现提示列表与证据集合。"""

    summary: str
    implemented_features: list[str] = Field(default_factory=list)
    missing_features: list[str] = Field(default_factory=list)
    evidence: list[CodeEvidence] = Field(default_factory=list)


class ScreenshotEvidence(BaseModel):
    """截图证据：文件路径、提取文本、置信度与解释信号。"""

    id: str
    file_path: str
    extracted_text: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    interpreted_signal: str


class ScreenshotAnalysisResult(BaseModel):
    """截图分析结果集合。"""

    summary: str
    evidence: list[ScreenshotEvidence] = Field(default_factory=list)


class ToolCallRecord(BaseModel):
    """记录一次工具调用的基本信息，供最终报告溯源使用。"""

    tool_name: str
    arguments: dict[str, Any]
    status: Literal["ok", "error"]
    message: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvidenceLink(BaseModel):
    """将一个结论/claim 关联到若干证据 ID，并给出置信度评估。"""

    claim: str
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ReportPayload(BaseModel):
    """最终输出的报告 payload，包含 executive summary 与溯源信息。"""

    lab_title: str
    executive_summary: str
    completion_status: Literal["complete", "partial", "insufficient_evidence"]
    requirement_tracking: list[EvidenceLink] = Field(default_factory=list)
    implementation_notes: list[str] = Field(default_factory=list)
    screenshot_findings: list[str] = Field(default_factory=list)
    risk_notes: list[str] = Field(default_factory=list)
    tool_history: list[ToolCallRecord] = Field(default_factory=list)


class AgentRunResult(BaseModel):
    """Agent 运行的最终返回类型：payload + 输出文件路径。"""

    payload: ReportPayload
    output_json_path: str
    output_markdown_path: str
