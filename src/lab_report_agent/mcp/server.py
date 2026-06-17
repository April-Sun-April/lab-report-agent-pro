from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from lab_report_agent.tools.list_tool import list_files
from lab_report_agent.tools.pdf_tool import parse_lab_pdf
from lab_report_agent.tools.repo_tool import analyze_repo
from lab_report_agent.tools.screenshot_tool import analyze_screenshots
from lab_report_agent.tools.web_tool import fetch_web_context

mcp = FastMCP("lab-report-agent-pro")


@mcp.tool()
def mcp_list_files(root_path: str) -> dict[str, Any]:
    return list_files(root_path=root_path)


@mcp.tool()
def mcp_parse_lab_pdf(pdf_path: str, max_chars: int = 80_000) -> dict[str, Any]:
    return parse_lab_pdf(pdf_path=pdf_path, max_chars=max_chars)


@mcp.tool()
def mcp_analyze_repo(
    repo_path: str,
    requirement_hints: list[str] | None = None,
    max_files: int = 150,
) -> dict[str, Any]:
    return analyze_repo(repo_path=repo_path, requirement_hints=requirement_hints, max_files=max_files)


@mcp.tool()
def mcp_analyze_screenshots(
    screenshots_dir: str,
    max_files: int = 20,
    enable_ocr: bool = True,
) -> dict[str, Any]:
    return analyze_screenshots(
        screenshots_dir=screenshots_dir,
        max_files=max_files,
        enable_ocr=enable_ocr,
    )


@mcp.tool()
def mcp_fetch_web_context(url: str, max_chars: int = 8_000) -> dict[str, Any]:
    return fetch_web_context(url=url, max_chars=max_chars)


def run_server() -> None:
    mcp.run()
