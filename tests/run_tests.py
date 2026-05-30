"""
ir-explorer test harness
15 scenarios × 7 checks × 8 workers × 10 runs = 8,400 checks

All checks are pattern-based (grep source files).
No MLIR/LLVM binaries required — runs in CI without LLVM installed.
"""

import os
import sys
import re
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Tuple, Callable, Dict, Any

# Add project root to path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# ============================================================
# Scenario definitions
# Each scenario: (id, description, list of 7 check functions)
# Each check: (name, fn) where fn() -> (bool, str)
# ============================================================

def read_file(path: str) -> str:
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return ""
    with open(full, "r", encoding="utf-8") as f:
        return f.read()

def file_exists(path: str) -> bool:
    return os.path.exists(os.path.join(ROOT, path))

def contains(path: str, pattern: str, flags: int = 0) -> bool:
    text = read_file(path)
    return bool(re.search(pattern, text, flags))


# ---- Import helpers ----
def import_ok(module: str) -> Tuple[bool, str]:
    try:
        exec("import sys; sys.path.insert(0, '{}'); import {}".format(ROOT, module))
        return True, "ok"
    except Exception as e:
        return False, str(e)


def run_import(module_path: str, check_fn: Callable):
    """Run a check that requires importing the module."""
    try:
        parts = module_path.split(".")
        mod = __import__(module_path)
        for p in parts[1:]:
            mod = getattr(mod, p)
        return check_fn(mod)
    except Exception as e:
        return False, str(e)


# ============================================================
# SCENARIO 1: mlir-parser-basic
# ============================================================
def s01_mlir_parser_basic() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("ir_explorer/parsers/mlir_parser.py")
        return ok, "mlir_parser.py exists"
    def c2():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"def parse_mlir\b")
        return ok, "parse_mlir function defined"
    def c3():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"def parse_mlir_file\b")
        return ok, "parse_mlir_file function defined"
    def c4():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir('module {\n  func.func @add(%a: i32) -> i32 {\n    %0 = arith.addi %a, %a : i32\n    return %0 : i32\n  }\n}')
        ok = data.get("type") == "mlir"
        return ok, "parse_mlir returns type=mlir"
    def c5():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir('module {\n  func.func @add(%a: i32) -> i32 {\n    %0 = arith.addi %a, %a : i32\n    return %0 : i32\n  }\n}')
        tree = data.get("tree", {})
        ok = tree.get("kind") == "module"
        return ok, "tree root is module"
    def c6():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir('module {\n  func.func @add(%a: i32) -> i32 {\n    %0 = arith.addi %a, %a : i32\n    return %0 : i32\n  }\n}')
        stats = data.get("stats", {})
        ok = "arith" in stats and stats["arith"] >= 1
        return ok, "arith dialect counted in stats"
    def c7():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir('module {\n  func.func @myfunc(%a: i32) -> i32 {\n    %0 = arith.addi %a, %a : i32\n    return %0 : i32\n  }\n}')
        cfgs = data.get("cfgs", {})
        ok = "@myfunc" in cfgs
        return ok, "@myfunc found in cfgs"
    return [("file_exists", c1), ("parse_mlir_def", c2), ("parse_mlir_file_def", c3),
            ("type_mlir", c4), ("tree_module", c5), ("arith_stats", c6), ("cfg_extracted", c7)]


# ============================================================
# SCENARIO 2: mlir-parser-regions
# ============================================================
def s02_mlir_parser_regions() -> List[Tuple[str, Callable]]:
    mlir = """module {
  func.func @loop() {
    affine.for %i = 0 to 4 {
      affine.for %j = 0 to 4 {
        %a = arith.constant 1 : i32
      }
    }
    return
  }
}"""
    def c1():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"indent_stack")
        return ok, "indent_stack tracking present"
    def c2():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"children.*\[\]")
        return ok, "children list initialized"
    def c3():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        ok = len(data["tree"]["children"]) >= 1
        return ok, "tree has children"
    def c4():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        funcs = [c for c in data["tree"]["children"] if c.get("kind") == "func"]
        ok = len(funcs) >= 1
        return ok, "function node found in tree"
    def c5():
        # Parser handles all dialects generically — verify affine ops are counted
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        stats = data.get("stats", {})
        ok = "affine" in stats and stats["affine"] >= 2
        return ok, "affine dialect ops counted in stats"
    def c6():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        stats = data.get("stats", {})
        ok = "affine" in stats or "arith" in stats
        return ok, "dialect stats populated"
    def c7():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        ok = data.get("type") == "mlir"
        return ok, "type is mlir for nested regions"
    return [("indent_stack", c1), ("children_list", c2), ("tree_children", c3),
            ("func_node", c4), ("affine_recognized", c5), ("stats_populated", c6), ("type_correct", c7)]


