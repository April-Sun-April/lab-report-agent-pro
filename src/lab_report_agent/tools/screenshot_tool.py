"""截图收集工具
读取截图目录中的图片文件，返回文件路径和基本元信息。
截图内容嵌入最终报告，不在此处分析。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from lab_report_agent.models import ScreenshotAnalysisResult, ScreenshotEvidence

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def _image_metadata(image_path: Path) -> tuple[str, float, str]:
    """读取图片元数据，返回 (描述文本, 置信度, 信号)。"""
    try:
        image = Image.open(image_path)
        size = image_path.stat().st_size
        w, h = image.size
        fmt = image.format or image_path.suffix.upper().lstrip(".")
        desc = f"{fmt} {w}x{h}px, {size // 1024} KB"
        return desc, 0.3, "image_captured"
    except Exception:
        return "unreadable", 0.0, "no_text_detected"


def analyze_screenshots(
    screenshots_dir: str,
    max_files: int = 20,
    enable_ocr: bool = True,  # noqa: ARG001  kept for backward compat
) -> dict[str, Any]:
    """收集截图目录中的图片文件并返回元信息。
    图片内容将在生成报告时直接嵌入 Markdown。
    """

    root = Path(screenshots_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Invalid screenshots dir: {screenshots_dir}")

    evidence: list[ScreenshotEvidence] = []
    files = [
        p
        for p in sorted(root.iterdir())
        if p.is_file() and p.suffix.lower() in SUPPORTED_IMAGE_EXTS
    ][:max_files]

    for image_path in files:
        desc, confidence, signal = _image_metadata(image_path)
        evidence.append(
            ScreenshotEvidence(
                id=f"SHOT-{len(evidence) + 1}",
                file_path=str(image_path),
                extracted_text=desc,
                confidence=confidence,
                interpreted_signal=signal,
            )
        )

    summary = (
        f"Collected {len(files)} screenshots. "
        f"{sum(1 for e in evidence if e.confidence > 0)} images readable."
    )

    result = ScreenshotAnalysisResult(summary=summary, evidence=evidence)
    return result.model_dump()
