"""Mermaid flowchart export — convenient for embedding in Markdown/README."""

from __future__ import annotations

import re


def _safe_id(n: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", n)


def render_mermaid(sg) -> str:
    g = sg.g
    lines = ["flowchart LR"]

    composites: dict[str, list[str]] = {}
    for n, d in g.nodes(data=True):
        composites.setdefault(d.get("composite", "boundary"), []).append(n)

    for cname, node_ids in composites.items():
        lines.append(f'  subgraph {_safe_id(cname)} ["{cname}"]')
        for n in node_ids:
            d = g.nodes[n]
            if d.get("kind") == "boundary":
                label = d.get("label", n)
                lines.append(f'    {_safe_id(n)}(["{label}"])')
                continue
            symbol = d.get("symbol", n)
            if d.get("kind") == "coupling":
                label = f"{symbol}+{d.get('substrate', '')}"
                shape_open, shape_close = "[", "]"
            else:
                label = symbol
                shape_open, shape_close = "((", "))"
            tags = [d.get("motifs", {}).get(key) for key in ("propagation", "gating", "reversibility")]
            tags = [tag for tag in tags if tag is not None]
            if d.get("gated") and "gated" not in tags:
                tags.append("gated")
            if tags:
                label += " [" + ", ".join(tags) + "]"
            lines.append(f'    {_safe_id(n)}{shape_open}"{label}"{shape_close}')
        lines.append("  end")

    for u, v, d in g.edges(data=True):
        kind = d.get("kind")
        if kind == "bond":
            arrow = "---"
        elif kind == "delegates":
            arrow = "-.A2.->"
        elif kind == "input":
            arrow = "-.->"
        else:
            arrow = "-->"
        lines.append(f"  {_safe_id(u)} {arrow} {_safe_id(v)}")

    return "\n".join(lines)