# ============================================================
# SCENARIO 3: mlir-parser-blocks
# ============================================================
def s03_mlir_parser_blocks() -> List[Tuple[str, Callable]]:
    mlir = """module {
  func.func @cond(%c: i1) -> i32 {
    %one = arith.constant 1 : i32
    cf.cond_br %c, ^bb1, ^bb2
  ^bb1:
    return %one : i32
  ^bb2:
    %zero = arith.constant 0 : i32
    return %zero : i32
  }
}"""
    def c1():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"current_block")
        return ok, "current_block tracking present"
    def c2():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"block_id")
        return ok, "block_id extraction present"
    def c3():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        cfg = data["cfgs"].get("@cond", {})
        block_ids = [b["id"] for b in cfg.get("blocks", [])]
        ok = "bb1" in block_ids
        return ok, "bb1 block found in CFG"
    def c4():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        cfg = data["cfgs"].get("@cond", {})
        block_ids = [b["id"] for b in cfg.get("blocks", [])]
        ok = "bb2" in block_ids
        return ok, "bb2 block found in CFG"
    def c5():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        cfg = data["cfgs"].get("@cond", {})
        ok = len(cfg.get("edges", [])) >= 1
        return ok, "CFG edges extracted"
    def c6():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r'r"\^')
        return ok, "block label regex present"
    def c7():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        data = parse_mlir(mlir)
        ok = isinstance(data["cfgs"], dict)
        return ok, "cfgs is a dict"
    return [("current_block", c1), ("block_id", c2), ("bb1_found", c3),
            ("bb2_found", c4), ("edges_extracted", c5), ("regex_present", c6), ("cfgs_dict", c7)]


# ============================================================
# SCENARIO 4: mlir-cfg-extraction
# ============================================================
def s04_mlir_cfg() -> List[Tuple[str, Callable]]:
    def c1():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        cfg = data["cfgs"].get("@factorial", {})
        block_ids = [b["id"] for b in cfg.get("blocks", [])]
        ok = "base" in block_ids and "recurse" in block_ids
        return ok, "base and recurse blocks found"
    def c2():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        cfg = data["cfgs"].get("@factorial", {})
        ok = any(e["source"] == "entry" for e in cfg.get("edges", []))
        return ok, "edges from entry block"
    def c3():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        ok = "@factorial" in data["cfgs"]
        return ok, "@factorial in cfgs"
    def c4():
        ok = contains("ir_explorer/parsers/mlir_parser.py", r"cf\.cond_br|br_targets")
        return ok, "branch target extraction present"
    def c5():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        cfg = data["cfgs"].get("@factorial", {})
        ok = len(cfg.get("edges", [])) >= 2
        return ok, "at least 2 edges in factorial CFG"
    def c6():
        ok = file_exists("tests/fixtures/branching.mlir")
        return ok, "branching.mlir fixture exists"
    def c7():
        from ir_explorer.generators.json_gen import to_dot
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        dot = to_dot(data)
        ok = "digraph" in dot and "->" in dot
        return ok, "DOT output has edges"
    return [("base_recurse_blocks", c1), ("edges_from_entry", c2), ("factorial_in_cfgs", c3),
            ("branch_extraction", c4), ("two_edges", c5), ("fixture_exists", c6), ("dot_has_edges", c7)]


# ============================================================
# SCENARIO 5: llvm-parser-basic
# ============================================================
def s05_llvm_parser_basic() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("ir_explorer/parsers/llvm_parser.py")
        return ok, "llvm_parser.py exists"
    def c2():
        ok = contains("ir_explorer/parsers/llvm_parser.py", r"def parse_llvm\b")
        return ok, "parse_llvm function defined"
    def c3():
        ok = contains("ir_explorer/parsers/llvm_parser.py", r"def parse_llvm_file\b")
        return ok, "parse_llvm_file function defined"
    def c4():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/simple.ll"))
        ok = data.get("type") == "llvm"
        return ok, "parse_llvm returns type=llvm"
    def c5():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/simple.ll"))
        ok = "@add" in data.get("cfgs", {})
        return ok, "@add function found"
    def c6():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/simple.ll"))
        ok = "@mul" in data.get("cfgs", {})
        return ok, "@mul function found"
    def c7():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/simple.ll"))
        ok = len(data.get("stats", {})) >= 1
        return ok, "stats populated"
    return [("file_exists", c1), ("parse_llvm_def", c2), ("parse_llvm_file_def", c3),
            ("type_llvm", c4), ("add_found", c5), ("mul_found", c6), ("stats_ok", c7)]


