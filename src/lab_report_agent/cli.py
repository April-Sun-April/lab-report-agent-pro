"""命令行入口模块
此模块提供两个命令：
run：启动 Agent 的一次完整运行，输入为实验标题、PDF 路径、代码仓库路径和截图目录。
mcp：启动 MCP 服务，将工具以 MCP 接口暴露出来，允许外部 MCP 客户端调用。
仅包含轻量的参数解析与对 LabReportAgent / mcp.server 的调用。
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich import print

from lab_report_agent.mcp.server import run_server
from lab_report_agent.models import AgentInput
from lab_report_agent.orchestration import LabReportAgent

# Typer CLI 应用实例
app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.command()
def run(
    lab_title: str = typer.Option(..., help="Lab title for the report."),
    pdf: Path = typer.Option(..., exists=True, readable=True, help="Path to the lab guide PDF."),
    repo: Path = typer.Option(..., exists=True, file_okay=False, help="Path to the code repository."),
    shots: Path = typer.Option(
        ..., exists=True, file_okay=False, help="Path to the screenshots directory."
    ),
) -> None:
    """启动 Agent 的主流程并输出结果路径。
    只负责参数收集并构造 AgentInput，实际工作由 LabReportAgent.run() 执行。
    """

    agent = LabReportAgent()
    result = agent.run(
        AgentInput(
            lab_title=lab_title,
            pdf_path=pdf,
            repo_path=repo,
            screenshots_dir=shots,
        )
    )
    print(f"[green]JSON output:[/green] {result.output_json_path}")
    print(f"[green]Markdown output:[/green] {result.output_markdown_path}")
    print(f"[cyan]Status:[/cyan] {result.payload.completion_status}")


@app.command()
def chat() -> None:
    """Start interactive chat mode for natural-language agent interaction."""

    agent = LabReportAgent()
    agent.chat()


@app.command()
def mcp() -> None:
    """启动 MCP 服务，暴露工具为 MCP 可调用接口。"""

    run_server()


if __name__ == "__main__":
    app()
