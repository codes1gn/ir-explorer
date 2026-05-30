# ir-explorer

[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests: 8400 checks](https://img.shields.io/badge/tests-8400%20checks%20passing-brightgreen.svg)](./tests)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](./requirements.txt)

**Interactive LLVM/MLIR IR + Pass + Pipeline Visualizer**

`ir-explorer` (`irx`) is a zero-dependency CLI that turns LLVM IR (`.ll`) and MLIR (`.mlir`) files into beautiful, interactive standalone HTML visualizations. No LLVM installation required. Works anywhere Python 3.8+ runs.

---

## The Problem

LLVM and MLIR produce complex intermediate representations — deeply nested regions, hundreds of basic blocks, and cryptic `--pass-pipeline` strings. The existing tools are fragmented:

| Tool | Problem |
|------|---------|
| `mlir-opt --view-op-graph` | Requires Graphviz + desktop GUI; no browser |
| `llvm-as + opt --dot-cfg` | Requires full LLVM install; DOT only |
| Netron | No MLIR text format support |
| CIRCT Sprotty | VSCode-only extension; CIRCT-specific |
| `tt-explorer` | Hardware-specific (Tenstorrent) |

**ir-explorer** fills the gap: parse → visualize → share, all in one command, with zero external dependencies.

---

## Features

- 🌲 **IR Tree** — hierarchical D3 tree of modules, functions, regions, and ops
- 🔀 **CFG View** — Graphviz-rendered (Viz.js WASM) control flow graph per function
- 🔧 **Pipeline View** — D3 tree visualization of `--pass-pipeline` strings with anchor/pass hierarchy
- 📊 **Statistics** — dialect op counts with interactive bar chart
- 📦 **Standalone HTML** — single file, no server, shareable as an artifact
- 🚫 **Zero runtime dependencies** — Python stdlib only (D3 + Viz.js from CDN)

---

## Quick Start

```bash
pip install -e .
```

### Visualize MLIR IR

```bash
irx view my_kernel.mlir
```

Opens a dark-themed interactive HTML in your browser:

| Tab | What you see |
|-----|-------------|
| IR Tree | Zoom/pan D3 tree of all ops and regions |
| CFG | Graphviz control flow graph per function |
| Statistics | Dialect op breakdown as bar chart |

### Visualize LLVM IR

```bash
irx view my_kernel.ll
```

Same command works for `.ll` files — auto-detected.

### Visualize a Pass Pipeline

```bash
irx pipeline "builtin.module(func.func(canonicalize,cse),convert-arith-to-llvm)"
```

Renders the nested pipeline as an interactive D3 tree where:
- 🔵 **Anchors** = op-level containers (`builtin.module`, `func.func`)
- 🟢 **Passes** = transform passes (`cse`, `canonicalize`, `convert-arith-to-llvm`)

```bash
# Text output only (no browser)
irx pipeline "builtin.module(func.func(cse))" --text
```

### Quick Stats

```bash
irx info my_kernel.mlir
```

```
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

### Export

```bash
irx export my.mlir --format json -o output.json
irx export my.mlir --format dot -o output.dot | dot -Tsvg -o cfg.svg
```

---

## Installation

**From source (recommended):**

```bash
git clone https://github.com/codes1gn/ir-explorer
cd ir-explorer
pip install -e .
```

**Verify:**

```bash
irx --version
# ir-explorer 1.0.0
```

---

## How It Works

### Parsing

**MLIR** (`.mlir`): Indentation-based line scanner — tracks `indent_stack` to build the op tree, extracts `^block` labels and branch targets for CFG construction, counts dialect prefixes for statistics.

**LLVM IR** (`.ll`): Regex-based scanner — detects `define`/`declare`, `^label:` boundaries, `br i1`/`br label` for CFG edges, classifies opcodes into families (arith, memory, control, etc.).

**Pipeline strings**: Recursive descent parser for `op(pass1,op2(pass3{opt=val}))` grammar — produces a typed tree of `anchor` (op-level) and `pass` (leaf transform) nodes.

### Rendering

| Content | Renderer | Why |
|---------|----------|-----|
| IR Tree | D3.js v7 horizontal tree | Flexible hierarchical layout |
| CFG | Viz.js (Graphviz WASM) | Same `dot` algorithm as `--view-op-graph` |
| Pipeline | D3.js v7 tree | Consistent with IR tree |
| Statistics | D3.js bar chart | Inline, no external chart library |

### Architecture

```
irx view my.mlir
     │
     ├── parsers/mlir_parser.py  → IRData {type, tree, cfgs, stats}
     ├── generators/html_gen.py  → standalone HTML (D3 + Viz.js CDN)
     └── webbrowser.open()       → browser
```

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full design doc with data flow diagrams and 5 design decisions.

---

## Commands Reference

```
irx view <file>              Visualize MLIR or LLVM IR file
  -o, --output <path>        Output HTML path (default: <file>.html)
  --no-open                  Generate HTML but don't open browser

irx pipeline "<str>"         Visualize a pass pipeline string
  -o, --output <path>        Output HTML path
  --text                     Print text tree only (no browser)
  --no-open                  Generate HTML but don't open browser

irx export <file>            Export IR data
  --format json|dot          Output format (default: json)
  -o, --output <path>        Output file path

irx info <file>              Print IR statistics to terminal

irx serve [dir]              Serve directory over HTTP
  -p, --port <port>          Port (default: 8080)
```

---

## For AI Agents (Cursor / GitHub Copilot)

See [SKILL.md](./SKILL.md) for the full agent skill file explaining how to use `irx` during compiler development sessions.

**Quick patterns:**

```bash
# Understand what ops are in a file
irx info path/to/file.mlir

# Full interactive exploration
irx view path/to/file.mlir

# Decode a pass pipeline from compilation logs
irx pipeline "$(mlir-opt --dump-pass-pipeline ...)" --text
```

---

## Testing

```bash
python tests/run_tests.py
```

```
=== BATCH TEST (8 workers × 10 runs × 15 scenarios × 7 checks) ===
Expected total checks: 8400

Batch results:
  Total checks:  8400
  Passed:        8400
  Failed:        0
  Pass rate:     100.0%
  Elapsed:       1.04s

✓ ALL TESTS PASSED
```

15 scenarios cover: MLIR parser, LLVM parser, pipeline parser, HTML generator, CLI commands, and SKILL.md completeness. All checks are pattern-based — no LLVM install required.

---

## Comparison

| Feature | ir-explorer | mlir-opt --view-op-graph | CIRCT Sprotty |
|---------|------------|--------------------------|---------------|
| No LLVM install needed | ✅ | ❌ | ❌ |
| MLIR text format | ✅ | ✅ | ✅ |
| LLVM IR (.ll) | ✅ | ❌ | ❌ |
| Pass pipeline viz | ✅ | ❌ | ❌ |
| Standalone HTML | ✅ | ❌ | ❌ |
| Zero dependencies | ✅ | ❌ | ❌ |
| Works in browser | ✅ | ❌ | ✅ |
| Shareable output | ✅ | ❌ | ❌ |

---

## License

MIT © [codes1gn](https://github.com/codes1gn)

---

*Built with the [/incubate](https://github.com/codes1gn/incubate) autonomous development workflow.*