# ============================================================
# SCENARIO 6: llvm-cfg-extraction
# ============================================================
def s06_llvm_cfg() -> List[Tuple[str, Callable]]:
    def c1():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/branching.ll"))
        cfg = data["cfgs"].get("@factorial", {})
        block_ids = [b["id"] for b in cfg.get("blocks", [])]
        ok = "base" in block_ids
        return ok, "base block found in LLVM factorial"
    def c2():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/branching.ll"))
        cfg = data["cfgs"].get("@factorial", {})
        ok = len(cfg.get("edges", [])) >= 2
        return ok, "at least 2 edges in LLVM factorial"
    def c3():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/branching.ll"))
        ok = "@loop_sum" in data.get("cfgs", {})
        return ok, "@loop_sum found"
    def c4():
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        data = parse_llvm_file(os.path.join(ROOT, "tests/fixtures/branching.ll"))
        cfg = data["cfgs"].get("@loop_sum", {})
        block_ids = [b["id"] for b in cfg.get("blocks", [])]
        ok = "loop" in block_ids
        return ok, "loop block found in loop_sum"
    def c5():
        ok = contains("ir_explorer/parsers/llvm_parser.py", r"br i1|br_m")
        return ok, "conditional branch handling present"
    def c6():
        ok = contains("ir_explorer/parsers/llvm_parser.py", r"def _add_edge")
        return ok, "_add_edge helper function present"
    def c7():
        ok = file_exists("tests/fixtures/branching.ll")
        return ok, "branching.ll fixture exists"
    return [("base_block", c1), ("two_edges", c2), ("loop_sum_found", c3),
            ("loop_block", c4), ("cond_br_handling", c5), ("add_edge_fn", c6), ("fixture_exists", c7)]


# ============================================================
# SCENARIO 7: pipeline-parser-flat
# ============================================================
def s07_pipeline_flat() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("ir_explorer/parsers/pipeline_parser.py")
        return ok, "pipeline_parser.py exists"
    def c2():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"def parse_pipeline\b")
        return ok, "parse_pipeline function defined"
    def c3():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("cse")
        ok = p["tree"]["label"] == "cse"
        return ok, "flat single pass parsed"
    def c4():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("cse,canonicalize")
        ok = len(p["tree"]["children"]) == 2
        return ok, "flat two passes parsed"
    def c5():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("cse,canonicalize,convert-arith-to-llvm")
        ok = len(p["tree"]["children"]) == 3
        return ok, "flat three passes parsed"
    def c6():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"def pipeline_to_text\b")
        return ok, "pipeline_to_text function defined"
    def c7():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("cse")
        ok = p["type"] == "pipeline"
        return ok, "type=pipeline returned"
    return [("file_exists", c1), ("parse_pipeline_def", c2), ("single_pass", c3),
            ("two_passes", c4), ("three_passes", c5), ("to_text_def", c6), ("type_pipeline", c7)]


# ============================================================
# SCENARIO 8: pipeline-parser-nested
# ============================================================
def s08_pipeline_nested() -> List[Tuple[str, Callable]]:
    def c1():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(cse,canonicalize)")
        ok = p["tree"]["kind"] == "anchor"
        return ok, "anchor kind for op-anchored pipeline"
    def c2():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(cse,canonicalize)")
        ok = p["tree"]["label"] == "builtin.module"
        return ok, "builtin.module label correct"
    def c3():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(func.func(cse,canonicalize),convert-arith-to-llvm)")
        children = p["tree"]["children"]
        ok = any(c["kind"] == "anchor" and c["label"] == "func.func" for c in children)
        return ok, "func.func nested anchor found"
    def c4():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(func.func(cse,canonicalize),convert-arith-to-llvm)")
        func_func = next((c for c in p["tree"]["children"] if c.get("label") == "func.func"), None)
        ok = func_func is not None and len(func_func["children"]) == 2
        return ok, "func.func has 2 child passes"
    def c5():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"class _PipelineParser")
        return ok, "_PipelineParser class present"
    def c6():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"def _parse_pipeline\b")
        return ok, "_parse_pipeline method present"
    def c7():
        from ir_explorer.parsers.pipeline_parser import pipeline_to_text
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(func.func(cse))")
        txt = pipeline_to_text(p["tree"])
        ok = "builtin.module" in txt and "func.func" in txt and "cse" in txt
        return ok, "pipeline_to_text includes all levels"
    return [("anchor_kind", c1), ("module_label", c2), ("func_func_anchor", c3),
            ("func_func_children", c4), ("parser_class", c5), ("parse_pipeline_method", c6), ("to_text_complete", c7)]


