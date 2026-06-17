"""Agent 编排器模块
支持两种模式：
- run: 批处理模式，输入参数后全自动运行并输出报告
- chat: 交互式对话模式，用户通过自然语言与 Agent 交互
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rich.console import Console

from lab_report_agent.config import settings
from lab_report_agent.llm import FunctionCallingClient
from lab_report_agent.models import (
    AgentInput,
    AgentRunResult,
    PDFExtractionResult,
    RepoAnalysisResult,
    ScreenshotAnalysisResult,
    ToolCallRecord,
)
from lab_report_agent.orchestration.evidence import (
    _copy_screenshots,
    build_report_payload,
    write_outputs,
)
from lab_report_agent.tools import ToolRegistry


class LabReportAgent:
    """主 Agent 编排器类。"""

    def __init__(self) -> None:
        self.console = Console()
        self.registry = ToolRegistry()
        self.llm = FunctionCallingClient()
        self.system_prompt = self._load_system_prompt()

    def _load_system_prompt(self) -> str:
        prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "system_prompt.txt"
        return prompt_path.read_text(encoding="utf-8")

    # ── 核心工具调用循环（run / chat 共用）──────────────────────────────

    def _execute_tool_loop(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        captured_outputs: dict[str, dict[str, Any]] | None = None,
        tool_history: list[ToolCallRecord] | None = None,
        max_steps: int | None = None,
        verbose: bool = False,
    ) -> tuple[list[dict[str, Any]], list[ToolCallRecord], dict[str, dict[str, Any]]]:
        """LLM function-calling 循环，直到 LLM 停止下发工具或达到 max_steps。"""

        if captured_outputs is None:
            captured_outputs = {}
        if tool_history is None:
            tool_history = []
        if max_steps is None:
            max_steps = settings.max_steps

        for _ in range(max_steps):
            response = self.llm.create(messages=messages, tools=tools)

            if response.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": response.content or "",
                        "tool_calls": [
                            {
                                "id": c.id,
                                "type": "function",
                                "function": {
                                    "name": c.name,
                                    "arguments": json.dumps(c.arguments),
                                },
                            }
                            for c in response.tool_calls
                        ],
                    }
                )

                for call in response.tool_calls:
                    if verbose:
                        label = call.name
                        if call.name == "parse_lab_pdf":
                            label += " " + call.arguments.get("pdf_path", "")
                        elif call.name == "analyze_repo":
                            label += " " + call.arguments.get("repo_path", "")
                        self.console.print(
                            f"  [bold cyan]🔧 {label}[/bold cyan] ",
                            end="",
                        )
                    try:
                        result = self.registry.run(call.name, call.arguments)
                        tool_history.append(
                            ToolCallRecord(
                                tool_name=call.name,
                                arguments=call.arguments,
                                status="ok",
                                message="completed",
                            )
                        )
                        # 同工具多次调用时，只保留证据更多的结果
                        if call.name not in captured_outputs:
                            captured_outputs[call.name] = result
                        else:
                            prev = captured_outputs[call.name]
                            prev_ev = len(prev.get("evidence", []))
                            new_ev = len(result.get("evidence", []))
                            if call.name == "parse_lab_pdf":
                                prev_req = len(prev.get("requirements", []))
                                new_req = len(result.get("requirements", []))
                                if new_req > prev_req:
                                    captured_outputs[call.name] = result
                            elif new_ev > prev_ev:
                                captured_outputs[call.name] = result
                        tool_msg = json.dumps(result, ensure_ascii=False)
                        if verbose:
                            self.console.print("[bold green] ✓[/bold green]")
                    except Exception as exc:  # pragma: no cover
                        tool_history.append(
                            ToolCallRecord(
                                tool_name=call.name,
                                arguments=call.arguments,
                                status="error",
                                message=str(exc),
                            )
                        )
                        tool_msg = json.dumps({"error": str(exc)})
                        if verbose:
                            self.console.print(f"[bold red] ✗ {exc}[/bold red]")

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.id,
                            "name": call.name,
                            "content": tool_msg,
                        }
                    )
            else:
                messages.append({"role": "assistant", "content": response.content})
                break

        return messages, tool_history, captured_outputs

    # ── 批处理模式 ──────────────────────────────────────────────────────

    def run(self, request: AgentInput) -> AgentRunResult:
        """批处理模式：全自动运行并输出报告到文件。"""

        tool_history: list[ToolCallRecord] = []
        captured_outputs: dict[str, dict[str, Any]] = {}

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": (
                    "Analyze the lab inputs and produce evidence-driven output. "
                    "You must call tools before making conclusions. "
                    f"Lab title: {request.lab_title}. "
                    f"PDF path: {request.pdf_path}. "
                    f"Repo path: {request.repo_path}. "
                    f"Screenshots dir: {request.screenshots_dir}."
                ),
            },
        ]

        tools = self.registry.list_openai_tools()
        messages, tool_history, captured_outputs = self._execute_tool_loop(
            messages, tools, captured_outputs, tool_history,
        )

        self._ensure_fallback_tools(request, captured_outputs, tool_history)

        pdf_data = PDFExtractionResult.model_validate(captured_outputs["parse_lab_pdf"])
        repo_data = RepoAnalysisResult.model_validate(captured_outputs["analyze_repo"])
        shot_data = ScreenshotAnalysisResult.model_validate(captured_outputs["analyze_screenshots"])

        payload = build_report_payload(
            lab_title=request.lab_title,
            pdf_data=pdf_data,
            repo_data=repo_data,
            shot_data=shot_data,
            tool_history=tool_history,
        )

        json_path, md_path = write_outputs(
            payload, pdf_data, repo_data, shot_data, settings.output_dir,
        )

        return AgentRunResult(
            payload=payload,
            output_json_path=str(json_path),
            output_markdown_path=str(md_path),
        )

    def _ensure_fallback_tools(
        self,
        request: AgentInput,
        captured_outputs: dict[str, dict[str, Any]],
        tool_history: list[ToolCallRecord],
    ) -> None:
        """兜底：确保 PDF / Repo / Screenshots 三类工具至少执行一次。"""

        if "parse_lab_pdf" not in captured_outputs:
            captured_outputs["parse_lab_pdf"] = self.registry.run(
                "parse_lab_pdf", {"pdf_path": str(request.pdf_path)},
            )
            tool_history.append(
                ToolCallRecord(
                    tool_name="parse_lab_pdf",
                    arguments={"pdf_path": str(request.pdf_path)},
                    status="ok",
                    message="fallback invocation",
                )
            )

        hints: list[str] = []
        for r in captured_outputs["parse_lab_pdf"].get("requirements", [])[:25]:
            tokens = [w for w in r.get("text", "").split() if w.isascii() and len(w) > 2]
            hints.extend(tokens)
        if not hints:
            hints = ["function", "class", "test", "main", "impl", "open", "read", "write", "close"]

        if "analyze_repo" not in captured_outputs:
            captured_outputs["analyze_repo"] = self.registry.run(
                "analyze_repo",
                {
                    "repo_path": str(request.repo_path),
                    "requirement_hints": hints,
                    "max_files": settings.max_repo_files,
                },
            )
            tool_history.append(
                ToolCallRecord(
                    tool_name="analyze_repo",
                    arguments={"repo_path": str(request.repo_path)},
                    status="ok",
                    message="fallback invocation",
                )
            )

        if "analyze_screenshots" not in captured_outputs:
            captured_outputs["analyze_screenshots"] = self.registry.run(
                "analyze_screenshots",
                {
                    "screenshots_dir": str(request.screenshots_dir),
                    "max_files": settings.max_screenshot_files,
                    "enable_ocr": settings.enable_ocr,
                },
            )
            tool_history.append(
                ToolCallRecord(
                    tool_name="analyze_screenshots",
                    arguments={"screenshots_dir": str(request.screenshots_dir)},
                    status="ok",
                    message="fallback invocation",
                )
            )

    # ── 交互式对话模式 ──────────────────────────────────────────────────

    def chat(self) -> None:
        """交互式对话模式：用户通过自然语言逐步引导 Agent 分析实验。"""

        self.console.print()
        self.console.print(
            "[bold cyan]┌──────────────────────────────────────────────┐[/bold cyan]"
        )
        self.console.print(
            "[bold cyan]│[/bold cyan]  [bold]Lab Report Agent — Chat Mode[/bold]               [bold cyan]│[/bold cyan]"
        )
        self.console.print(
            "[bold cyan]│[/bold cyan]  Describe your lab, and I'll analyze it.     [bold cyan]│[/bold cyan]"
        )
        self.console.print(
            "[bold cyan]│[/bold cyan]  [bold yellow]/report[/bold yellow] — generate report   "
            "[bold yellow]/exit[/bold yellow] — quit          [bold cyan]│[/bold cyan]"
        )
        self.console.print(
            "[bold cyan]└──────────────────────────────────────────────┘[/bold cyan]"
        )
        self.console.print()

        chat_system = self.system_prompt + (
            "\n\nYou are in interactive chat mode. Respond concisely in Chinese. "
            "The user will describe their lab, and you should call appropriate tools "
            "to parse PDFs, analyze code repositories, and examine screenshots. "
            "Always call tools before making claims. "
            "When the user types /report, summarize your findings into a structured report."
        )

        tools = self.registry.list_openai_tools()
        messages: list[dict[str, Any]] = [{"role": "system", "content": chat_system}]
        tool_history: list[ToolCallRecord] = []
        captured_outputs: dict[str, dict[str, Any]] = {}

        while True:
            try:
                user_input = self.console.input("[bold blue]🧑[/bold blue] ").strip()
            except (EOFError, KeyboardInterrupt):
                self.console.print("\n[cyan]Goodbye![/cyan]")
                break

            if user_input in ("/exit", "/quit", "/q"):
                self.console.print("[cyan]Goodbye![/cyan]")
                break

            if user_input in ("/report", "/generate"):
                if not captured_outputs:
                    self.console.print(
                        "[yellow]No analysis data yet. Ask me to analyze something first.[/yellow]"
                    )
                    continue
                self._generate_chat_report(captured_outputs, tool_history)
                continue

            if not user_input:
                continue

            messages.append({"role": "user", "content": user_input})

            # 注入缓存状态：告知 LLM 哪些工具已有结果，避免重复调用
            if captured_outputs:
                cached_summary = "\n".join(
                    f"- {name}: "
                    + (
                        f"{len(out.get('evidence', []))} evidence items"
                        if "evidence" in out
                        else f"completed ({len(str(out))} chars)"
                    )
                    for name, out in captured_outputs.items()
                )
                messages.append(
                    {
                        "role": "system",
                        "content": (
                            "You already have the following cached tool results. "
                            "Do NOT re-call these tools unless you need different "
                            "parameters or more detail:\n" + cached_summary
                        ),
                    }
                )

            messages, tool_history, captured_outputs = self._execute_tool_loop(
                messages, tools, captured_outputs, tool_history, verbose=True,
            )

            last = messages[-1]
            if last["role"] == "assistant" and last.get("content"):
                content = last["content"].strip()
                if content:
                    self.console.print(f"[bold green]🤖[/bold green] {content}")
                    self.console.print()

    def _generate_chat_report(
        self,
        captured_outputs: dict[str, dict[str, Any]],
        tool_history: list[ToolCallRecord],
    ) -> None:
        """用 LLM 根据已收集的工具输出合成一份结构完整的实验报告。"""

        self.console.print()
        self.console.print("[cyan]🔨 Generating report...[/cyan]")

        pdf_data = captured_outputs.get("parse_lab_pdf", {})
        repo_data = captured_outputs.get("analyze_repo", {})
        shot_data = captured_outputs.get("analyze_screenshots", {})

        output_dir = settings.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        # 复制截图到 outputs/screenshots/
        shot_obj = ScreenshotAnalysisResult.model_validate(shot_data)
        copied_paths = _copy_screenshots(shot_obj, output_dir)

        lab_title = pdf_data.get("title") or "Lab Report"
        objectives = pdf_data.get("objectives", [])
        req_texts = [r.get("text", "") for r in pdf_data.get("requirements", [])[:20]]

        code_entries = [
            (
                e.get("file_path", ""),
                e.get("snippet", "")[:300],
                e.get("reason", ""),
            )
            for e in repo_data.get("evidence", [])[:10]
        ]
        repo_summary = repo_data.get("summary", "No repo analysis available.")
        shot_summary = shot_data.get("summary", "No screenshot analysis available.")

        embed_hint = ""
        if copied_paths:
            embed_hint = (
                "请在「六、截图分析」章节中用 Markdown 图片语法嵌入截图：\n"
                + "\n".join(f"![{p}]({p})" for p in copied_paths)
                + "\n\n"
            )

        prompt = f"""你是一位实验报告撰写助手。请根据以下实验证据，生成一份结构完整的实验报告（简体中文，Markdown 格式）。

