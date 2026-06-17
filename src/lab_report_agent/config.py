"""运行时配置管理
使用 pydantic-settings 从 .env 加载运行时配置（如果存在），并对关键参数提供默认值。
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """封装运行时配置项。
    常见配置：
    OPENAI_API_KEY：可选，但若运行 LLM 部分必须提供。
    OPENAI_MODEL：模型名，默认使用一个小型可用模型作为示例。
    LAB_AGENT_MAX_STEPS：LLM 最大交互轮数。
    LAB_AGENT_OUTPUT_DIR：输出目录。
    LAB_AGENT_ENABLE_OCR：是否启用截图 OCR。
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")

    max_steps: int = Field(default=10, alias="LAB_AGENT_MAX_STEPS")
    output_dir: Path = Field(default=Path("outputs"), alias="LAB_AGENT_OUTPUT_DIR")

    enable_vision: bool = Field(default=True, alias="LAB_AGENT_ENABLE_VISION")
    enable_ocr: bool = Field(default=True, alias="LAB_AGENT_ENABLE_OCR")

    max_pdf_chars: int = Field(default=80_000, alias="LAB_AGENT_MAX_PDF_CHARS", ge=1000, le=500_000)
    max_repo_files: int = Field(default=150, alias="LAB_AGENT_MAX_REPO_FILES", ge=10, le=1000)
    max_screenshot_files: int = Field(default=20, alias="LAB_AGENT_MAX_SCREENSHOT_FILES", ge=1, le=200)


settings = Settings()