# ============================================================
# SCENARIO 9: pipeline-parser-options
# ============================================================
def s09_pipeline_options() -> List[Tuple[str, Callable]]:
    def c1():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"def _parse_options\b")
        return ok, "_parse_options method present"
    def c2():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("canonicalize{top-down=true}")
        ok = p["tree"]["options"].get("top-down") == "true"
        return ok, "option key=value parsed"
    def c3():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("mlir-print-ir{before=cse}")
        ok = len(p["tree"]["options"]) >= 1
        return ok, "options dict populated"
    def c4():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"_read_option_value")
        return ok, "_read_option_value method present"
    def c5():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("builtin.module(convert-func-to-llvm{use-bare-ptr-memref-call-conv=1})")
        child = p["tree"]["children"][0]
        ok = child["kind"] == "pass" and len(child["options"]) >= 1
        return ok, "nested pass with options parsed"
    def c6():
        ok = contains("ir_explorer/parsers/pipeline_parser.py", r"options.*\{\}")
        return ok, "default empty options dict present"
    def c7():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        p = parse_pipeline("any(cse,canonicalize)")
        ok = p["tree"]["label"] == "any" and p["tree"]["kind"] == "anchor"
        return ok, "any op-anchor parsed"
    return [("parse_options_method", c1), ("key_value_option", c2), ("options_populated", c3),
            ("read_option_value", c4), ("nested_with_options", c5), ("empty_options", c6), ("any_anchor", c7)]


# ============================================================
# SCENARIO 10: html-gen-ir-tree
# ============================================================
def s10_html_ir_tree() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("ir_explorer/generators/html_gen.py")
        return ok, "html_gen.py exists"
    def c2():
        ok = contains("ir_explorer/generators/html_gen.py", r"def generate_html\b")
        return ok, "generate_html function defined"
    def c3():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir("module {\n  func.func @f(%a: i32) -> i32 {\n    return %a : i32\n  }\n}")
        html = generate_html(data, filename="test.mlir")
        ok = "<!DOCTYPE html>" in html
        return ok, "HTML has DOCTYPE"
    def c4():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir("module {\n  func.func @f(%a: i32) -> i32 {\n    return %a : i32\n  }\n}")
        html = generate_html(data, filename="test.mlir")
        ok = "IR_DATA" in html
        return ok, "IR_DATA embedded in HTML"
    def c5():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir("module {\n  func.func @f(%a: i32) -> i32 {\n    return %a : i32\n  }\n}")
        html = generate_html(data, filename="test.mlir")
        ok = "d3@7.9.0" in html or "d3.min.js" in html
        return ok, "D3.js CDN present"
    def c6():
        from ir_explorer.parsers.mlir_parser import parse_mlir
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir("module {\n  func.func @f(%a: i32) -> i32 {\n    return %a : i32\n  }\n}")
        html = generate_html(data, filename="test.mlir")
        ok = "viz-standalone" in html or "Viz" in html
        return ok, "Viz.js CDN present"
    def c7():
        ok = contains("ir_explorer/generators/html_gen.py", r"dark|0d1117|161b22")
        return ok, "dark theme colors present"
    return [("file_exists", c1), ("generate_html_def", c2), ("doctype", c3),
            ("ir_data_embedded", c4), ("d3_cdn", c5), ("viz_cdn", c6), ("dark_theme", c7)]


