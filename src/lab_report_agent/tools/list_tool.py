"""目录列表工具
列出指定路径下的文件和子目录，供 LLM 发现输入文件结构。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def list_files(root_path: str) -> dict[str, Any]:
    """列出目录下的文件和子目录名。不递归，不读取文件内容。"""

    root = Path(root_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Invalid directory: {root_path}")

    files: list[str] = []
    dirs: list[str] = []
    for entry in sorted(root.iterdir()):
        if entry.is_file():
            files.append(entry.name)
        elif entry.is_dir():
            dirs.append(entry.name)

    return {
        "path": str(root.resolve()),
        "directories": dirs,
        "files": files,
        "total_files": len(files),
        "total_dirs": len(dirs),
    }
