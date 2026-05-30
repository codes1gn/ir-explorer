"""
HTML visualization generator for ir-explorer.

Generates standalone HTML files with embedded D3.js + Viz.js visualizations.
No server required at view time — all data is embedded as JSON in the HTML.
"""

import json
import os
from typing import Dict, Any, Optional

# CDN URLs
_D3_CDN = "https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"
_VIZ_CDN = "https://cdn.jsdelivr.net/npm/@viz-js/viz@3.4.0/lib/viz-standalone.js"


def generate_html(
    ir_data: Dict[str, Any],
    filename: str = "unknown",
    pipeline_data: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generate a standalone HTML visualization from parsed IR data.

    Args:
        ir_data: Output from parse_mlir() or parse_llvm()
        filename: Source filename (for display in header)
        pipeline_data: Optional output from parse_pipeline()

    Returns:
        Complete HTML string
    """
    data_json = json.dumps(ir_data, indent=None)
    pipeline_json = json.dumps(pipeline_data or {}, indent=None)
    basename = os.path.basename(filename)
    ir_type = ir_data.get("type", "mlir").upper()

    # Build DOT strings for CFG rendering
    dot_strings = _build_cfg_dots(ir_data)
    dots_json = json.dumps(dot_strings)

    html = _TEMPLATE.format(
        TITLE="ir-explorer: {}".format(basename),
        FILENAME=basename,
        IR_TYPE=ir_type,
        D3_CDN=_D3_CDN,
        VIZ_CDN=_VIZ_CDN,
        DATA_JSON=data_json,
        PIPELINE_JSON=pipeline_json,
        DOTS_JSON=dots_json,
    )
    return html


def generate_pipeline_html(
    pipeline_data: Dict[str, Any],
    pipeline_str: str = "",
) -> str:
    """Generate HTML for pipeline visualization only."""
    pipeline_json = json.dumps(pipeline_data, indent=None)
    empty_data = json.dumps({"type": "pipeline", "tree": {}, "cfgs": {}, "stats": {}})

    html = _TEMPLATE.format(
        TITLE="ir-explorer: pipeline",
        FILENAME=pipeline_str[:60] + ("..." if len(pipeline_str) > 60 else ""),
        IR_TYPE="PIPELINE",
        D3_CDN=_D3_CDN,
        VIZ_CDN=_VIZ_CDN,
        DATA_JSON=empty_data,
        PIPELINE_JSON=pipeline_json,
        DOTS_JSON="{}",
    )
    return html


def _build_cfg_dots(ir_data: Dict[str, Any]) -> Dict[str, str]:
    """Build Graphviz DOT strings for each function's CFG."""
    cfgs = ir_data.get("cfgs", {})
    dots = {}
    for func_name, cfg in cfgs.items():
        dots[func_name] = _cfg_to_dot(func_name, cfg)
    return dots


def _cfg_to_dot(func_name: str, cfg: Dict[str, Any]) -> str:
    """Convert a CFG dict to a Graphviz DOT string."""
    safe_name = func_name.replace("@", "").replace(".", "_").replace("$", "_")
    lines = [
        'digraph "{}" {{'.format(safe_name),
        '  rankdir=TB;',
        '  bgcolor="#0d1117";',
        '  node [style=filled, fillcolor="#21262d", color="#30363d",',
        '        fontcolor="#c9d1d9", fontname="monospace", shape=box];',
        '  edge [color="#58a6ff", fontcolor="#8b949e"];',
    ]
    blocks = cfg.get("blocks", [])
    edges = cfg.get("edges", [])

    # Add nodes
    for block in blocks:
        bid = block["id"].replace("$", "_").replace("-", "_")
        label = block["label"].replace('"', '\\"')
        lines.append('  {} [label="{}"];'.format(bid, label))

    # Add edges
    seen_edges = set()
    for edge in edges:
        src = edge["source"].replace("$", "_").replace("-", "_")
        tgt = edge["target"].replace("$", "_").replace("-", "_")
        key = (src, tgt)
        if key not in seen_edges:
            seen_edges.add(key)
            lines.append('  {} -> {};'.format(src, tgt))

    lines.append("}")
    return "\n".join(lines)


# Main HTML template with embedded CSS + JS
_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{TITLE}</title>
<style>
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  background: #0d1117;
  color: #c9d1d9;
  font: 13px/1.5 'Cascadia Code', 'Fira Code', 'Consolas', monospace;
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}}
/* Header */
#hdr {{
  background: #161b22;
  border-bottom: 1px solid #30363d;
  padding: 8px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}}