# ============================================================
# SCENARIO 11: html-gen-cfg
# ============================================================
def s11_html_cfg() -> List[Tuple[str, Callable]]:
    def c1():
        ok = contains("ir_explorer/generators/html_gen.py", r"def _build_cfg_dots\b")
        return ok, "_build_cfg_dots function present"
    def c2():
        ok = contains("ir_explorer/generators/html_gen.py", r"def _cfg_to_dot\b")
        return ok, "_cfg_to_dot function present"
    def c3():
        from ir_explorer.generators.html_gen import _cfg_to_dot
        cfg = {"blocks": [{"id": "entry", "label": "^entry"}, {"id": "bb1", "label": "^bb1"}],
               "edges": [{"source": "entry", "target": "bb1"}]}
        dot = _cfg_to_dot("@test", cfg)
        ok = "digraph" in dot and "entry" in dot
        return ok, "_cfg_to_dot generates valid DOT"
    def c4():
        from ir_explorer.generators.html_gen import _cfg_to_dot
        cfg = {"blocks": [{"id": "entry", "label": "^entry"}, {"id": "bb1", "label": "^bb1"}],
               "edges": [{"source": "entry", "target": "bb1"}]}
        dot = _cfg_to_dot("@test", cfg)
        ok = "entry -> bb1" in dot or "entry->bb1" in dot
        return ok, "DOT has edge entry->bb1"
    def c5():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        html = generate_html(data, filename="branching.mlir")
        ok = "CFG_DOTS" in html
        return ok, "CFG_DOTS embedded in HTML"
    def c6():
        ok = contains("ir_explorer/generators/html_gen.py", r"rankdir=TB")
        return ok, "rankdir=TB in DOT template"
    def c7():
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        from ir_explorer.generators.html_gen import generate_html
        data = parse_mlir_file(os.path.join(ROOT, "tests/fixtures/branching.mlir"))
        html = generate_html(data, filename="branching.mlir")
        ok = "func-select" in html or "cfg-controls" in html
        return ok, "CFG function selector in HTML"
    return [("build_cfg_dots", c1), ("cfg_to_dot", c2), ("dot_generated", c3),
            ("dot_edge", c4), ("cfg_dots_embedded", c5), ("rankdir_tb", c6), ("func_selector", c7)]


# ============================================================
# SCENARIO 12: html-gen-pipeline
# ============================================================
def s12_html_pipeline() -> List[Tuple[str, Callable]]:
    def c1():
        ok = contains("ir_explorer/generators/html_gen.py", r"def generate_pipeline_html\b")
        return ok, "generate_pipeline_html function defined"
    def c2():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        from ir_explorer.generators.html_gen import generate_pipeline_html
        p = parse_pipeline("builtin.module(func.func(cse))")
        html = generate_pipeline_html(p, pipeline_str="builtin.module(func.func(cse))")
        ok = "PIPELINE_DATA" in html
        return ok, "PIPELINE_DATA embedded"
    def c3():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        from ir_explorer.generators.html_gen import generate_pipeline_html
        p = parse_pipeline("builtin.module(cse,canonicalize)")
        html = generate_pipeline_html(p)
        ok = "<!DOCTYPE html>" in html
        return ok, "pipeline HTML has DOCTYPE"
    def c4():
        ok = contains("ir_explorer/generators/html_gen.py", r"renderPipelinePanel|buildPipelineView")
        return ok, "pipeline rendering JS function present"
    def c5():
        ok = contains("ir_explorer/generators/html_gen.py", r"kb-anchor|kb-pass")
        return ok, "anchor/pass badge CSS classes present"
    def c6():
        from ir_explorer.parsers.pipeline_parser import parse_pipeline
        from ir_explorer.generators.html_gen import generate_pipeline_html
        p = parse_pipeline("builtin.module(func.func(cse))")
        html = generate_pipeline_html(p)
        import json
        start = html.index("PIPELINE_DATA = ") + len("PIPELINE_DATA = ")
        end = html.index(";", start)
        parsed = json.loads(html[start:end])
        ok = parsed.get("type") == "pipeline"
        return ok, "PIPELINE_DATA JSON is valid and type=pipeline"
    def c7():
        ok = contains("ir_explorer/generators/html_gen.py", r"showTab.*pipeline|pipeline.*showTab")
        return ok, "pipeline tab switching present"
    return [("generate_pipeline_html", c1), ("pipeline_data_embedded", c2), ("doctype", c3),
            ("render_fn", c4), ("css_badges", c5), ("valid_json", c6), ("tab_switching", c7)]


