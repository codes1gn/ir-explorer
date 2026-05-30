"""
irx CLI — LLVM/MLIR IR + Pass + Pipeline Visualizer

Usage:
    irx view <file>              Generate and open HTML visualization
    irx pipeline "<string>"      Visualize a pass pipeline string
    irx export <file>            Export to JSON or DOT format
    irx info <file>              Print IR statistics to terminal
    irx serve [dir]              Start local web server for browsing IR files
"""

import argparse
import os
import sys
import json
import webbrowser
import tempfile
from typing import Optional


def _choose_parser(path: str):
    """Select the right parser based on file extension."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".ll", ".bc"):
        from ir_explorer.parsers.llvm_parser import parse_llvm_file
        return parse_llvm_file
    else:
        # Default to MLIR for .mlir and unknown extensions
        from ir_explorer.parsers.mlir_parser import parse_mlir_file
        return parse_mlir_file


def cmd_view(args) -> int:
    """Generate and open an HTML visualization of an IR file."""
    if not os.path.isfile(args.file):
        print("irx: error: file not found: {}".format(args.file), file=sys.stderr)
        return 1

    parser_fn = _choose_parser(args.file)
    try:
        ir_data = parser_fn(args.file)
    except Exception as e:
        print("irx: error parsing {}: {}".format(args.file, e), file=sys.stderr)
        return 1

    from ir_explorer.generators.html_gen import generate_html
    html = generate_html(ir_data, filename=args.file)

    # Determine output path
    if args.output:
        out_path = args.output
    else:
        stem = os.path.splitext(os.path.basename(args.file))[0]
        out_path = "{}.html".format(stem)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    print("irx: wrote {}".format(out_path))

    if not args.no_open:
        abs_path = os.path.abspath(out_path)
        webbrowser.open("file://{}".format(abs_path))

    return 0


def cmd_pipeline(args) -> int:
    """Visualize an MLIR pass pipeline string."""
    pipeline_str = args.pipeline_string
    if not pipeline_str:
        print("irx: error: pipeline string required", file=sys.stderr)
        return 1

    from ir_explorer.parsers.pipeline_parser import parse_pipeline, pipeline_to_text
    pipeline_data = parse_pipeline(pipeline_str)

    if args.text:
        # Print as text tree
        print(pipeline_to_text(pipeline_data["tree"]))
        return 0

    from ir_explorer.generators.html_gen import generate_pipeline_html
    html = generate_pipeline_html(pipeline_data, pipeline_str=pipeline_str)

    out_path = args.output or "pipeline.html"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    print("irx: wrote {}".format(out_path))

    if not args.no_open:
        abs_path = os.path.abspath(out_path)
        webbrowser.open("file://{}".format(abs_path))

    return 0


def cmd_export(args) -> int:
    """Export IR data to JSON or DOT format."""
    if not os.path.isfile(args.file):
        print("irx: error: file not found: {}".format(args.file), file=sys.stderr)
        return 1

    parser_fn = _choose_parser(args.file)
    try:
        ir_data = parser_fn(args.file)
    except Exception as e:
        print("irx: error parsing {}: {}".format(args.file, e), file=sys.stderr)
        return 1

    fmt = (args.format or "json").lower()
    stem = os.path.splitext(os.path.basename(args.file))[0]

    if fmt == "json":
        from ir_explorer.generators.json_gen import to_json
        content = to_json(ir_data, pretty=True)
        default_out = "{}.json".format(stem)
    elif fmt == "dot":
        from ir_explorer.generators.json_gen import to_dot
        content = to_dot(ir_data)
        default_out = "{}.dot".format(stem)
    else:
        print("irx: error: unknown format '{}'. Use json or dot.".format(fmt), file=sys.stderr)
        return 1

    out_path = args.output or default_out

    if out_path == "-":
        print(content)
    else:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        print("irx: wrote {}".format(out_path))

    return 0


def cmd_info(args) -> int:
    """Print IR statistics to the terminal."""
    if not os.path.isfile(args.file):
        print("irx: error: file not found: {}".format(args.file), file=sys.stderr)
        return 1

    parser_fn = _choose_parser(args.file)
    try:
        ir_data = parser_fn(args.file)
    except Exception as e:
        print("irx: error parsing {}: {}".format(args.file, e), file=sys.stderr)
        return 1

    print("=" * 50)
    print("ir-explorer info: {}".format(os.path.basename(args.file)))
    print("=" * 50)
    print("IR type:    {}".format(ir_data.get("type", "unknown").upper()))
    print("Functions:  {}".format(len(ir_data.get("cfgs", {}))))

    stats = ir_data.get("stats", {})
    total_ops = sum(stats.values())
    print("Total ops:  {}".format(total_ops))
    print()

    if stats:
        print("Dialect breakdown:")
        max_count = max(stats.values()) if stats else 1
        for dialect, count in sorted(stats.items(), key=lambda x: -x[1]):
            bar_len = int(count / max_count * 30)
            bar = "█" * bar_len + "░" * (30 - bar_len)
            pct = count / total_ops * 100 if total_ops else 0
            print("  {:15s} {} {:4d} ({:.1f}%)".format(dialect, bar, count, pct))
    print()

    cfgs = ir_data.get("cfgs", {})
    if cfgs:
        print("CFG summary:")
        for fname, cfg in cfgs.items():
            nblocks = len(cfg.get("blocks", []))
            nedges = len(cfg.get("edges", []))
            print("  {:30s} {:3d} blocks, {:3d} edges".format(fname, nblocks, nedges))

    return 0


def cmd_serve(args) -> int:
    """Start a local HTTP server for browsing IR files."""
    import http.server
    import threading
    import socket

    directory = args.directory or "."
    port = args.port or 8547

    if not os.path.isdir(directory):
        print("irx: error: directory not found: {}".format(directory), file=sys.stderr)
        return 1

    # Generate an index page
    index_html = _generate_serve_index(directory)
    index_path = os.path.join(directory, "_irx_index.html")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(index_html)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=directory, **kw)

        def log_message(self, fmt, *a):
            pass  # Suppress default logging

    try:
        server = http.server.HTTPServer(("localhost", port), Handler)
    except OSError:
        print("irx: error: port {} in use. Use --port to specify another.".format(port))
        return 1

    url = "http://localhost:{}/".format(port)
    print("irx serve: {} → {}".format(directory, url))
    print("irx serve: press Ctrl+C to stop")

    if not args.no_open:
        webbrowser.open(url + "_irx_index.html")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nirx serve: stopped.")
    finally:
        if os.path.exists(index_path):
            os.remove(index_path)

    return 0


def _generate_serve_index(directory: str) -> str:
    """Generate an HTML index page listing IR files."""
    files = []
    for entry in sorted(os.listdir(directory)):
        if entry.endswith((".mlir", ".ll", ".mlirbc")):
            files.append(entry)

    file_items = ""
    for f in files:
        ext = os.path.splitext(f)[1]
        badge = "MLIR" if ext == ".mlir" else "LLVM"
        color = "#1f6feb" if ext == ".mlir" else "#ff7b72"
        file_items += """
        <div class="file-item">
          <span class="ext-badge" style="background:{}">{}</span>
          <a href="/{}" target="_blank">{}</a>
        </div>""".format(color, badge, f, f)

    if not file_items:
        file_items = '<div style="color:#8b949e;padding:16px">No .mlir or .ll files found in this directory.</div>'

    return """<!DOCTYPE html>