## 实验标题
{lab_title}

## 实验目标
{chr(10).join(f'- {o}' for o in objectives[:8]) if objectives else '（请从代码和需求中推断实验目的）'}

## 实验指导书中的关键要求
{chr(10).join(f'- {t}' for t in req_texts) if req_texts else '（无）'}

## 代码仓库分析
{repo_summary}

## 代码证据
{chr(10).join(f'- `{path}` ({reason}): {snippet}' for path, snippet, reason in code_entries) if code_entries else '无'}

## 截图分析
{shot_summary}

{embed_hint}请严格按照以下章节生成实验报告草稿（禁止用 ## / ### / ** / - 等 Markdown 标记，用中文序号和缩进即可）：

一、实验目的
  简述本实验的学习目标，结合 PDF 提取的内容或从代码推断的目的。

二、实验内容
  列出本实验涉及的主要任务和知识点。

三、实验步骤
  基于实际代码行为，描述学生完成本实验的关键操作步骤。每步包含操作描述和相关代码文件/函数。

四、实验结果
  根据代码证据和截图证据，总结实验取得了哪些成果。不捏造实验数据，只写证据支持的内容。

五、关键代码说明
  列出 2-5 段核心代码。每段说明功能、技术关键点、在实验中的作用。

六、截图分析
  截图已嵌入，用 ![实验截图](screenshots/xxx.png) 展示。每张截图只附一行说明。禁止评价截图清晰度/可读性。