# ============================================================
# SCENARIO 13: cli-view-command
# ============================================================
def s13_cli_view() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("ir_explorer/cli.py")
        return ok, "cli.py exists"
    def c2():
        ok = contains("ir_explorer/cli.py", r"def cmd_view\b")
        return ok, "cmd_view function defined"
    def c3():
        ok = contains("ir_explorer/cli.py", r"def main\b")
        return ok, "main function defined"
    def c4():
        ok = contains("ir_explorer/cli.py", r"subparsers.*add_parser|add_parser.*view")
        return ok, "view subparser registered"
    def c5():
        ok = contains("ir_explorer/cli.py", r"webbrowser\.open")
        return ok, "webbrowser.open call present"
    def c6():
        ok = contains("ir_explorer/cli.py", r"no.open|no_open")
        return ok, "--no-open flag present"
    def c7():
        ok = contains("ir_explorer/cli.py", r"generate_html")
        return ok, "generate_html called in cmd_view"
    return [("file_exists", c1), ("cmd_view_def", c2), ("main_def", c3),
            ("view_subparser", c4), ("webbrowser", c5), ("no_open", c6), ("generate_html_call", c7)]


# ============================================================
# SCENARIO 14: cli-pipeline-command
# ============================================================
def s14_cli_pipeline() -> List[Tuple[str, Callable]]:
    def c1():
        ok = contains("ir_explorer/cli.py", r"def cmd_pipeline\b")
        return ok, "cmd_pipeline function defined"
    def c2():
        ok = contains("ir_explorer/cli.py", r"parse_pipeline")
        return ok, "parse_pipeline called in CLI"
    def c3():
        ok = contains("ir_explorer/cli.py", r"pipeline_to_text")
        return ok, "pipeline_to_text called in CLI"
    def c4():
        ok = contains("ir_explorer/cli.py", r"add_parser.*pipeline")
        return ok, "pipeline subparser registered"
    def c5():
        ok = contains("ir_explorer/cli.py", r"def cmd_export\b")
        return ok, "cmd_export function defined"
    def c6():
        ok = contains("ir_explorer/cli.py", r"def cmd_info\b")
        return ok, "cmd_info function defined"
    def c7():
        ok = contains("ir_explorer/cli.py", r"def cmd_serve\b")
        return ok, "cmd_serve function defined"
    return [("cmd_pipeline_def", c1), ("parse_pipeline_called", c2), ("to_text_called", c3),
            ("pipeline_subparser", c4), ("cmd_export", c5), ("cmd_info", c6), ("cmd_serve", c7)]


# ============================================================
# SCENARIO 15: skill-md-completeness
# ============================================================
def s15_skill_md() -> List[Tuple[str, Callable]]:
    def c1():
        ok = file_exists("SKILL.md")
        return ok, "SKILL.md exists"
    def c2():
        ok = contains("SKILL.md", r"irx view")
        return ok, "irx view command documented"
    def c3():
        ok = contains("SKILL.md", r"irx pipeline")
        return ok, "irx pipeline command documented"
    def c4():
        ok = contains("SKILL.md", r"irx export")
        return ok, "irx export command documented"
    def c5():
        ok = contains("SKILL.md", r"MLIR|mlir")
        return ok, "MLIR mentioned in SKILL.md"
    def c6():
        ok = contains("SKILL.md", r"LLVM|llvm")
        return ok, "LLVM mentioned in SKILL.md"
    def c7():
        ok = contains("SKILL.md", r"Cursor|cursor|Copilot|copilot")
        return ok, "Platform support mentioned"
    return [("file_exists", c1), ("irx_view_doc", c2), ("irx_pipeline_doc", c3),
            ("irx_export_doc", c4), ("mlir_mentioned", c5), ("llvm_mentioned", c6), ("platform_support", c7)]


# ============================================================
# Test runner
# ============================================================

