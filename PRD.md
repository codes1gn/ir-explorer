# ir-explorer — Product Requirements Document

## 1. Problem Statement

LLVM/MLIR compiler developers lack accessible, interactive visualization tools for their IR and pass pipelines. The current state of the art:

- **`mlir-opt --view-op-graph`**: Generates Graphviz DOT, opens a desktop viewer — requires Graphviz + xdot installed, produces static images, no interactivity
- **`opt --dot-cfg`**: Writes `.dot` files — useful but needs external rendering
- **Netron**: ~28k ⭐, browser-based, but MLIR support is experimental and treats dialects uniformly with no structural understanding
- **CIRCT Sprotty**: VSCode extension, hardware-specific, complex setup
- **tt-explorer (Tenstorrent)**: Web-based but focused on greedy optimizer traces for their specific hardware

**Result**: Engineers working on Triton, IREE, XLA, CIRCT, and custom MLIR-based compilers resort to reading raw textual IR output from `--print-ir-after-all` to stderr — tedious, error-prone, and inaccessible to newcomers.

## 2. Goals

1. **G1**: Provide a zero-dependency CLI (`irx`) that generates interactive standalone HTML visualizations from MLIR/LLVM IR files
2. **G2**: Make the IR structure navigable — hierarchical regions, basic blocks, and operation details explorable by clicking
3. **G3**: Visualize pass pipelines as structured trees — show how passes nest and interact
4. **G4**: Generate control-flow graphs (CFG) for functions from both MLIR and LLVM IR
5. **G5**: Work offline — standalone HTML files require no server, no npm install, no Python runtime at view time
6. **G6**: Support any LLVM/MLIR-based compiler repo (CIRCT, IREE, Triton, custom DSLs)

## 3. Non-Goals

- **Not a full MLIR parser**: irx uses lightweight structural parsing; edge cases in rare dialects may not render perfectly
- **Not a debugger**: No step-through execution, no breakpoints
- **Not a diff tool**: Before/after IR diff is out of scope for MVP (planned future work)
- **Not real-time**: Does not integrate as a VSCode extension or LSP server
- **Not ML-model-specific**: Use Netron for ONNX/TFLite/PyTorch models

## 4. User Stories

### US-1: IR Structure Navigation
> As a compiler engineer working on a new dialect lowering pass, I want to open an MLIR file and navigate its region/block/op hierarchy visually so I can understand the IR structure without manually counting braces.

### US-2: CFG Visualization
> As an engineer debugging a control flow transformation, I want to see the control flow graph of a function so I can verify that loops and branches are structured correctly after my pass.

### US-3: Pass Pipeline Understanding
> As a new contributor to a MLIR-based compiler, I want to visualize the `--pass-pipeline` string as a tree so I can understand what passes run, in what order, and on what IR levels.

### US-4: Offline Sharing
> As a compiler team lead, I want to share an IR visualization with my team without requiring them to install anything — just open an HTML file in a browser.

### US-5: Quick Inspection
> As an engineer, I want to run `irx view my_pass_output.mlir` and get a browser window open with the IR in under 2 seconds.

## 5. Features (MVP)

### F1: IR Structure Tree
- Collapsible tree showing: module → functions → regions → blocks → operations
- Color-coded by node kind (module, func, op, block)
- Dialect-aware coloring (arith, func, linalg, affine, scf, etc.)
- Line number display
- Click to expand/collapse

### F2: Control Flow Graph (CFG)
- Per-function CFG from MLIR and LLVM IR
- Interactive Graphviz rendering via Viz.js (WebAssembly Graphviz in browser)
- Dark-themed nodes and edges
- Basic block labels and first-op previews

### F3: Pass Pipeline Tree
- Parse `--pass-pipeline="builtin.module(func.func(canonicalize,cse))"` syntax
- Render as interactive collapsible tree
- Show pass options inline
- Color by anchor op type vs. leaf pass

### F4: Dialect Statistics
- Bar chart of op counts grouped by dialect
- Useful for quickly understanding IR composition (e.g., "40% affine, 30% scf")

### F5: CLI (`irx`)
- `irx view <file.mlir|file.ll>` — generate and open HTML
- `irx pipeline "<pipeline-string>"` — visualize pipeline
- `irx export <file> -f json|dot` — export data
- `irx info <file>` — print statistics to terminal
- `irx serve [dir]` — start local web server to browse `.mlir`/`.ll` files

### F6: Export
- JSON export of parsed IR tree and CFG
- DOT format export for use with external Graphviz tools
- HTML export (standalone, embedded data)

## 6. Technical Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| CLI | Python 3.8+, argparse | Zero deps; cross-platform; standard library only for core |
| IR Parsing | Custom Python parsers | Lightweight; no MLIR Python bindings needed; handles both formats |
| Visualization | D3.js v7 + Viz.js v3 (CDN) | D3 for trees; Viz.js is Graphviz compiled to WASM — uses same layout algorithms as `mlir-opt --view-op-graph` |
| HTML output | Jinja2-style string templates | Single-file standalone HTML with embedded JSON data |
| Serve mode | Python `http.server` (stdlib) | No Flask/FastAPI dep needed for simple directory serving |
| Tests | Pattern-based, no MLIR/LLVM binaries needed | CI-friendly; runs without LLVM installed |

## 7. Platform Support

| Platform | Support |
|----------|---------|
| Linux (Ubuntu 20.04+) | ✅ Primary |
| macOS (12+) | ✅ Supported |
| Windows (10+) | ✅ Supported |
| MLIR text format | ✅ Core feature |
| LLVM IR (`.ll`) | ✅ Core feature |
| LLVM bitcode (`.bc`) | ❌ Out of scope (needs `llvm-dis`) |
| MLIR bytecode | ❌ Out of scope |

## 8. MLIR/LLVM Version Support

irx parses text format IR which is relatively stable across LLVM versions. Target:
- MLIR 15+ (modern properties syntax supported, older attrs-only syntax also handled)
- LLVM IR (any version of textual `.ll` format)
- Compiler repos: CIRCT, IREE, Triton, OpenXLA, any custom MLIR-based DSL

## 9. Success Criteria

| Metric | Target |
|--------|--------|
| Parse simple MLIR | ✅ Correct tree extraction |
| Parse LLVM IR `.ll` | ✅ Correct CFG extraction |
| Parse pipeline string | ✅ Correct nesting |
| Generate standalone HTML | ✅ Opens in browser without errors |
| CLI `irx view` | ✅ Works end-to-end |
| Test pass rate | ✅ 100% (8,400+ checks) |
| Zero runtime deps | ✅ Core runs on stdlib only |
| Supports Cursor + Copilot | ✅ SKILL.md for both platforms |

## 10. Skill Design

irx ships as:
1. A Python CLI package (`pip install ir-explorer`)
2. A skill (`SKILL.md`) for AI agents (Cursor, GitHub Copilot) that teaches the agent how to use `irx` during compiler development debugging sessions

The skill enables agents to:
- Visualize IR when debugging a pass
- Show users CFG before/after a transformation
- Explain IR structure through the visualization
