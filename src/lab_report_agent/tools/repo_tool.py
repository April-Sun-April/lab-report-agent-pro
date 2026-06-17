"""代码仓库分析工具
职责：遍历仓库源码文件，根据给定的 requirement hint（提示词）匹配实现片段，
并生成 CodeEvidence 列表供证据聚合使用。
实现策略：
遍历常见源码扩展名的文件，忽略常见构建目录与依赖目录（如 node_modules/.git 等）。
对于每个 hint，若在文件中出现则截取上下文片段作为证据。
同时尝试按通用模式（function/class/impl/test/main）收集一些泛化证据。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from lab_report_agent.models import CodeEvidence, RepoAnalysisResult

CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".rs",
    ".java",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".sol",
    ".go",
}


def analyze_repo(repo_path: str, requirement_hints: list[str] | None = None, max_files: int = 150) -> dict[str, Any]:
    """扫描仓库并返回 `RepoAnalysisResult` 的序列化字典。
    参数：
    requirement_hints：来自 PDF 的关键词列表，用于精确匹配。
    max_files：扫描上限，防止大仓库耗时过长。
    """

    root = Path(repo_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Invalid repo path: {repo_path}")

    hints = [h.lower() for h in (requirement_hints or []) if h.strip()]
    evidence: list[CodeEvidence] = []
    implemented: set[str] = set()
    missing: set[str] = set(hints)

    scanned = 0
    for path in root.rglob("*"):
        if scanned >= max_files:
            break
        if not path.is_file() or path.suffix.lower() not in CODE_EXTENSIONS:
            continue
        if any(p in path.parts for p in ["node_modules", "target", ".git", ".next", "dist", "build"]):
            continue

        scanned += 1
        content = path.read_text(encoding="utf-8", errors="ignore")

        for hint in hints:
            if not hint:
                continue
            match = re.search(re.escape(hint), content, re.IGNORECASE)
            if match:
                implemented.add(hint)
                missing.discard(hint)
                start = max(0, match.start() - 120)
                end = min(len(content), match.end() + 220)
                snippet = content[start:end].replace("\n", " ")
                evidence.append(
                    CodeEvidence(
                        id=f"CODE-{len(evidence)+1}",
                        file_path=str(path),
                        snippet=snippet,
                        reason=f"Matched requirement hint: {hint}",
                    )
                )

        generic_patterns = ["function", "class", "impl", "contract", "test", "main("]
        for token in generic_patterns:
            match = re.search(re.escape(token), content, re.IGNORECASE)
            if match and len(evidence) < 120:
                start = max(0, match.start() - 80)
                end = min(len(content), match.end() + 180)
                snippet = content[start:end].replace("\n", " ")
                evidence.append(
                    CodeEvidence(
                        id=f"CODE-{len(evidence)+1}",
                        file_path=str(path),
                        snippet=snippet,
                        reason=f"Generic pattern match: {token}",
                    )
                )
                break

    summary = (
        f"Scanned {scanned} code files. "
        f"Collected {len(evidence)} evidence snippets. "
        f"Matched {len(implemented)} hinted requirements."
    )

    result = RepoAnalysisResult(
        summary=summary,
        implemented_features=sorted(implemented),
        missing_features=sorted(missing),
        evidence=evidence[:150],
    )
    return result.model_dump()
