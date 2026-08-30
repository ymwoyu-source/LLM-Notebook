"""Notebook（nbformat 4.x 文档）的纯逻辑操作。"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional

DEFAULT_METADATA: Dict[str, Any] = {
    "kernelspec": {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    },
    "language_info": {
        "name": "python",
        "version": "3",
        "mimetype": "text/x-python",
        "file_extension": ".py",
    },
}


def new_notebook_content() -> Dict[str, Any]:
    return {
        "cells": [],
        "metadata": copy.deepcopy(DEFAULT_METADATA),
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def normalize_content(content: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """补齐缺失字段，保证结构始终合法。"""
    if not isinstance(content, dict):
        return new_notebook_content()
    data = copy.deepcopy(content)
    cells = data.get("cells")
    if not isinstance(cells, list):
        cells = []
    normalized_cells: List[Dict[str, Any]] = []
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        cell_type = cell.get("cell_type", "code")
        if cell_type not in ("code", "markdown"):
            cell_type = "code"
        item: Dict[str, Any] = {
            "cell_type": cell_type,
            "metadata": cell.get("metadata") or {},
            "source": cell.get("source", ""),
        }
        if cell_type == "code":
            item["execution_count"] = cell.get("execution_count")
            item["outputs"] = cell.get("outputs") or []
        normalized_cells.append(item)

    data["cells"] = normalized_cells
    data["metadata"] = data.get("metadata") or copy.deepcopy(DEFAULT_METADATA)
    data["nbformat"] = 4
    data["nbformat_minor"] = data.get("nbformat_minor", 5)
    return data


def get_cells(content: Dict[str, Any]) -> List[Dict[str, Any]]:
    return normalize_content(content)["cells"]


def cell_count(content: Dict[str, Any]) -> int:
    return len(get_cells(content))


def add_cell(
    content: Dict[str, Any],
    source: str = "",
    cell_type: str = "code",
    index: Optional[int] = None,
) -> Dict[str, Any]:
    data = normalize_content(content)
    cell: Dict[str, Any] = {
        "cell_type": cell_type,
        "metadata": {},
        "source": source,
    }
    if cell_type == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    if index is None or index >= len(data["cells"]):
        data["cells"].append(cell)
    else:
        data["cells"].insert(max(0, index), cell)
    return data


def update_cell(
    content: Dict[str, Any],
    index: int,
    source: Optional[str] = None,
    cell_type: Optional[str] = None,
) -> Dict[str, Any]:
    data = normalize_content(content)
    if index < 0 or index >= len(data["cells"]):
        raise IndexError("cell 下标越界")
    cell = data["cells"][index]
    if source is not None:
        cell["source"] = source
    if cell_type is not None and cell_type in ("code", "markdown"):
        cell["cell_type"] = cell_type
        if cell_type == "code":
            cell.setdefault("execution_count", None)
            cell.setdefault("outputs", [])
        else:
            cell.pop("execution_count", None)
            cell.pop("outputs", None)
    return data


def delete_cell(content: Dict[str, Any], index: int) -> Dict[str, Any]:
    data = normalize_content(content)
    if index < 0 or index >= len(data["cells"]):
        raise IndexError("cell 下标越界")
    data["cells"].pop(index)
    return data


def move_cell(content: Dict[str, Any], index: int, direction: str) -> Dict[str, Any]:
    data = normalize_content(content)
    target = index - 1 if direction == "up" else index + 1
    if index < 0 or index >= len(data["cells"]) or target < 0 or target >= len(data["cells"]):
        raise IndexError("无法移动该 cell")
    data["cells"][index], data["cells"][target] = data["cells"][target], data["cells"][index]
    return data


def set_cell_result(
    content: Dict[str, Any],
    index: int,
    outputs: List[Dict[str, Any]],
    execution_count: Optional[int] = None,
) -> Dict[str, Any]:
    """把执行结果写回 cell。"""
    data = normalize_content(content)
    if index < 0 or index >= len(data["cells"]):
        raise IndexError("cell 下标越界")
    cell = data["cells"][index]
    if cell["cell_type"] != "code":
        raise ValueError("只有代码单元格可以保存执行结果")
    cell["outputs"] = outputs
    if execution_count is not None:
        cell["execution_count"] = execution_count
    return data


def notebook_to_markdown(content: Dict[str, Any], title: str = "") -> str:
    """把 Notebook 转成 Markdown 文本（用于导出为文章）。"""
    data = normalize_content(content)
    parts: List[str] = []
    if title:
        parts.append(f"# {title}\n")
    for cell in data["cells"]:
        source = cell.get("source", "")
        if cell["cell_type"] == "markdown":
            parts.append(source)
        else:
            outputs_text = ""
            for output in cell.get("outputs") or []:
                if output.get("output_type") == "stream":
                    outputs_text += output.get("text", "")
                elif output.get("output_type") in ("execute_result", "display_data"):
                    outputs_text += output.get("text", "")
                elif output.get("output_type") == "error":
                    outputs_text += output.get("text", "")
            block = f"```python\n{source}\n```\n"
            if outputs_text.strip():
                block += "\n输出：\n\n```text\n" + outputs_text.rstrip() + "\n```\n"
            parts.append(block)
    return "\n\n".join(parts)


def markdown_to_notebook(markdown: str) -> Dict[str, Any]:
    """把 Markdown 转成 Notebook：文本段落 -> markdown cell，代码块 -> code cell。"""
    import re

    data = new_notebook_content()
    pattern = re.compile(r"```(\w+)?\n(.*?)```", re.DOTALL)
    pos = 0
    for match in pattern.finditer(markdown or ""):
        before = markdown[pos : match.start()].strip()
        if before:
            data["cells"].append({"cell_type": "markdown", "metadata": {}, "source": before})
        lang = (match.group(1) or "").lower()
        code = match.group(2)
        if lang in ("python", "py", ""):
            data["cells"].append(
                {
                    "cell_type": "code",
                    "metadata": {},
                    "source": code,
                    "execution_count": None,
                    "outputs": [],
                }
            )
        else:
            data["cells"].append({"cell_type": "markdown", "metadata": {}, "source": match.group(0)})
        pos = match.end()
    tail = markdown[pos:].strip()
    if tail:
        data["cells"].append({"cell_type": "markdown", "metadata": {}, "source": tail})
    if not data["cells"]:
        data["cells"].append(
            {"cell_type": "code", "metadata": {}, "source": "", "execution_count": None, "outputs": []}
        )
    return data


def extract_code_cells(content: Dict[str, Any]) -> List[str]:
    return [c.get("source", "") for c in get_cells(content) if c["cell_type"] == "code"]