七、总结与收获
  总结学到什么、哪些已完成、有风险的地方、对后续实验的建议。

格式要求：用中文序号 "一、" 而非 "##"，用两个空格缩进而非 "-"，不用 **加粗**。纯文本风格，像学生手写的实验报告。"""

        try:
            response = self.llm.client.chat.completions.create(
                model=self.llm.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=4096,
            )
            md_content = response.choices[0].message.content or ""
        except Exception as exc:
            self.console.print(f"[red]LLM report generation failed: {exc}[/red]")
            md_content = f"# {lab_title}\n\n报告生成失败：{exc}"

        output_dir = settings.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        md_path = output_dir / "report_draft.md"
        md_path.write_text(md_content, encoding="utf-8")

        # 同时保存结构化 JSON payload
        try:
            pdf_obj = PDFExtractionResult.model_validate(
                captured_outputs["parse_lab_pdf"]
            )
            repo_obj = RepoAnalysisResult.model_validate(
                captured_outputs["analyze_repo"]
            )
            shot_obj = ScreenshotAnalysisResult.model_validate(
                captured_outputs["analyze_screenshots"]
            )
            payload = build_report_payload(
                lab_title=str(lab_title),
                pdf_data=pdf_obj,
                repo_data=repo_obj,
                shot_data=shot_obj,
                tool_history=tool_history,
            )
            json_path = output_dir / "report_payload.json"
            json_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
            status = payload.completion_status
            self.console.print(f"[green]JSON:[/green] {json_path}")
        except Exception as exc:
            status = "partial"
            self.console.print(f"[yellow]JSON skipped: {exc}[/yellow]")

        self.console.print(f"[green]Markdown:[/green] {md_path}")
        self.console.print(f"[cyan]Status:[/cyan] {status}")
        self.console.print()
