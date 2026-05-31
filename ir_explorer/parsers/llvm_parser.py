"""
LLVM IR text format (.ll) parser for visualization.

Extracts:
- IR tree: module → functions → basic blocks → instructions
- CFGs: per-function control flow graphs
- Stats: instruction count by opcode family

Uses regex-based line scanning (not a full LLVM grammar parser).
"""

import re
from typing import Dict, List, Optional, Any


def parse_llvm(text: str) -> Dict[str, Any]:
    """
    Parse LLVM IR text format (.ll) into visualization data.

    Args:
        text: LLVM IR text content

    Returns:
        dict with type="llvm", tree, cfgs, stats
    """
    lines = text.split("\n")
    counter = [0]

    def new_id(prefix="n"):
        counter[0] += 1
        return "{}_{}".format(prefix, counter[0])

    root = {
        "id": new_id("root"),
        "kind": "module",
        "label": "module",
        "dialect": "llvm",
        "op_name": "module",
        "results": [],
        "line": 0,
        "children": [],
    }

    current_func = None
    current_block = None
    cfgs: Dict[str, Any] = {}
    stats: Dict[str, int] = {}
    func_node = None

    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith(";"):
            continue

        # --- Function definition: define rettype @name(...) { ---
        fm = re.match(r"define\s+\S+\s+([@%][\w\.\$]+)\s*\(", line)
        if fm:
            fname = fm.group(1)
            current_func = fname
            current_block = "entry"
            cfgs[fname] = {
                "blocks": [{"id": "entry", "label": "entry:", "ops": []}],
                "edges": [],
            }
            func_node = {
                "id": new_id("func"),
                "kind": "func",
                "label": fname,
                "dialect": "llvm",
                "op_name": "define",
                "results": [],
                "line": lineno,
                "children": [],
            }
            root["children"].append(func_node)
            continue

        # --- Function declaration: declare rettype @name(...) ---
        dm = re.match(r"declare\s+\S+\s+([@%][\w\.\$]+)\s*\(", line)
        if dm:
            fname = dm.group(1)
            node = {
                "id": new_id("decl"),
                "kind": "op",
                "label": "declare {}".format(fname),
                "dialect": "llvm",
                "op_name": "declare",
                "results": [],
                "line": lineno,
                "children": [],
            }
            root["children"].append(node)
            stats["declare"] = stats.get("declare", 0) + 1
            continue

        # --- Function end: standalone } ---
        if line == "}":
            if current_func:
                current_func = None
                current_block = None
                func_node = None
            continue

        if not current_func:
            continue

        # --- Basic block label: name: ---
        # Either a bare label (entry:, loop:) or a number (%5:)
        bm = re.match(r"^([\w\$\d]+)\s*:", line)
        if bm:
            block_id = bm.group(1)
            current_block = block_id
            existing_ids = {b["id"] for b in cfgs[current_func]["blocks"]}
            if block_id not in existing_ids:
                cfgs[current_func]["blocks"].append(
                    {"id": block_id, "label": "{}:".format(block_id), "ops": []}
                )
            if func_node:
                block_node = {
                    "id": new_id("blk"),
                    "kind": "block",
                    "label": "{}:".format(block_id),
                    "dialect": None,
                    "op_name": None,
                    "results": [],
                    "line": lineno,
                    "children": [],
                }
                func_node["children"].append(block_node)
            continue

        # --- Instructions ---
        # Extract opcode
        # Pattern: [%result = ] opcode operands
        im = re.match(r"^(?:%[\w\$\d\.]+\s*=\s*)?(\w+)\s", line)
        if not im:
            # No-assignment instructions like: ret void, unreachable, store ...
            im = re.match(r"^(\w+)(?:\s|$)", line)

        if im:
            opcode = im.group(1)
            # Skip attribute-like keywords
            if opcode in {"attributes", "source_filename", "target", "type", "declare"}:
                continue

            # Track stats
            family = _opcode_family(opcode)
            stats[family] = stats.get(family, 0) + 1

            # CFG edge detection for terminators
            if current_func and current_block:
                # br i1 %c, label %bb1, label %bb2
                br_m = re.match(
                    r"br\s+i1\s+\S+\s*,\s*label\s+%([\w\$\d]+)\s*,\s*label\s+%([\w\$\d]+)", line
                )
                if br_m:
                    for tgt in [br_m.group(1), br_m.group(2)]:
                        _add_edge(cfgs[current_func], current_block, tgt)

                # br label %bb
                br_unc = re.match(r"br\s+label\s+%([\w\$\d]+)", line)
                if br_unc:
                    _add_edge(cfgs[current_func], current_block, br_unc.group(1))

                # switch i32 %val, label %default [ ... ]
                # Note: only handles single-line switch syntax; multi-line switch bodies
                # (where case targets span additional lines) are not captured by this
                # line-by-line parser and would require block-level parsing.
                sw_m = re.match(r"switch\s+\S+\s+\S+\s*,\s*label\s+%([\w\$\d]+)", line)
                if sw_m:
                    _add_edge(cfgs[current_func], current_block, sw_m.group(1))
                # Additional switch targets on the same line
                for tgt in re.findall(r"label\s+%([\w\$\d]+)", line[sw_m.end():]) if sw_m else []:
                    _add_edge(cfgs[current_func], current_block, tgt)

    return {
        "type": "llvm",
        "tree": root,
        "cfgs": cfgs,
        "stats": stats,
    }


def _add_edge(cfg: Dict, src: str, tgt: str) -> None:
    """Add a CFG edge, creating target block if needed."""
    edge = {"source": src, "target": tgt}
    if edge not in cfg["edges"]:
        cfg["edges"].append(edge)
    existing_ids = {b["id"] for b in cfg["blocks"]}
    if tgt not in existing_ids:
        cfg["blocks"].append({"id": tgt, "label": "{}:".format(tgt), "ops": []})


def _opcode_family(opcode: str) -> str:
    """Group LLVM opcodes into families for statistics."""
    arith = {"add", "sub", "mul", "udiv", "sdiv", "urem", "srem",
             "fadd", "fsub", "fmul", "fdiv", "frem"}
    bitwise = {"and", "or", "xor", "shl", "lshr", "ashr"}
    compare = {"icmp", "fcmp", "select"}
    memory = {"load", "store", "alloca", "getelementptr", "atomicrmw", "fence", "cmpxchg"}
    convert = {"trunc", "zext", "sext", "fptrunc", "fpext", "fptoui", "fptosi",
               "uitofp", "sitofp", "ptrtoint", "inttoptr", "bitcast", "addrspacecast"}
    control = {"br", "ret", "call", "invoke", "unreachable", "switch", "indirectbr",
               "resume", "landingpad", "phi", "callbr"}

    if opcode in arith:
        return "arith"
    if opcode in bitwise:
        return "bitwise"
    if opcode in compare:
        return "compare"
    if opcode in memory:
        return "memory"
    if opcode in convert:
        return "convert"
    if opcode in control:
        return "control"
    return "other"


def parse_llvm_file(path: str) -> Dict[str, Any]:
    """Parse an LLVM IR file from disk."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    return parse_llvm(text)
