# ir-explorer — Architecture Document

## 1. Overview

ir-explorer is structured as a pure-Python CLI with a visualization layer that outputs standalone HTML. No server required for viewing; an optional `serve` command provides directory browsing.

```
┌─────────────────────────────────────────────────────────────────┐
│                         irx CLI                                  │
│  view | pipeline | export | info | serve                        │
└────────────────────────────────┬────────────────────────────────┘
                                 │
              ┌──────────────────┼───────────────────┐
              ▼                  ▼                    ▼
    ┌──────────────────┐ ┌──────────────┐  ┌─────────────────┐
    │  MLIR Parser     │ │  LLVM Parser │  │ Pipeline Parser │
    │ (mlir_parser.py) │ │(llvm_parser) │  │(pipeline_parser)│
    └────────┬─────────┘ └──────┬───────┘  └────────┬────────┘
             │                  │                    │
             └──────────────────┼────────────────────┘
                                ▼
                    ┌───────────────────────┐
                    │   IRData structure    │
                    │  {tree, cfgs, stats,  │
                    │   pipeline, type}     │
                    └───────────┬───────────┘
                                │
              ┌─────────────────┼──────────────┐
              ▼                 ▼              ▼
    ┌──────────────┐  ┌──────────────┐  ┌──────────┐
    │ HTML Generator│  │JSON Generator│  │DOT Export│
    │ (html_gen.py) │  │(json_gen.py) │  │          │
    └──────┬───────┘  └──────┬───────┘  └────┬─────┘
           │                 │               │
           ▼                 ▼               ▼
      output.html       output.json      output.dot
      (standalone)      (portable)       (graphviz)
```

## 2. Module Breakdown

### 2.1 `ir_explorer/parsers/mlir_parser.py`

**Responsibility**: Parse MLIR text format into IRData.

**Algorithm**: Indentation-based structural extraction (not full grammar parser)
- Line-by-line scan
- Use indentation level as nesting depth proxy
- Regex pattern matching for: function defs, block labels, op lines, branch targets
- Brace tracking for region open/close

**Output schema**:
```json
{
  "type": "mlir",
  "tree": {
    "id": "root", "kind": "module", "label": "module", "children": [
      {"id": "n1", "kind": "func", "label": "@add", "dialect": "func",
       "op_name": "func.func", "results": [], "line": 2, "children": [...]}
    ]
  },
  "cfgs": {
    "@add": {
      "blocks": [{"id": "entry", "label": "^entry", "ops": []}],
      "edges": [{"source": "entry", "target": "bb1"}]
    }
  },
  "stats": {"arith": 4, "func": 2, "affine": 3}
}
```

**Design decisions**:
- **Indentation over brace-counting**: More reliable for MLIR since indentation is consistent; brace counting is used as fallback
- **Best-effort parsing**: Unknown dialects are parsed generically; custom op forms are handled if they match `word.word` pattern
- **Skips attributes/types**: Types like `memref<4x4xf32>` are not parsed — only op names and SSA values matter for visualization

### 2.2 `ir_explorer/parsers/llvm_parser.py`

**Responsibility**: Parse LLVM IR text format (`.ll` files) into IRData.

**Algorithm**: Regex-based, line-by-line
- `define` / `declare` for function boundaries
- `label:` for basic blocks  
- `br`, `ret`, `switch`, `invoke`, `callbr` for CFG edges

**Output schema**: Same IRData format as MLIR parser (compatible with same HTML generator)

### 2.3 `ir_explorer/parsers/pipeline_parser.py`

**Responsibility**: Parse MLIR pass pipeline strings.

**Algorithm**: Recursive descent parser for `op(e1,e2,...)` grammar

**Grammar**:
```
pipeline    := element (',' element)*
element     := pass_name ['{' options '}']
             | op_name '(' pipeline ')'
pass_name   := [a-z][a-z0-9-]*
op_name     := [a-z][a-z0-9-.]* (contains dots)
options     := key ['=' value] (',' key ['=' value])*
```

**Output**:
```json
{
  "type": "pipeline",
  "tree": {
    "id": "root", "kind": "anchor", "label": "builtin.module", "children": [
      {"id": "n1", "kind": "anchor", "label": "func.func", "children": [
        {"id": "n2", "kind": "pass", "label": "canonicalize", "options": {}, "children": []},
        {"id": "n3", "kind": "pass", "label": "cse", "options": {}, "children": []}
      ]},
      {"id": "n4", "kind": "pass", "label": "convert-arith-to-llvm", "options": {}, "children": []}
    ]
  }
}
```