#hdr .logo {{ color: #58a6ff; font-weight: bold; font-size: 15px; }}
#hdr .sep {{ color: #30363d; }}
#hdr .fname {{ color: #e3b341; }}
#hdr .badge {{
  background: #21262d;
  border: 1px solid #30363d;
  color: #8b949e;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 11px;
}}
#hdr .spacer {{ flex: 1; }}
.btn {{
  background: #21262d;
  border: 1px solid #30363d;
  color: #c9d1d9;
  padding: 4px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
}}
.btn:hover {{ background: #30363d; }}
/* Tabs */
#tabs {{
  display: flex;
  background: #161b22;
  border-bottom: 1px solid #30363d;
  flex-shrink: 0;
}}
.tab {{
  padding: 8px 18px;
  cursor: pointer;
  color: #8b949e;
  font-size: 13px;
  border-bottom: 2px solid transparent;
  transition: color 0.15s;
}}
.tab:hover {{ color: #c9d1d9; }}
.tab.active {{ color: #c9d1d9; border-bottom-color: #1f6feb; }}
/* Body layout */
#body {{
  display: flex;
  flex: 1;
  overflow: hidden;
}}
/* Sidebar */
#sidebar {{
  width: 280px;
  min-width: 180px;
  max-width: 400px;
  border-right: 1px solid #30363d;
  overflow-y: auto;
  padding: 8px 0;
  background: #0d1117;
  flex-shrink: 0;
}}
#sidebar-title {{
  padding: 4px 12px 8px;
  font-size: 11px;
  color: #8b949e;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  border-bottom: 1px solid #21262d;
  margin-bottom: 4px;
}}
/* Tree nodes in sidebar */
.tnode {{
  display: flex;
  align-items: center;
  padding: 2px 8px;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
  user-select: none;
}}
.tnode:hover {{ background: #161b22; }}
.tnode .arrow {{
  display: inline-block;
  width: 14px;
  font-size: 10px;
  color: #8b949e;
  flex-shrink: 0;
}}
.tnode .kind-badge {{
  font-size: 10px;
  padding: 0 5px;
  border-radius: 3px;
  margin-right: 6px;
  flex-shrink: 0;
  line-height: 16px;
}}
.kb-module {{ background: #1a3a5c; color: #58a6ff; }}
.kb-func   {{ background: #2a1a4a; color: #d2a8ff; }}
.kb-op     {{ background: #1a3a1a; color: #7ee787; }}
.kb-block  {{ background: #3a2a0a; color: #e3b341; }}
.kb-anchor {{ background: #3a1a0a; color: #ffa657; }}
.kb-pass   {{ background: #1a2a3a; color: #79c0ff; }}
.tnode .tlabel {{ overflow: hidden; text-overflow: ellipsis; font-size: 12px; }}
.dialect-arith  {{ color: #7ee787; }}
.dialect-func   {{ color: #d2a8ff; }}
.dialect-affine {{ color: #79c0ff; }}
.dialect-scf    {{ color: #ffa657; }}
.dialect-linalg {{ color: #ff7b72; }}
.dialect-memref {{ color: #e3b341; }}
.dialect-llvm   {{ color: #ff7b72; }}
/* Content panels */
#content {{ flex: 1; overflow: hidden; position: relative; }}
.panel {{ position: absolute; inset: 0; overflow: auto; padding: 16px; display: none; }}
.panel.active {{ display: block; }}
/* CFG controls */
#cfg-controls {{
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  align-items: center;
}}
#cfg-controls select {{
  background: #21262d;
  border: 1px solid #30363d;
  color: #c9d1d9;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
}}
/* Stats */
.stat-row {{
  display: flex;
  align-items: center;
  margin: 5px 0;
  gap: 10px;
}}
.stat-name {{
  width: 130px;
  color: #8b949e;
  font-size: 12px;
  text-align: right;
  flex-shrink: 0;
}}
.stat-bar-wrap {{
  flex: 1;
  background: #21262d;
  border-radius: 3px;
  height: 16px;
  overflow: hidden;
}}
.stat-bar-fill {{
  height: 100%;
  background: linear-gradient(90deg, #1f6feb, #388bfd);
  border-radius: 3px;
  transition: width 0.3s;
}}
.stat-count {{
  color: #8b949e;
  font-size: 11px;
  width: 40px;
  flex-shrink: 0;
}}
/* D3 tree */
#tree-svg {{ width: 100%; }}
.d3-node circle {{ stroke: #30363d; stroke-width: 1.5; }}
.d3-node text {{ font-size: 11px; fill: #c9d1d9; }}
.d3-link {{ fill: none; stroke: #30363d; stroke-width: 1.5; }}
/* Empty states */
.empty {{ color: #8b949e; font-size: 13px; padding: 32px; text-align: center; }}
/* Graph container */
#cfg-graph svg {{
  max-width: 100%;
  height: auto;
}}
</style>
</head>
<body>
<div id="hdr">
  <span class="logo">ir-explorer</span>
  <span class="sep">/</span>
  <span class="fname">{FILENAME}</span>
  <span class="badge">{IR_TYPE}</span>
  <span class="spacer"></span>
  <button class="btn" onclick="exportJSON()">⬇ JSON</button>
  <button class="btn" onclick="exportDOT()">⬇ DOT</button>
</div>
<div id="tabs">
  <div class="tab active" onclick="showTab('ir-tree')">🌲 IR Tree</div>
  <div class="tab" onclick="showTab('cfg')">⬡ CFG</div>
  <div class="tab" onclick="showTab('pipeline')">▶ Pipeline</div>
  <div class="tab" onclick="showTab('stats')">◉ Statistics</div>
</div>
<div id="body">
  <div id="sidebar">
    <div id="sidebar-title">Structure</div>
    <div id="sidebar-tree"></div>
  </div>
  <div id="content">
    <div id="panel-ir-tree" class="panel active">
      <svg id="tree-svg"></svg>
    </div>
    <div id="panel-cfg" class="panel">
      <div id="cfg-controls">
        <label style="color:#8b949e;font-size:12px">Function:</label>
        <select id="func-select" onchange="renderCFG()"></select>
      </div>
      <div id="cfg-graph"><div class="empty">Select a function above to view its CFG.</div></div>
    </div>
    <div id="panel-pipeline" class="panel">
      <div id="pipeline-container"></div>
    </div>
    <div id="panel-stats" class="panel">
      <div id="stats-container"></div>
    </div>
  </div>
</div>

<script>
// ===== Embedded data =====
const IR_DATA = {DATA_JSON};
const PIPELINE_DATA = {PIPELINE_JSON};
const CFG_DOTS = {DOTS_JSON};

// ===== Tab switching =====
function showTab(name) {{
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById('panel-' + name).classList.add('active');
  const idx = ['ir-tree','cfg','pipeline','stats'].indexOf(name);
  document.querySelectorAll('.tab')[idx].classList.add('active');
  if (name === 'cfg') renderCFGPanel();
  if (name === 'pipeline') renderPipelinePanel();
  if (name === 'stats') renderStatsPanel();
  if (name === 'ir-tree') renderIRTreePanel();
}}

// ===== Sidebar tree =====
function buildSidebar(node, container, depth) {{
  const hasChildren = node.children && node.children.length > 0;
  const div = document.createElement('div');
  div.className = 'tnode';
  div.style.paddingLeft = (depth * 14 + 8) + 'px';

  const arrow = document.createElement('span');
  arrow.className = 'arrow';
  arrow.textContent = hasChildren ? '▶' : ' ';
  div.appendChild(arrow);

  const badge = document.createElement('span');
  badge.className = 'kind-badge kb-' + node.kind;
  badge.textContent = node.kind;
  div.appendChild(badge);

  const lbl = document.createElement('span');
  lbl.className = 'tlabel' + (node.dialect ? ' dialect-' + node.dialect : '');
  lbl.textContent = node.label || '';
  if (node.line) lbl.title = 'Line ' + node.line;
  div.appendChild(lbl);

  container.appendChild(div);

  if (hasChildren) {{
    const childWrap = document.createElement('div');
    childWrap.style.display = 'none';
    div.addEventListener('click', function(e) {{
      e.stopPropagation();
      const open = childWrap.style.display !== 'none';
      childWrap.style.display = open ? 'none' : 'block';
      arrow.textContent = open ? '▶' : '▼';
    }});
    for (const child of node.children) {{
      buildSidebar(child, childWrap, depth + 1);
    }}
    container.appendChild(childWrap);
  }}
}}

// ===== D3 IR Tree (main panel) =====
function renderIRTreePanel() {{
  const tree = IR_DATA.tree || PIPELINE_DATA.tree;
  if (!tree || !tree.children) {{
    document.getElementById('tree-svg').innerHTML = '<text x="20" y="40" fill="#8b949e">No tree data.</text>';
    return;
  }}
  const svgEl = document.getElementById('tree-svg');
  svgEl.innerHTML = '';

  const panel = document.getElementById('panel-ir-tree');
  const W = panel.clientWidth - 32;
  const H = Math.max(600, panel.clientHeight - 32);

  const svg = d3.select('#tree-svg')
    .attr('width', W)
    .attr('height', H);
  const g = svg.append('g').attr('transform', 'translate(120,20)');

  const hier = d3.hierarchy(tree, d => (d.children && d.children.length ? d.children : null));
  const treeLayout = d3.tree().size([H - 40, W - 260]);
  treeLayout(hier);

  // Drag/pan
  svg.call(d3.zoom().on('zoom', e => g.attr('transform', e.transform)));

  // Links
  g.selectAll('.d3-link')
    .data(hier.links())
    .join('path')
    .attr('class', 'd3-link')
    .attr('d', d3.linkHorizontal().x(d => d.y).y(d => d.x));

  // Node groups
  const nodeColor = {{
    module: '#58a6ff', func: '#d2a8ff', op: '#7ee787',
    block: '#e3b341', anchor: '#ffa657', pass: '#79c0ff', root: '#8b949e'
  }};
  const node = g.selectAll('.d3-node')
    .data(hier.descendants())
    .join('g')
    .attr('class', 'd3-node')
    .attr('transform', d => `translate(${{d.y}},${{d.x}})`);

  node.append('circle')
    .attr('r', 5)
    .attr('fill', d => nodeColor[d.data.kind] || '#8b949e')
    .attr('stroke', '#0d1117')
    .attr('stroke-width', 1.5);

  node.append('text')
    .attr('dy', '0.31em')
    .attr('x', d => d.children ? -8 : 8)
    .attr('text-anchor', d => d.children ? 'end' : 'start')
    .attr('fill', '#c9d1d9')
    .attr('font-size', '11px')
    .text(d => {{
      const lbl = d.data.label || '';
      return lbl.length > 22 ? lbl.slice(0, 19) + '...' : lbl;
    }});
}}

// ===== CFG Panel =====
function renderCFGPanel() {{
  const sel = document.getElementById('func-select');
  sel.innerHTML = '';
  const funcs = Object.keys(IR_DATA.cfgs || {{}});
  if (funcs.length === 0) {{
    document.getElementById('cfg-graph').innerHTML = '<div class="empty">No CFG data found. Load an MLIR/LLVM IR file with functions.</div>';
    return;
  }}
  for (const f of funcs) {{
    const opt = document.createElement('option');
    opt.value = f;
    opt.textContent = f;
    sel.appendChild(opt);
  }}
  renderCFG();
}}

function renderCFG() {{
  const sel = document.getElementById('func-select');
  const fname = sel.value;
  const dot = CFG_DOTS[fname];
  if (!dot) {{
    document.getElementById('cfg-graph').innerHTML = '<div class="empty">No CFG for ' + fname + '</div>';
    return;
  }}
  const container = document.getElementById('cfg-graph');
  container.innerHTML = '<div class="empty">Rendering CFG…</div>';
  if (typeof Viz === 'undefined') {{
    container.innerHTML = '<div class="empty">Viz.js not loaded (requires internet connection for CDN). Raw DOT:<br><pre style="text-align:left;color:#8b949e;font-size:11px;white-space:pre-wrap">' + dot + '</pre></div>';
    return;
  }}
  Viz.instance().then(viz => {{
    try {{
      const svgEl = viz.renderSVGElement(dot);
      svgEl.style.maxWidth = '100%';
      container.innerHTML = '';
      container.appendChild(svgEl);
    }} catch(e) {{
      container.innerHTML = '<div class="empty">CFG render error: ' + e.message + '</div>';
    }}
  }});
}}

// ===== Pipeline Panel =====
function renderPipelinePanel() {{
  const container = document.getElementById('pipeline-container');
  const data = (PIPELINE_DATA && PIPELINE_DATA.tree) ? PIPELINE_DATA : null;
  const irTree = IR_DATA.type === 'pipeline' ? IR_DATA : null;
  const treeData = data ? data.tree : (irTree ? irTree.tree : null);

  if (!treeData) {{
    container.innerHTML = '<div class="empty">No pipeline data. Run: irx pipeline "builtin.module(func.func(cse))"</div>';
    return;
  }}
  container.innerHTML = '';
  buildPipelineView(treeData, container, 0);
}}

function buildPipelineView(node, container, depth) {{
  const div = document.createElement('div');
  div.style.cssText = 'padding: 3px 0 3px ' + (depth * 20 + 8) + 'px; display:flex; align-items:center; gap:8px;';

  const badge = document.createElement('span');
  badge.className = 'kind-badge kb-' + node.kind;
  badge.textContent = node.kind === 'anchor' ? '⚓ ' + node.label : '▶ ' + node.label;
  div.appendChild(badge);

  if (node.options && Object.keys(node.options).length > 0) {{
    const opts = document.createElement('span');
    opts.style.cssText = 'font-size:11px;color:#8b949e';
    opts.textContent = '{{' + Object.entries(node.options).map(([k,v]) => k + '=' + v).join(', ') + '}}';
    div.appendChild(opts);
  }}

  container.appendChild(div);
  if (node.children) {{
    for (const child of node.children) {{
      buildPipelineView(child, container, depth + 1);
    }}
  }}
}}

// ===== Stats Panel =====
function renderStatsPanel() {{
  const container = document.getElementById('stats-container');
  container.innerHTML = '<h3 style="color:#c9d1d9;margin-bottom:16px">Dialect / Instruction Statistics</h3>';

  const stats = IR_DATA.stats || {{}};
  const entries = Object.entries(stats).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {{
    container.innerHTML += '<div class="empty">No statistics available.</div>';
    return;
  }}

  const max = entries[0][1];
  for (const [name, count] of entries) {{
    const row = document.createElement('div');
    row.className = 'stat-row';
    row.innerHTML = `
      <span class="stat-name">${{name}}</span>
      <div class="stat-bar-wrap">
        <div class="stat-bar-fill" style="width:${{Math.round(count / max * 100)}}%"></div>
      </div>
      <span class="stat-count">${{count}}</span>
    `;
    container.appendChild(row);
  }}
}}

// ===== Export functions =====
function exportJSON() {{
  const blob = new Blob([JSON.stringify(IR_DATA, null, 2)], {{type: 'application/json'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ir-data.json';
  a.click();
}}

function exportDOT() {{
  const dots = Object.entries(CFG_DOTS).map(([k, v]) => '// Function: ' + k + '\\n' + v).join('\\n\\n');
  const blob = new Blob([dots], {{type: 'text/plain'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'ir-cfg.dot';
  a.click();
}}

// ===== Init =====
document.addEventListener('DOMContentLoaded', function() {{
  // Build sidebar
  const sidebarTree = document.getElementById('sidebar-tree');
  const treeData = IR_DATA.tree || (PIPELINE_DATA && PIPELINE_DATA.tree);
  if (treeData) {{
    buildSidebar(treeData, sidebarTree, 0);
    // Auto-expand first level
    const firstArrow = sidebarTree.querySelector('.arrow');
    if (firstArrow) firstArrow.parentElement.click();
  }}
  // Initial render
  renderIRTreePanel();
}});
</script>
<script src="{D3_CDN}" crossorigin="anonymous"></script>
<script src="{VIZ_CDN}" crossorigin="anonymous"></script>
</body>
</html>"""
