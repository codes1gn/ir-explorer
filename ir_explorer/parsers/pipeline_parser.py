"""
MLIR pass pipeline string parser.

Parses the MLIR --pass-pipeline syntax:
    builtin.module(func.func(canonicalize,cse{top-down=true}),convert-arith-to-llvm)

Grammar:
    pipeline    := element (',' element)*
    element     := pass | nested
    pass        := pass_name ['{' options '}']
    nested      := op_name '(' pipeline ')'
    pass_name   := word that may contain hyphens (convert-arith-to-llvm)
    op_name     := word that contains dots (builtin.module, func.func, any)
    options     := key ['=' value] (',' key ['=' value])*

Returns a tree structure compatible with the HTML generator.
"""

import re
from typing import Dict, List, Optional, Any, Tuple


def parse_pipeline(pipeline_str: str) -> Dict[str, Any]:
    """
    Parse an MLIR pass pipeline string into a tree structure.

    Args:
        pipeline_str: Pipeline string, e.g. "builtin.module(func.func(cse,canonicalize))"
                      May or may not be wrapped in outer op anchor.

    Returns:
        dict with type="pipeline", tree=pipeline_node
    """
    pipeline_str = pipeline_str.strip()

    # If wrapped in outer op(...), parse as-is
    # If it's a flat list of passes, wrap in synthetic root
    counter = [0]

    def new_id():
        counter[0] += 1
        return "p_{}".format(counter[0])

    parser = _PipelineParser(pipeline_str, new_id)
    tree = parser.parse()

    return {
        "type": "pipeline",
        "tree": tree,
    }


class _PipelineParser:
    """Recursive descent parser for MLIR pipeline strings."""

    def __init__(self, text: str, new_id):
        self.text = text
        self.pos = 0
        self.new_id = new_id

    def parse(self) -> Dict[str, Any]:
        """Parse the full pipeline string."""
        elements = self._parse_pipeline()

        # If single element and it's a nested anchor, return it as root
        if len(elements) == 1:
            return elements[0]

        # Otherwise wrap in synthetic root
        return {
            "id": self.new_id(),
            "kind": "root",
            "label": "(pipeline)",
            "options": {},
            "children": elements,
        }

    def _parse_pipeline(self) -> List[Dict[str, Any]]:
        """Parse a comma-separated list of pipeline elements."""
        elements = []
        while self.pos < len(self.text):
            self._skip_ws()
            if self.pos >= len(self.text):
                break
            ch = self.text[self.pos]
            if ch in ")}":
                break
            element = self._parse_element()
            if element:
                elements.append(element)
            self._skip_ws()
            if self.pos < len(self.text) and self.text[self.pos] == ",":
                self.pos += 1  # consume comma
        return elements

    def _parse_element(self) -> Optional[Dict[str, Any]]:
        """Parse a single pipeline element (pass or nested anchor)."""
        self._skip_ws()
        if self.pos >= len(self.text):
            return None

        # Read the name (pass name or op anchor)
        name = self._read_name()
        if not name:
            return None

        self._skip_ws()

        # Nested anchor: op_name(pipeline)
        if self.pos < len(self.text) and self.text[self.pos] == "(":
            self.pos += 1  # consume '('
            children = self._parse_pipeline()
            if self.pos < len(self.text) and self.text[self.pos] == ")":
                self.pos += 1  # consume ')'
            return {
                "id": self.new_id(),
                "kind": "anchor",
                "label": name,
                "options": {},
                "children": children,
            }

        # Pass with options: pass_name{key=val,...}
        options = {}
        if self.pos < len(self.text) and self.text[self.pos] == "{":
            self.pos += 1  # consume '{'
            options = self._parse_options()
            if self.pos < len(self.text) and self.text[self.pos] == "}":
                self.pos += 1  # consume '}'

        return {
            "id": self.new_id(),
            "kind": "pass",
            "label": name,
            "options": options,
            "children": [],
        }

    def _read_name(self) -> str:
        """Read a pass/op name (letters, digits, hyphens, dots, underscores)."""
        start = self.pos
        while self.pos < len(self.text):
            ch = self.text[self.pos]
            if ch.isalnum() or ch in "-_.":
                self.pos += 1
            else:
                break
        return self.text[start:self.pos]

    def _parse_options(self) -> Dict[str, str]:
        """Parse key=value pairs inside {} option block."""
        options = {}
        while self.pos < len(self.text) and self.text[self.pos] != "}":
            self._skip_ws()
            key = self._read_name()
            if not key:
                self.pos += 1
                continue
            self._skip_ws()
            if self.pos < len(self.text) and self.text[self.pos] == "=":
                self.pos += 1
                value = self._read_option_value()
                options[key] = value
            else:
                options[key] = "true"
            self._skip_ws()
            if self.pos < len(self.text) and self.text[self.pos] == ",":
                self.pos += 1
        return options

    def _read_option_value(self) -> str:
        """Read an option value (until comma, space, or closing brace)."""
        start = self.pos
        while self.pos < len(self.text):
            ch = self.text[self.pos]
            if ch in ",}":
                break
            self.pos += 1
        return self.text[start:self.pos].strip()

    def _skip_ws(self) -> None:
        """Skip whitespace."""
        while self.pos < len(self.text) and self.text[self.pos] in " \t\n\r":
            self.pos += 1


def pipeline_to_text(node: Dict[str, Any], indent: int = 0) -> str:
    """Convert pipeline tree back to readable text (for terminal output)."""
    prefix = "  " * indent
    kind = node.get("kind", "pass")
    label = node.get("label", "?")
    options = node.get("options", {})
    children = node.get("children", [])

    opts_str = ""
    if options:
        opts_str = " {" + ", ".join("{}={}".format(k, v) for k, v in options.items()) + "}"

    if kind == "anchor":
        lines = ["{}[anchor] {}".format(prefix, label)]
        for child in children:
            lines.append(pipeline_to_text(child, indent + 1))
        return "\n".join(lines)
    else:
        return "{}[pass] {}{}".format(prefix, label, opts_str)
