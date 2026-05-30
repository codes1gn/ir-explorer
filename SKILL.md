# ir-explorer (irx) — SKILL.md
## AI Agent Skill: Using ir-explorer for LLVM/MLIR Visualization

This file tells AI agents (Cursor, GitHub Copilot) how to use the `irx` CLI
to visualize LLVM IR, MLIR, and compilation pass pipelines during development.

---

## Installation

```bash
pip install -e /path/to/ir-explorer
# or directly run:
python -m ir_explorer <command>
```

---

## Core Commands

### `irx view <file>` — Visualize IR

Open an interactive HTML visualization of any `.mlir` or `.ll` file:

```bash
irx view my_kernel.mlir
irx view my_kernel.ll
irx view my_kernel.mlir --no-open    # generate HTML without opening browser
irx view my_kernel.mlir -o out.html  # save to specific path
```

The HTML is standalone (no server needed). It contains:
- **IR Tree tab** — hierarchical D3 tree of ops, regions, blocks
- **CFG tab** — Graphviz-rendered control flow graph per function
- **Statistics tab** — dialect op counts with bar chart

### `irx pipeline "<pipeline-string>"` — Visualize Pass Pipeline

Visualize an MLIR `--pass-pipeline` string:

```bash
irx pipeline "builtin.module(func.func(canonicalize,cse),convert-arith-to-llvm)"
irx pipeline "builtin.module(func.func(cse))" --text   # text tree only, no browser
irx pipeline "builtin.module(cse)" -o pipeline.html
```

Example with complex pipeline:
```bash
irx pipeline "builtin.module(func.func(canonicalize{top-down=true},cse),\
  convert-arith-to-llvm,\
  convert-func-to-llvm{use-bare-ptr-memref-call-conv=1})"
```

### `irx export <file>` — Export to JSON or DOT

```bash
irx export my.mlir --format json -o my.json
irx export my.mlir --format dot -o my.dot
irx export my.ll --format json
```

### `irx info <file>` — Quick Stats

```bash
irx info my_kernel.mlir
```

Output: IR type, function count, op count, dialect breakdown, CFG summary.

### `irx serve [dir]` — Local HTTP Server

```bash
irx serve                   # serve current directory on :8080
irx serve ./output -p 9090
```

---

## AI Agent Usage Patterns

### When a user asks to understand a compiled IR

```bash
# Generate and show the IR visualization
irx view path/to/file.mlir
```

Describe what you see:
- Functions and their regions
- Op types and dialects used
- CFG shape (loops, conditionals, dominators)

### When a user shares a pass pipeline string

```bash
irx pipeline "their-pipeline-string" --text
```

Interpret the output:
- `[anchor]` lines = op-level containers (e.g. `builtin.module`, `func.func`)
- `[pass]` lines = transform passes (e.g. `cse`, `canonicalize`)
- Options like `{top-down=true}` modify pass behavior

### When debugging compilation failures

```bash
irx info file.mlir   # quick check: what ops/dialects are present?
irx view file.mlir   # full visualization
irx export file.mlir --format dot | dot -Tsvg -o cfg.svg  # with Graphviz
```

### Working with LLVM IR (`.ll` files)

Same commands work for LLVM IR:
```bash
irx view output.ll
irx info output.ll
irx export output.ll --format json
```

---

## Platform Support

| Platform  | Integration                         |
|-----------|-------------------------------------|
| Cursor    | Use `irx` in terminal; HTML auto-opens in default browser |
| GitHub Copilot (VSCode) | Run `irx view` via integrated terminal; open HTML in Simple Browser |
| CLI       | `irx info` for quick text output; pipe `irx export --format dot` to Graphviz |

---

## Understanding the Output

### IR Tree Tab
- Root = `module`
- Children = `func.func`, `func.call`, dialects ops
- Click nodes to expand/collapse
- Zoom/pan with mouse

### CFG Tab
- Each function has its own CFG panel
- Nodes = basic blocks (`^entry`, `^bb1`, etc.)
- Edges = control flow (conditional/unconditional branches)
- Rendered by Viz.js (Graphviz WASM) — same algorithm as `--view-op-graph`

### Pipeline Tab (from `irx pipeline`)
- Horizontal D3 tree
- Blue nodes = anchored at op level
- Green leaves = transform passes
- Hover for pass options

---

## Tips for AI Agents

1. **Always run `irx info` first** for a quick summary before showing the full view
2. **Use `--no-open` in headless environments** — the HTML file is still generated
3. **`irx export --format dot`** is useful when Graphviz is available for custom rendering
4. **Pipeline strings** come from `mlir-opt --dump-pass-pipeline` or compilation logs
5. **Zero dependencies** — `irx` core uses only Python stdlib; no LLVM install required

---

## Data Files

This skill has no persistent data files. All data is in the input MLIR/LLVM IR files.

---

## Skill Version: 1.0.0
## Compatible platforms: Cursor, GitHub Copilot (VSCode), any CLI