SCENARIOS = [
    ("01-mlir-parser-basic", "MLIR parser basic functionality", s01_mlir_parser_basic),
    ("02-mlir-parser-regions", "MLIR parser nested regions", s02_mlir_parser_regions),
    ("03-mlir-parser-blocks", "MLIR parser basic block extraction", s03_mlir_parser_blocks),
    ("04-mlir-cfg-extraction", "MLIR CFG graph extraction", s04_mlir_cfg),
    ("05-llvm-parser-basic", "LLVM IR parser basic functionality", s05_llvm_parser_basic),
    ("06-llvm-cfg-extraction", "LLVM IR CFG extraction", s06_llvm_cfg),
    ("07-pipeline-parser-flat", "Pipeline parser: flat passes", s07_pipeline_flat),
    ("08-pipeline-parser-nested", "Pipeline parser: nested anchors", s08_pipeline_nested),
    ("09-pipeline-parser-options", "Pipeline parser: pass options", s09_pipeline_options),
    ("10-html-gen-ir-tree", "HTML generator: IR tree view", s10_html_ir_tree),
    ("11-html-gen-cfg", "HTML generator: CFG view", s11_html_cfg),
    ("12-html-gen-pipeline", "HTML generator: pipeline view", s12_html_pipeline),
    ("13-cli-view-command", "CLI: view command", s13_cli_view),
    ("14-cli-pipeline-command", "CLI: pipeline + other commands", s14_cli_pipeline),
    ("15-skill-md-completeness", "SKILL.md completeness", s15_skill_md),
]

N_WORKERS = 8
N_RUNS = 10


def run_scenario_once(scenario_id, description, scenario_fn):
    """Run all 7 checks for a scenario once. Returns (passed, failed, errors)."""
    checks = scenario_fn()
    passed = 0
    failed = 0
    errors = []
    for check_name, check_fn in checks:
        try:
            ok, msg = check_fn()
            if ok:
                passed += 1
            else:
                failed += 1
                errors.append("  FAIL [{}] {}: {}".format(scenario_id, check_name, msg))
        except Exception as e:
            failed += 1
            errors.append("  ERROR [{}] {}: {}".format(scenario_id, check_name, str(e)))
    return passed, failed, errors


def smoke_test():
    """Run each scenario once. Abort on any failure."""
    print("\n=== SMOKE TEST (1 run per scenario) ===")
    total_passed = 0
    total_failed = 0
    for sid, desc, fn in SCENARIOS:
        passed, failed, errors = run_scenario_once(sid, desc, fn)
        total_passed += passed
        total_failed += failed
        status = "PASS" if failed == 0 else "FAIL"
        print("  [{}] {} — {}/{} checks".format(status, sid, passed, passed + failed))
        for err in errors:
            print(err)
    print("\nSmoke test: {}/{} checks passed".format(total_passed, total_passed + total_failed))
    return total_failed == 0


def run_task(args):
    """Worker function for batch testing."""
    sid, desc, scenario_fn, run_idx = args
    return run_scenario_once(sid, desc, scenario_fn)


def batch_test():
    """Run N_WORKERS × N_RUNS iterations of all scenarios."""
    print("\n=== BATCH TEST ({} workers × {} runs × {} scenarios × 7 checks) ===".format(
        N_WORKERS, N_RUNS, len(SCENARIOS)))
    print("Expected total checks: {}".format(N_WORKERS * N_RUNS * len(SCENARIOS) * 7))

    tasks = []
    for run in range(N_RUNS):
        for sid, desc, fn in SCENARIOS:
            for _ in range(N_WORKERS):
                tasks.append((sid, desc, fn, run))

    total_passed = 0
    total_failed = 0
    all_errors = []

    start = time.time()
    with ThreadPoolExecutor(max_workers=N_WORKERS) as executor:
        futures = [executor.submit(run_task, t) for t in tasks]
        for future in as_completed(futures):
            passed, failed, errors = future.result()
            total_passed += passed
            total_failed += failed
            all_errors.extend(errors)

    elapsed = time.time() - start
    total = total_passed + total_failed
    print("\nBatch results:")
    print("  Total checks:  {}".format(total))
    print("  Passed:        {}".format(total_passed))
    print("  Failed:        {}".format(total_failed))
    print("  Pass rate:     {:.1f}%".format(total_passed / total * 100 if total else 0))
    print("  Elapsed:       {:.2f}s".format(elapsed))

    if all_errors:
        print("\nFailures:")
        # De-duplicate
        seen = set()
        for e in all_errors:
            if e not in seen:
                seen.add(e)
                print(e)

    return total_failed == 0


def main():
    print("ir-explorer test harness")
    print("=" * 50)

    # Smoke test first
    if not smoke_test():
        print("\nSmoke test FAILED — aborting batch test.")
        sys.exit(1)

    print("\nSmoke test PASSED — starting batch test.")

    if not batch_test():
        print("\nBatch test FAILED.")
        sys.exit(1)

    print("\n✓ ALL TESTS PASSED")
    sys.exit(0)


if __name__ == "__main__":
    main()