<html><head><title>ir-explorer serve</title>
<style>
body {{ background:#0d1117; color:#c9d1d9; font:14px/1.6 monospace; padding:32px; }}
h1 {{ color:#58a6ff; margin-bottom:8px; }}
.subtitle {{ color:#8b949e; margin-bottom:32px; }}
.file-item {{ display:flex; align-items:center; gap:12px; padding:8px 0; border-bottom:1px solid #21262d; }}
.ext-badge {{ padding:2px 8px; border-radius:4px; color:#fff; font-size:11px; }}
a {{ color:#c9d1d9; text-decoration:none; }}
a:hover {{ color:#58a6ff; }}
</style></head><body>
<h1>ir-explorer</h1>
<div class="subtitle">Serving: {}</div>
{}
</body></html>""".format(directory, file_items)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="irx",
        description="ir-explorer: LLVM/MLIR IR + Pass + Pipeline Visualizer",
    )
    parser.add_argument("--version", action="version", version="ir-explorer 1.0.0")

    subparsers = parser.add_subparsers(dest="command", metavar="<command>")

    # view
    p_view = subparsers.add_parser("view", help="Generate HTML visualization of an IR file")
    p_view.add_argument("file", help="MLIR (.mlir) or LLVM IR (.ll) file")
    p_view.add_argument("-o", "--output", help="Output HTML file path")
    p_view.add_argument("--no-open", action="store_true", help="Don't open browser")

    # pipeline
    p_pipe = subparsers.add_parser("pipeline", help="Visualize an MLIR pass pipeline string")
    p_pipe.add_argument("pipeline_string", help='Pipeline string, e.g. "builtin.module(cse)"')
    p_pipe.add_argument("-o", "--output", help="Output HTML file path")
    p_pipe.add_argument("--no-open", action="store_true", help="Don't open browser")
    p_pipe.add_argument("--text", action="store_true", help="Print as text tree instead of HTML")

    # export
    p_exp = subparsers.add_parser("export", help="Export IR data to JSON or DOT format")
    p_exp.add_argument("file", help="MLIR or LLVM IR file")
    p_exp.add_argument("-f", "--format", choices=["json", "dot"], default="json",
                       help="Export format (default: json)")
    p_exp.add_argument("-o", "--output", help='Output file path, or "-" for stdout')

    # info
    p_info = subparsers.add_parser("info", help="Print IR statistics to terminal")
    p_info.add_argument("file", help="MLIR or LLVM IR file")

    # serve
    p_serve = subparsers.add_parser("serve", help="Start local web server for browsing IR files")
    p_serve.add_argument("directory", nargs="?", default=".",
                         help="Directory to serve (default: current directory)")
    p_serve.add_argument("-p", "--port", type=int, default=8547, help="Port (default: 8547)")
    p_serve.add_argument("--no-open", action="store_true", help="Don't open browser")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return 0

    dispatch = {
        "view": cmd_view,
        "pipeline": cmd_pipeline,
        "export": cmd_export,
        "info": cmd_info,
        "serve": cmd_serve,
    }

    handler = dispatch.get(args.command)
    if handler:
        sys.exit(handler(args))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
