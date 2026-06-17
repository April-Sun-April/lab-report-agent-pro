from pathlib import Path

from PIL import Image

from lab_report_agent.tools.screenshot_tool import analyze_screenshots


def test_analyze_screenshots_without_ocr(tmp_path: Path) -> None:
    image_path = tmp_path / "shot.png"
    image = Image.new("RGB", (100, 60), color=(255, 255, 255))
    image.save(image_path)

    result = analyze_screenshots(str(tmp_path), max_files=5, enable_ocr=False)

    assert result["summary"]
    assert len(result["evidence"]) == 1
    assert result["evidence"][0]["file_path"].endswith("shot.png")
