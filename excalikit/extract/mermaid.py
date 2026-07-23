"""Mermaid emission and validation.

We emit a deliberately tiny subset — `flowchart LR|TD`, quoted-label nodes,
plain `-->` edges — and validate with a strict parser for exactly that subset:
any line outside the grammar is a hard error. When @mermaid-js/parser is
installed (node), it runs as an additional external check. Either way the gate
is a parser, never an eyeball.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

_ID = r"[A-Za-z_][A-Za-z0-9_]*"
_NODE_DEF = re.compile(rf"^\s*{_ID}\[\"[^\"\[\]]+\"\]\s*$")
_EDGE = re.compile(rf"^\s*{_ID}\s*-->\s*{_ID}\s*$")
_HEADER = re.compile(r"^flowchart (LR|TD)$")


class MermaidError(Exception):
    pass


def _san(text, used):
    base = re.sub(r"[^A-Za-z0-9_]", "_", text)[:24] or "n"
    if base[0].isdigit():
        base = "n" + base
    name = base
    i = 1
    while name in used:
        i += 1
        name = f"{base}{i}"
    used.add(name)
    return name


def flowchart(nodes, edges, direction="LR"):
    """nodes: [(node_id, label)], edges: [(from_id, to_id)] -> mermaid text."""
    used = set()
    ids = {}
    lines = [f"flowchart {direction}"]
    for nid, label in nodes:
        ids[nid] = _san(label, used)
        safe = label.replace('"', "'").replace("[", "(").replace("]", ")")
        lines.append(f'    {ids[nid]}["{safe}"]')
    for a, b in edges:
        if a in ids and b in ids:
            lines.append(f"    {ids[a]} --> {ids[b]}")
    return "\n".join(lines)


def validate_subset(text):
    """Strict parse of the emitted subset. Raises MermaidError on anything
    outside the grammar, including edges naming undefined nodes."""
    lines = [l for l in text.split("\n") if l.strip()]
    if not lines or not _HEADER.match(lines[0]):
        raise MermaidError(f"bad header: {lines[0] if lines else '(empty)'}")
    defined = set()
    for line in lines[1:]:
        if _NODE_DEF.match(line):
            defined.add(line.split("[")[0].strip())
        elif _EDGE.match(line):
            a, b = [s.strip() for s in line.split("-->")]
            for name in (a, b):
                if name not in defined:
                    raise MermaidError(f"edge references undefined node {name!r}")
        else:
            raise MermaidError(f"line outside emitted grammar: {line.strip()!r}")
    return True


def validate_external(text):
    """Optional second opinion via @mermaid-js/parser, when installed."""
    if not shutil.which("node"):
        return None
    script = (
        "const p=require('@mermaid-js/parser');"
        "p.parse('flowchart', process.argv[1]).then(()=>console.log('ok'))"
        ".catch(e=>{console.error(String(e));process.exit(1)})"
    )
    try:
        proc = subprocess.run(["node", "-e", script, text],
                              capture_output=True, text=True, timeout=30)
    except Exception:
        return None
    if proc.returncode == 0:
        return True
    if "Cannot find module" in proc.stderr:
        return None  # not installed; subset validator remains the gate
    raise MermaidError(f"@mermaid-js/parser rejected: {proc.stderr.strip()[:200]}")


def validate(text):
    validate_subset(text)
    validate_external(text)
    return True
