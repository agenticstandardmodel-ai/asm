"""Graphviz DOT export for a :class:`~asm.graph.StructuralGraph`.

Colors follow the paper's legend (Figure 1): cognition (orange/brown),
retention (green), state (purple), operation (magenta/red), infrastructure
(blue). Gated nodes get a lock glyph in the label; contained nodes get a
dashed box via a cluster subgraph.
"""

from __future__ import annotations

GROUP_COLOR = {
    "G_c": "#B5501C", "E_c": "#B5501C", "P_c": "#B5501C",  # cognition
    "S_s": "#178A63", "W_m": "#178A63", "E_m": "#178A63",
    "S_m": "#178A63", "P_m": "#178A63",  # retention
    "E_s": "#5F55C4", "W_s": "#5F55C4", "C_p": "#5F55C4",  # state
    "R_t": "#B23A63", "W_t": "#B23A63", "L_t": "#B23A63",
    "C_t": "#B23A63", "A_s": "#B23A63",  # operation / direction
    "C_e": "#2A6FB0", "F_s": "#2A6FB0", "D_b": "#2A6FB0", "E_x": "#2A6FB0",  # infra
}

EDGE_STYLE = {
    "bond": {"style": "solid", "color": "#555555"},
    "input": {"style": "dashed", "color": "#B8860B"},
    "delegates": {"style": "dashed", "color": "#B8860B", "penwidth": "1.6"},
}


def _label(data: dict) -> str:
    symbol = data.get("symbol", data.get("label", "?"))
    if data.get("kind") == "coupling":
        label = f"{symbol}+{data.get('substrate', '')}"
    else:
        label = symbol
    tags = [data.get("motifs", {}).get(key) for key in ("propagation", "gating", "reversibility")]
    tags = [tag for tag in tags if tag is not None]
    if data.get("gated") and "gated" not in tags:
        tags.append("gated")
    if tags:
        label += "\\n[" + ", ".join(tags) + "]"
    return label


def render_dot(sg) -> str:
    g = sg.g
    lines = ["digraph structural_identity {", '  rankdir=LR;', '  node [fontname="Helvetica"];']

    # group nodes by composite as clusters
    composites: dict[str, list[str]] = {}
    for n, d in g.nodes(data=True):
        composites.setdefault(d.get("composite", "boundary"), []).append(n)

    for cname, node_ids in composites.items():
        lines.append(f'  subgraph "cluster_{cname}" {{')
        lines.append(f'    label="{cname}"; style=dashed; color="#999999";')
        for n in node_ids:
            d = g.nodes[n]
            if d.get("kind") == "boundary":
                lines.append(
                    f'    "{n}" [shape=cds, style=filled, fillcolor="#B8860B22", color="#B8860B", label="{_label(d)}"];'
                )
                continue
            color = GROUP_COLOR.get(d.get("symbol", ""), "#999999")
            shape = "box" if d.get("kind") == "coupling" else "ellipse"
            peripheries = 2 if d.get("contained_in") else 1
            lines.append(
                f'    "{n}" [shape={shape}, style=filled, fillcolor="{color}22", '
                f'color="{color}", peripheries={peripheries}, label="{_label(d)}"];'
            )
        lines.append("  }")

    for u, v, d in g.edges(data=True):
        style = EDGE_STYLE.get(d.get("kind"), {"style": "solid", "color": "#333333"})
        attrs = ", ".join(f'{k}="{val}"' for k, val in style.items())
        label = d.get("label", "")
        label_attr = f', label="{label}"' if label else ""
        lines.append(f'  "{u}" -> "{v}" [{attrs}{label_attr}];')

    lines.append("}")
    return "\n".join(lines)
