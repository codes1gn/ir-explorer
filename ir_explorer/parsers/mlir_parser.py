"""
Lightweight MLIR text format parser for visualization.

Extracts:
- IR tree: hierarchical module → func → region → block → op structure
- CFGs: per-function control flow graphs (basic blocks + edges)
- Stats: operation count by dialect namespace

This is a structural parser, not a full MLIR grammar parser.
It uses indentation depth and regex patterns for speed and reliability.
"""

import re
import json
from typing import Dict, List, Optional, Any


def parse_mlir(text: str) -> Dict[str, Any]:
    """
    Parse MLIR text format into visualization-friendly data.

    Args:
        text: MLIR text content (from .mlir file or mlir-opt output)

    Returns:
        dict with keys:
            type: "mlir"
            tree: IR node tree (hierarchical)
            cfgs: dict of func_name -> {blocks, edges}
            stats: dict of dialect -> op_count
    """
    lines = text.split("\n")
    counter = [0]

    def new_id(prefix="n"):
        counter[0] += 1
        return "{}_{}".format(prefix, counter[0])

    root = _make_node(new_id("root"), "module", "module", dialect="builtin", line=0)

    # Stack: list of (indent_level, node)
    indent_stack = [(0, root)]

    current_func = None
    current_block = "entry"
    cfgs: Dict[str, Any] = {}
    stats: Dict[str, int] = {}

    for lineno, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        line = raw.strip()

        # Skip full-line comments
        if line.startswith("//") or line.startswith("#"):
            continue

        # Compute indentation of this line
        indent = len(raw) - len(raw.lstrip())

        # Find parent by popping indent stack
        while len(indent_stack) > 1 and indent_stack[-1][0] >= indent:
            popped_indent, popped_node = indent_stack.pop()
            # If we're leaving a function scope
            if popped_node.get("kind") == "func" and current_func == popped_node.get("label"):
                current_func = None
                current_block = "entry"

        parent = indent_stack[-1][1]

        # --- Block label: ^bb0: or ^bb0(%arg0: i32): ---
        bm = re.match(r"^\^([\w\$]+)\s*(?:\([^)]*\))?\s*:", line)
        if bm:
            block_id = bm.group(1)
            current_block = block_id
            if current_func and current_func in cfgs:
                existing_ids = {b["id"] for b in cfgs[current_func]["blocks"]}
                if block_id not in existing_ids:
                    cfgs[current_func]["blocks"].append(
                        {"id": block_id, "label": "^{}".format(block_id), "ops": []}
                    )
            continue

        # --- Function definition: func.func @name(...) ---
        fm = re.match(r"func\.func\s+([@\$][\w\.\$]+)\s*\(", line)
        if fm:
            fname = fm.group(1)
            current_func = fname
            current_block = "entry"
            cfgs[fname] = {
                "blocks": [{"id": "entry", "label": "^entry", "ops": []}],
                "edges": [],
            }
            node = _make_node(
                new_id("func"), "func", fname,
                dialect="func", op_name="func.func", line=lineno
            )
            parent["children"].append(node)
            indent_stack.append((indent, node))
            continue

        # --- Module declaration ---
        if re.match(r"^(module|builtin\.module)\s*(?:attributes\s*\{[^}]*\})?\s*\{?\s*$", line):
            indent_stack.append((indent, root))
            continue

        # --- General operation line ---
        # Matches: [%results = ] dialect.opname ...
        om = re.match(r"^((?:%[\w#\$.:]+(?:\s*,\s*%[\w#\$.:]+)*\s*=\s*)?)(\w[\w\.]*)", line)
        if om:
            results_str = om.group(1)
            op_name = om.group(2)

            # Skip non-op keywords
            SKIP_KEYWORDS = {
                "return", "yield", "else", "in", "to", "with", "by", "step",
                "of", "from", "as", "not", "true", "false", "inf", "nan",
                "loc", "type", "value", "size", "attr", "region",
            }
            if op_name in SKIP_KEYWORDS:
                continue

            # Must look like an op: contains dot, or has results
            is_op = "." in op_name or (results_str and "%" in results_str)
            if not is_op:
                continue

            dialect = op_name.split(".")[0] if "." in op_name else "builtin"
            results = re.findall(r"%[\w#\$.:]+", results_str) if results_str else []

            # Update dialect statistics
            stats[dialect] = stats.get(dialect, 0) + 1

            # Extract CFG branch targets
            if current_func and current_func in cfgs:
                br_targets = re.findall(r"\^([\w\$]+)", line)
                if br_targets:
                    for tgt in br_targets:
                        src = current_block or "entry"
                        edge = {"source": src, "target": tgt}
                        if edge not in cfgs[current_func]["edges"]:
                            cfgs[current_func]["edges"].append(edge)
                        # Ensure target block exists
                        existing_ids = {b["id"] for b in cfgs[current_func]["blocks"]}
                        if tgt not in existing_ids:
                            cfgs[current_func]["blocks"].append(
                                {"id": tgt, "label": "^{}".format(tgt), "ops": []}
                            )

            node = _make_node(
                new_id("op"), "op", op_name,
                dialect=dialect, op_name=op_name, results=results, line=lineno
            )
            parent["children"].append(node)

            # If this line opens a region, push node as new parent
            opens = line.count("{")
            closes = line.count("}")
            if opens > closes:
                indent_stack.append((indent + 2, node))

    return {
        "type": "mlir",
        "tree": root,
        "cfgs": cfgs,
        "stats": stats,
    }


def _make_node(
    node_id: str,
    kind: str,
    label: str,
    dialect: Optional[str] = None,
    op_name: Optional[str] = None,
    results: Optional[List[str]] = None,
    line: int = 0,
) -> Dict[str, Any]:
    """Create an IR tree node."""
    return {
        "id": node_id,
        "kind": kind,
        "label": label,
        "dialect": dialect,
        "op_name": op_name,
        "results": results or [],
        "line": line,
        "children": [],
    }


def parse_mlir_file(path: str) -> Dict[str, Any]:
    """Parse an MLIR file from disk."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    return parse_mlir(text)
