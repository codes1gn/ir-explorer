<div align="center">

# &#x1F52D; ir-explorer

### Interactive LLVM/MLIR IR + Pass + Pipeline Visualizer

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue?logo=python&logoColor=white&style=flat-square)](https://www.python.org)
[![Tests](https://img.shields.io/badge/tests-8%2C400%20passing-brightgreen?style=flat-square)](./tests)
[![Zero deps](https://img.shields.io/badge/deps-zero-orange?style=flat-square)](./requirements.txt)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)](LICENSE)

[&#x1F310; Website](https://codes1gn.github.io/ir-explorer) &bull;
[&#x2753; Why](#the-problem) &bull;
[&#x1F680; Quick Start](#quick-start) &bull;
[&#x1F4CB; Commands](#commands-reference) &bull;
[&#x1F9EA; Tests](#testing)

</div>

---

## The Problem

LLVM and MLIR produce complex intermediate representations — deeply nested regions, hundreds of basic blocks, and cryptic `--pass-pipeline` strings. The existing tools are fragmented:

| Tool | Problem |
|------|---------|
| `mlir-opt --view-op-graph` | Requires Graphviz + desktop GUI; no browser |
| `llvm-as + opt --dot-cfg` | Requires full LLVM install; DOT only |
| Netron | No MLIR text format support |
| CIRCT Sprotty | VSCode-only extension; CIRCT-specific |

**ir-explorer** fills the gap: parse → visualize → share, all in one command, zero external dependencies.

---

## Quick Start

```bash
git clone https://github.com/codes1gn/ir-explorer
cd ir-explorer
pip install -e .

# Visualize a MLIR file
irx view my_kernel.mlir

# Visualize a LLVM IR file
irx view my_kernel.ll

# Decode a pass pipeline
irx pipeline "builtin.module(func.func(canonicalize,cse),convert-arith-to-llvm)"

# Quick stats in terminal
irx info my_kernel.mlir
```

---

## Features

- &#x1F333; **IR Tree** — hierarchical D3 tree of modules, functions, regions, and ops
- &#x1F500; **CFG View** — Viz.js (Graphviz WASM) control flow graph per function
- &#x1F527; **Pipeline View** — D3 tree visualization of `--pass-pipeline` strings
- &#x1F4CA; **Statistics** — dialect op counts with interactive bar chart
- &#x1F4E6; **Standalone HTML** — single file, no server, shareable as an artifact
- &#x1F6AB; **Zero runtime deps** — Python stdlib only (D3 + Viz.js from CDN)

---

## Demo

```
irx info my_kernel.mlir

==================================================
ir-explorer info: my_kernel.mlir
==================================================
IR type:    MLIR
Functions:  3
Total ops:  47
Dialect breakdown:
  arith           ████████████████████    32 (68.1%)
  func            ████████                 8 (17.0%)
  cf              ███                      7 (14.9%)
CFG summary:
  @matmul                         6 blocks,  8 edges
  @add_bias                       2 blocks,  2 edges
```

---

## How It Works

**MLIR** (`.mlir`): Indentation-based line scanner — tracks `indent_stack` to build the op tree, extracts `^block` labels for CFG.

**LLVM IR** (`.ll`): Regex-based scanner — detects `define`/`declare`, `^label:` boundaries, `br` instructions for CFG edges.

**Pipeline strings**: Recursive descent parser for `op(pass1,op2(pass3))` grammar — produces typed tree of `anchor` and `pass` nodes.

| Content | Renderer | Why |
|---------|----------|-----|
| IR Tree | D3.js v7 horizontal tree | Flexible hierarchical layout |
| CFG | Viz.js (Graphviz WASM) | Same algorithm as `--view-op-graph` |
| Pipeline | D3.js v7 tree | Consistent with IR tree |
| Statistics | D3.js bar chart | Inline, no chart library |

---

## Commands Reference

```
irx view <file>              Visualize MLIR or LLVM IR file
  -o, --output <path>        Output HTML path
  --no-open                  Generate but don't open browser

irx pipeline "<str>"         Visualize a pass pipeline string
  -o, --output <path>        Output HTML path
  --text                     Print text tree only (no browser)

irx export <file>            Export IR data
  --format json|dot          Output format (default: json)

irx info <file>              Print IR statistics to terminal

irx serve [dir]              Serve directory over HTTP (-p port)
```

---

## vs. Other Tools

| Feature | ir-explorer | mlir-opt --view-op-graph | CIRCT Sprotty |
|---------|:-----------:|:------------------------:|:-------------:|
| No LLVM install needed | ✅ | ❌ | ❌ |
| MLIR text format | ✅ | ✅ | ✅ |
| LLVM IR (.ll) | ✅ | ❌ | ❌ |
| Pass pipeline viz | ✅ | ❌ | ❌ |
| Standalone HTML | ✅ | ❌ | ❌ |
| Zero dependencies | ✅ | ❌ | ❌ |
| Shareable output | ✅ | ❌ | ❌ |

---

## Testing

```bash
python tests/run_tests.py --workers 8 --runs 10
```

```
15 scenarios × 7 checks × 8 workers × 10 runs = 8,400 checks
Pass rate: 100.0% ✅
```

Scenarios cover: MLIR parser, LLVM parser, pipeline parser, HTML generator, CLI commands, SKILL.md completeness. All checks are pattern-based — no LLVM install required.

---

## For AI Agents (Cursor / GitHub Copilot)

See [SKILL.md](./SKILL.md) for the full agent skill file.

```bash
# Cursor
cp SKILL.md ~/.cursor/skills/ir-explorer/SKILL.md

# GitHub Copilot
cp SKILL.md ~/.copilot/skills/ir-explorer/SKILL.md
```

---

## License

MIT © [codes1gn](https://github.com/codes1gn)

---

<div align="center">
  <sub>8,400/8,400 checks passing &bull; zero dependencies &bull; no LLVM install required</sub>
</div>
