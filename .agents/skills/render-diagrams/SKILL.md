---
name: render-diagrams
description: Add, change or regenerate the architecture diagrams in docs/images/ from docs/diagrams/render.py (Python + Graphviz). Use when a doc needs a new or updated diagram. Never hand-edit the SVGs.
---

# Render diagrams

Source: `docs/diagrams/render.py`. Output: `docs/images/<name>.svg`. Docs embed the SVGs with descriptive alt text.

## Setup
- Needs the Graphviz `dot` binary and the `graphviz` Python package. For example `conda install -c conda-forge graphviz python-graphviz`, or `apt install graphviz && pip install graphviz`.

## Change or add a diagram
1. Edit or add a function in `render.py` that returns a `graphviz.Digraph`, and register it in `DIAGRAMS`.
2. Use the helpers: `new_graph`, `node(..., kind=...)`, `style_cluster`, `kind_legend`.
3. **Colour = who does the work** (`KINDS`): `code`, `llm`, `human`, `data`, `source`, `consumer`. Keep it consistent with every other diagram, and include a legend.
4. Render: `python docs/diagrams/render.py --only <name> --png <scratch-dir>`.
5. **Look at the PNG preview before committing.** Check for overlapping edges, cut-off text, missing glyphs, and a stray or overly tall legend.
6. Embed it in the doc: `![<what the diagram shows, in one sentence>](images/<name>.svg)`. Add a row to the diagram table in `docs/README.md`.

## Layout tips
- Flows: `TB` with `rank=same` rows per stage reads better than very wide `LR` chains.
- Every cluster needs an explicit label (clusters inherit the graph title otherwise).
- Use `constraint="false"` for feedback edges so they don't distort the layout.
- Avoid unusual glyphs. See `.agents/memory/learnings.md` for which ones render.
