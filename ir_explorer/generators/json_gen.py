"""JSON and DOT export for ir-explorer."""

import json
from typing import Dict, Any


def to_json(ir_data: Dict[str, Any], pretty: bool = True) -> str:
    """Export IRData as JSON string."""
    indent = 2 if pretty else None
    return json.dumps(ir_data, indent=indent)


def to_dot(ir_data: Dict[str, Any]) -> str:
    """Export all CFGs as Graphviz DOT format."""
    cfgs = ir_data.get("cfgs", {})
    if not cfgs:
        return "// No CFGs found in IR data\ndigraph empty {}"

    parts = []
    for func_name, cfg in cfgs.items():
        safe = func_name.replace("@", "func_").replace(".", "_").replace("$", "_")
        lines = [
            'digraph "{}" {{'.format(safe),
            "  rankdir=TB;",
            '  node [shape=box, style=filled, fillcolor="#f0f0f0"];',
        ]
        for block in cfg.get("blocks", []):
            bid = block["id"].replace("$", "_").replace("-", "_")
            label = block["label"].replace('"', '\\"')
            lines.append('  {} [label="{}"];'.format(bid, label))

        seen = set()
        for edge in cfg.get("edges", []):
            src = edge["source"].replace("$", "_").replace("-", "_")
            tgt = edge["target"].replace("$", "_").replace("-", "_")
            key = (src, tgt)
            if key not in seen:
                seen.add(key)
                lines.append("  {} -> {};".format(src, tgt))
        lines.append("}")
        parts.append("\n".join(lines))

    return "\n\n".join(parts)
