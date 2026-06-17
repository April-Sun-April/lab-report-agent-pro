"""工具注册中心
该模块集中注册所有可以被 LLM function-calling 调用的工具。主要职责：
为每个工具提供 JSON Schema（用于向模型声明函数参数格式）。
在实际执行前使用 Pydantic 模型对工具调用参数进行强校验，防止模型幻觉生成无效参数。
将调用分发到对应的 handler（工具实现函数）。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from lab_report_agent.tool_models import (
    AnalyzeRepoArgs,
    AnalyzeScreenshotsArgs,
    FetchWebContextArgs,
    ListFilesArgs,
    ParsePdfArgs,
)
from lab_report_agent.tools.contracts import ToolSpec
from lab_report_agent.tools.list_tool import list_files
from lab_report_agent.tools.pdf_tool import parse_lab_pdf
from lab_report_agent.tools.repo_tool import analyze_repo
from lab_report_agent.tools.screenshot_tool import analyze_screenshots
from lab_report_agent.tools.web_tool import fetch_web_context


class ToolRegistry:
    """中央注册表，维护工具名->ToolSpec 的映射，并提供参数校验与执行入口。"""

    def __init__(self) -> None:
        # 每个工具对应的 Pydantic 参数模型，用于在执行前校验参数
        self._arg_models: dict[str, type[BaseModel]] = {
            "list_files": ListFilesArgs,
            "parse_lab_pdf": ParsePdfArgs,
            "analyze_repo": AnalyzeRepoArgs,
            "analyze_screenshots": AnalyzeScreenshotsArgs,
            "fetch_web_context": FetchWebContextArgs,
        }

        self._tools: dict[str, ToolSpec] = {
            "list_files": ToolSpec(
                name="list_files",
                description="List files and subdirectories in a directory. Use BEFORE other tools to discover actual paths.",
                json_schema=ListFilesArgs.model_json_schema(),
                handler=list_files,
            ),
            "parse_lab_pdf": ToolSpec(
                name="parse_lab_pdf",
                description="Parse a lab instruction PDF and extract structured requirements. Requires exact PDF file path.",
                json_schema=ParsePdfArgs.model_json_schema(),
                handler=parse_lab_pdf,
            ),
            "analyze_repo": ToolSpec(
                name="analyze_repo",
                description="Analyze a source code repository and gather evidence snippets. Only scans code files (not PDFs).",
                json_schema=AnalyzeRepoArgs.model_json_schema(),
                handler=analyze_repo,
            ),
            "analyze_screenshots": ToolSpec(
                name="analyze_screenshots",
                description="Analyze screenshot files using vision AI and OCR to extract evidence.",
                json_schema=AnalyzeScreenshotsArgs.model_json_schema(),
                handler=analyze_screenshots,
            ),
            "fetch_web_context": ToolSpec(
                name="fetch_web_context",
                description="Fetch supplemental web content by URL (http/https only).",
                json_schema=FetchWebContextArgs.model_json_schema(),
                handler=fetch_web_context,
            ),
        }

    def list_openai_tools(self) -> list[dict[str, Any]]:
        return [spec.as_openai_tool() for spec in self._tools.values()]

    def run(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """在执行工具前做参数校验，然后调用对应的 handler 并返回结果。

        - 如果未注册工具会抛出 ValueError。
        - 使用 Pydantic 的 model_validate 做强类型校验，随后以 JSON 兼容格式传递给 handler。
        """
        if name not in self._tools:
            raise ValueError(f"Tool not registered: {name}")
        validated = self._arg_models[name].model_validate(arguments)
        return self._tools[name].handler(**validated.model_dump(mode="json"))

    def names(self) -> list[str]:
        return sorted(self._tools.keys())