### 2.4 `ir_explorer/generators/html_gen.py`

**Responsibility**: Generate a standalone HTML visualization file.

**Template structure**:
- Dark theme (#0d1117 background — matches GitHub dark)
- Split layout: left sidebar (IR tree) + main content panel
- Tab bar: IR Tree | CFG | Pipeline | Statistics
- D3.js v7 (CDN) for collapsible tree in main panel
- Viz.js v3 (CDN) for Graphviz CFG rendering
- Embedded JSON data (irx embeds all parsed data as a JS const)

**HTML template variables**:
- `{FILENAME}` — source file name
- `{DATA_JSON}` — JSON-encoded IRData
- `{PIPELINE_JSON}` — optional pipeline data
- `{TITLE}` — page title

**Key JS functions in generated HTML**:
- `renderSidebar(tree)` — recursive collapsible tree in sidebar
- `renderIRTree(tree)` — D3 tree layout in main panel
- `renderCFG(cfgs, funcName)` — Viz.js Graphviz rendering
- `renderPipeline(pipelineTree)` — D3 tree for pipeline
- `renderStats(stats)` — horizontal bar chart
- `showTab(name)` — tab switching

### 2.5 `ir_explorer/generators/json_gen.py`

**Responsibility**: Export IRData as clean JSON.

Adds pretty-printing, removes internal `id` fields for cleaner output.

### 2.6 `ir_explorer/cli.py`

**Responsibility**: argparse CLI with subcommands.

```
irx view <file>          Parse and generate HTML → open browser
irx pipeline "<str>"     Parse pipeline string → HTML or print tree
irx export <file>        Export to JSON/DOT
irx info <file>          Print statistics to terminal
irx serve [dir]          Start http.server for directory browsing
```

Flags:
- `--output, -o <path>` — output file path
- `--format, -f json|dot|html` — export format
- `--no-open` — don't open browser after generating
- `--port, -p <N>` — port for serve mode (default 8547)
- `--func <name>` — focus CFG on specific function

### 2.7 `ir_explorer/server.py`

**Responsibility**: Simple directory server for `irx serve`.

Uses Python's `http.server.SimpleHTTPRequestHandler` with a custom index page that lists `.mlir` and `.ll` files and provides links to view them.

## 3. Data Flow

### `irx view simple.mlir`

```
1. cli.py: parse args → choose parser (MLIR) based on file extension
2. mlir_parser.py: parse_mlir(text) → IRData dict
3. html_gen.py: generate_html(IRData, filename) → HTML string
4. cli.py: write to output.html (default: {stem}.html)
5. cli.py: webbrowser.open(output.html)
```

### `irx pipeline "builtin.module(func.func(cse))"`

```
1. cli.py: detect pipeline command
2. pipeline_parser.py: parse_pipeline(string) → PipelineData
3. html_gen.py: generate_pipeline_html(PipelineData) → HTML string
4. cli.py: write + open browser
```

## 4. HTML Visualization Architecture

The generated HTML embeds all data and rendering logic in a single file:

```html
<html>
  <head><!-- CSS: dark theme, panels, tree styles --></head>
  <body>
    <!-- Header: filename, export button -->
    <!-- Tab bar: IR Tree | CFG | Pipeline | Stats -->
    <!-- Sidebar: collapsible tree (pure JS) -->
    <!-- Main panel: D3 tree OR Viz.js graph OR stats -->
    
    <script>const IR_DATA = {...};</script>  <!-- embedded JSON -->
    <script src="d3.min.js CDN"></script>
    <script src="viz-standalone.js CDN"></script>
    <script>/* rendering logic */</script>
  </body>
</html>
```

**D3 tree**: Uses `d3.hierarchy` + `d3.tree` for the IR structure view.
**Viz.js**: Receives DOT format string built from `cfgs` data; renders Graphviz SVG in-browser.
**Stats**: Pure JS canvas-free bar chart using `div` width styling.

## 5. Key Design Decisions

### D5.1: Viz.js over pure D3 for graph layout
**Decision**: Use Viz.js (Graphviz WASM) for CFG rendering rather than building a custom DAG layout.
**Rationale**: 
- Graphviz `dot` algorithm is the gold standard for hierarchical digraph layout
- MLIR's own `--view-op-graph` already outputs DOT format — Viz.js reads the same format
- Eliminates ~500 lines of custom layout code
- Produces better results than d3-force for CFGs
**Trade-off**: 3MB WASM bundle; requires CDN or local copy; async rendering

### D5.2: Indentation-based MLIR parsing
**Decision**: Use indentation depth (not full grammar) to infer nesting structure.
**Rationale**:
- MLIR canonical formatting uses consistent 2-space indentation
- Avoids implementing a full recursive descent parser for every dialect
- Brace counting is unreliable due to strings containing `{}`
**Trade-off**: Malformed or non-canonically-formatted MLIR may not parse correctly

### D5.3: Standalone HTML (no server at view time)
**Decision**: All visualizations are single-file HTML with embedded data.
**Rationale**:
- Zero friction: `irx view file.mlir` → browser opens, done
- Shareable: email/Slack the HTML file to colleagues
- Persistent: save for later without needing irx installed
**Trade-off**: Large IRs may produce large HTML files; CDN required for Viz.js

### D5.4: stdlib-only core, optional deps
**Decision**: Core functionality uses only Python stdlib. Flask not required.
**Rationale**:
- `pip install ir-explorer` must succeed in any environment
- `irx serve` uses `http.server.SimpleHTTPRequestHandler`
- Optional `flask` for future enhanced serve mode
**Trade-off**: Slightly less featured serve mode

### D5.5: Pattern-based tests (no LLVM/MLIR binaries)
**Decision**: All tests check source file patterns, not live execution with `mlir-opt`/`opt`.
**Rationale**:
- CI runs without LLVM installed (not in standard GitHub Actions)
- Tests run in seconds, not minutes
- No API token or binary dependencies
**Trade-off**: Tests don't verify visualization actually renders in browser

## 6. Error Handling

| Error | Behavior |
|-------|----------|
| File not found | Clear error message with path |
| Unrecognized file extension | Default to MLIR parser; print warning |
| Parse error (malformed IR) | Best-effort partial parse; warn about skipped lines |
| CDN unavailable (offline) | HTML renders structure tree (pure JS); Viz.js graph shows "CDN required" message |
| Empty IR file | Minimal tree with "Empty module" node |

## 7. Directory Structure

```
ir-explorer/
├── ir_explorer/
│   ├── __init__.py          # version = "1.0.0"
│   ├── __main__.py          # python -m ir_explorer
│   ├── cli.py               # irx CLI entry point
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── mlir_parser.py   # MLIR text format parser
│   │   ├── llvm_parser.py   # LLVM IR (.ll) parser
│   │   └── pipeline_parser.py  # Pass pipeline string parser
│   └── generators/
│       ├── __init__.py
│       ├── html_gen.py      # Standalone HTML generator
│       └── json_gen.py      # JSON/DOT export
├── tests/
│   ├── run_tests.py         # 15 scenarios × 7 checks × 8 workers × 10 runs
│   ├── fixtures/
│   │   ├── simple.mlir      # Basic MLIR with func, arith ops
│   │   ├── matmul.mlir      # Affine loop nest (3 nested for loops)
│   │   ├── branching.mlir   # MLIR with cf.cond_br for CFG testing
│   │   ├── simple.ll        # Basic LLVM IR function
│   │   └── branching.ll     # LLVM IR with branches for CFG testing
│   └── scenarios/           # 15 × scenario docs
├── docs/
│   └── index.html           # GitHub Pages
├── .github/
│   └── workflows/
│       ├── tests.yml        # CI: Python 3.9/3.11/3.12
│       └── pages.yml        # GitHub Pages deploy
├── PRD.md
├── ARCHITECTURE.md
├── SKILL.md                 # AI agent usage skill
├── README.md
├── setup.py
├── requirements.txt         # (empty — zero deps for core)
├── LICENSE
└── .gitignore
```

## 8. Future Work (Post-MVP)

- **Before/after diff**: Load `--mlir-print-ir-tree-dir` output directory, show IR evolution across passes
- **Monaco editor integration**: Live MLIR editing with real-time graph update
- **VSCode extension**: Using Sprotty/ELK for better compound-node layout (matching CIRCT pattern)
- **MLIR Python bindings**: Use `import mlir` for precise parsing when available
- **Share links**: Encode IR as URL fragment for sharing (like compiler explorer)
- **Plugin system**: Allow dialects to register custom node renderers
