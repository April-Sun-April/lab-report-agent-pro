"""工具参数模型
这些 Pydantic 模型用于对来自 LLM 的工具调用参数进行强校验，防止模型生成非法或不安全的输入。
在 ToolRegistry.run() 中会使用这些模型进行校验。
"""

from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class ParsePdfArgs(BaseModel):
    """parse_lab_pdf 的参数模型：PDF 路径与截取长度。"""

    pdf_path: str
    max_chars: int = Field(default=80_000, ge=1000, le=200_000)


class AnalyzeRepoArgs(BaseModel):
    """analyze_repo 的参数模型：仓库路径、提示词列表与扫描上限。"""

    repo_path: str
    requirement_hints: list[str] = Field(default_factory=list)
    max_files: int = Field(default=150, ge=10, le=500)


class AnalyzeScreenshotsArgs(BaseModel):
    """analyze_screenshots 的参数模型：截图目录、上限与是否启用 OCR。"""

    screenshots_dir: str
    max_files: int = Field(default=20, ge=1, le=100)
    enable_ocr: bool = True


class ListFilesArgs(BaseModel):
    """list_files 的参数模型：目录路径。"""

    root_path: str


class FetchWebContextArgs(BaseModel):
    """fetch_web_context 的参数模型（URL 与截取长度）。"""

    url: HttpUrl
    max_chars: int = Field(default=8_000, ge=500, le=20_000)
