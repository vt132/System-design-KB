#!/usr/bin/env python3
"""Render the architecture diagrams used in docs/ from code.

Usage:
    python docs/diagrams/render.py              # writes docs/images/*.svg
    python docs/diagrams/render.py --png DIR    # also writes PNG previews to DIR
    python docs/diagrams/render.py --only growth-loop

Requires the Graphviz `dot` binary and the `graphviz` Python package, e.g.
    conda install -c conda-forge graphviz python-graphviz
    (or: apt install graphviz && pip install graphviz)

Colour convention (shared by every diagram): the fill colour of a step shows
WHO does the work - deterministic code, an LLM call, or a human. This is the
core cost idea of the design, so it is kept consistent everywhere.
"""

from __future__ import annotations

import argparse
import os
import sys
from html import escape
from pathlib import Path

import graphviz

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE.parent / "images"

# Conda on Windows keeps dot.exe in <env>/Library/bin, which is only on PATH
# when the env is activated. Make the script work without activation too.
_conda_bin = Path(sys.prefix) / "Library" / "bin"
if (_conda_bin / "dot.exe").exists():
    os.environ["PATH"] = str(_conda_bin) + os.pathsep + os.environ.get("PATH", "")

FONT = "Arial"

# kind -> (fill, line, legend text)
KINDS = {
    "code": ("#E8F1FB", "#2F6DB5", "Deterministic code (no LLM, $0)"),
    "llm": ("#FFF1D6", "#C77700", "LLM call (Gemini, uses budget)"),
    "human": ("#FBE3EC", "#B0345F", "Human step"),
    "data": ("#E6F4EA", "#2E7D4F", "Data / stored artifact"),
    "source": ("#F3F3F3", "#7A7A7A", "External source"),
    "consumer": ("#EFE8FA", "#6A4BB0", "Consumer"),
}


# --------------------------------------------------------------------------- helpers


def _txt(s: str) -> str:
    return escape(s, quote=False)


def label(title: str, *lines: str) -> str:
    """HTML-like label: bold title plus smaller grey detail lines."""
    html = f"<B>{_txt(title)}</B>"
    for line in lines:
        html += f'<BR/><FONT POINT-SIZE="10" COLOR="#444444">{_txt(line)}</FONT>'
    return f"<{html}>"


def new_graph(name: str, title: str, subtitle: str = "", rankdir: str = "TB") -> graphviz.Digraph:
    g = graphviz.Digraph(name, format="svg")
    heading = f'<FONT POINT-SIZE="20"><B>{_txt(title)}</B></FONT>'
    if subtitle:
        heading += f'<BR/><FONT POINT-SIZE="12" COLOR="#555555">{_txt(subtitle)}</FONT>'
    g.attr(
        rankdir=rankdir,
        newrank="true",
        fontname=FONT,
        bgcolor="white",
        pad="0.35",
        nodesep="0.4",
        ranksep="0.55",
        labelloc="t",
        labeljust="l",
        label=f"<{heading}<BR/> >",
    )
    g.attr("node", fontname=FONT, fontsize="12", shape="box", style="rounded,filled",
           penwidth="1.4", margin="0.18,0.09")
    g.attr("edge", fontname=FONT, fontsize="10", color="#555555", fontcolor="#333333",
           arrowsize="0.7", penwidth="1.2")
    return g


def node(g, nid: str, title: str, *lines: str, kind: str = "code", shape: str = "box", **attrs) -> None:
    fill, line, _ = KINDS[kind]
    style = "rounded,filled" if shape == "box" else "filled"
    g.node(nid, label(title, *lines), shape=shape, style=style, fillcolor=fill, color=line, **attrs)


def style_cluster(c, title: str, subtitle: str = "", *, same_rank: bool = False) -> None:
    """Every cluster must set its own label (clusters inherit the graph title otherwise)."""
    text = f'<B>{_txt(title)}</B>'
    if subtitle:
        text += f'  <FONT POINT-SIZE="10" COLOR="#666666">{_txt(subtitle)}</FONT>'
    c.attr(label=f"<{text}>", labeljust="l", fontsize="13", style="rounded,dashed",
           color="#B5B5B5", bgcolor="#FCFCFC", margin="14")
    if same_rank:
        c.attr(rank="same")


def kind_legend(g, kinds: list[str], anchor: str | None = None) -> None:
    rows = ['<TR><TD COLSPAN="2" BORDER="0" ALIGN="LEFT"><B>Legend</B></TD></TR>']
    for k in kinds:
        fill, line, text = KINDS[k]
        rows.append(
            f'<TR><TD BGCOLOR="{fill}" COLOR="{line}" WIDTH="26" HEIGHT="14"> </TD>'
            f'<TD BORDER="0" ALIGN="LEFT">{_txt(text)}</TD></TR>'
        )
    html = ('<<TABLE BORDER="1" COLOR="#CCCCCC" CELLBORDER="1" CELLSPACING="5" CELLPADDING="3" '
            'STYLE="rounded">' + "".join(rows) + "</TABLE>>")
    g.node("legend", html, shape="plaintext", style="", fontsize="11")
    if anchor:
        g.edge(anchor, "legend", style="invis")


# --------------------------------------------------------------------------- diagrams


def architecture_overview() -> graphviz.Digraph:
    g = new_graph(
        "architecture-overview",
        "System overview",
        "Content flows top to bottom: sources → ingestion → kb/ → build → serving → consumers.",
    )

    with g.subgraph(name="cluster_sources") as c:
        style_cluster(c, "External sources", same_rank=True)
        node(c, "registries", "Registries & APIs", "CNCF landscape · Wikidata", "GitHub · awesome-lists", kind="source")
        node(c, "docs", "Vendor docs & changelogs", "releases · RSS · sitemaps", kind="source")
        node(c, "search", "Web search", "SaaS & regional discovery", kind="source")

    with g.subgraph(name="cluster_ingest") as c:
        style_cluster(c, "1 · Ingestion · kbingest", "scheduled on GitHub Actions", same_rank=True)
        node(c, "collect", "Harvest & watch", "new candidates", "change events")
        node(c, "queue", "Score & queue", "dedupe · importance", "budget ledger")
        node(c, "workers", "LLM workers", "triage · draft card", "update card", kind="llm")
        node(c, "validate", "Validate", "schema · vocab", "links · word budgets")
        node(c, "pr", "Pull request", "auto-merge or review", kind="human")

    node(g, "kb", "kb/ · Markdown in git", "source of truth", "opens as an Obsidian vault", kind="data", shape="cylinder")

    with g.subgraph(name="cluster_build") as c:
        style_cluster(c, "2 · Build · kbcore", "runs on every merge", same_rank=True)
        node(c, "build", "Validate & build", "fails on any error")
        node(c, "artifacts", "Build artifacts", "kb.sqlite (FTS5 · facets · graph)", "_index.md · llms.txt",
             kind="data", shape="note")

    with g.subgraph(name="cluster_serve") as c:
        style_cluster(c, "3 · Serving · kbserver", "read-only · stateless · no LLM", same_rank=True)
        node(c, "mcp", "MCP", "Streamable HTTP · stdio")
        node(c, "rest", "REST API", "OpenAPI")
        node(c, "static", "Static files", "Markdown · llms.txt")
        node(c, "log", "Demand log", "queries · misses · hits", kind="data", shape="cylinder")

    with g.subgraph(name="cluster_consumers") as c:
        style_cluster(c, "Consumers", same_rank=True)
        node(c, "agents", "AI agents", "local or remote", kind="consumer")
        node(c, "people", "People", "browser · Obsidian · git clone", kind="consumer")

    for s in ("registries", "docs", "search"):
        g.edge(s, "collect")
    g.edge("collect", "queue")
    g.edge("queue", "workers")
    g.edge("workers", "validate")
    g.edge("validate", "pr")
    g.edge("pr", "kb", label=" merge")
    g.edge("kb", "build")
    g.edge("build", "artifacts")
    for s in ("mcp", "rest", "static"):
        g.edge("artifacts", s)
    g.edge("mcp", "agents")
    g.edge("rest", "agents")
    g.edge("static", "agents")
    g.edge("static", "people")
    g.edge("mcp", "log", style="dashed", color="#6A4BB0")
    g.edge("rest", "log", style="dashed", color="#6A4BB0")
    g.edge("log", "queue", style="dashed", color="#6A4BB0", constraint="false",
           label=" misses & hot entries\n drive growth", fontcolor="#6A4BB0")

    kind_legend(g, ["source", "code", "llm", "human", "data", "consumer"])
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("legend")
        r.node("agents")
    return g


def knowledge_model() -> graphviz.Digraph:
    g = new_graph(
        "knowledge-model",
        "Knowledge model",
        "Each component has one home in the capability tree. Tags (concepts) and typed edges cut across it.",
        rankdir="TB",
    )
    g.attr(nodesep="0.3", ranksep="0.9")

    comp = dict(fillcolor="#EAF2FF", color="#3567B5", shape="box", style="rounded,filled")
    conc = dict(fillcolor="#E6F4EA", color="#2E7D4F", shape="ellipse", style="filled")

    edge_styles = {
        "tag": dict(color="#8A8A8A", style="solid"),
        "alternative": dict(color="#C77700", style="dashed", dir="both", constraint="false"),
        "requires": dict(color="#2F6DB5", style="bold"),
        "often-with": dict(color="#2E7D4F", style="dotted", penwidth="1.8"),
        "contrasts": dict(color="#B0345F", style="dashed", dir="both", constraint="false"),
    }

    with g.subgraph(name="cluster_components") as cc:
        style_cluster(cc, "Components", "tree = what it is (capability)")
        cats = {
            "messaging/stream-log": [("kafka", "kafka", "self_hosted · managed"),
                                     ("redpanda", "redpanda", "Kafka-API compatible")],
            "messaging/broker": [("rabbitmq", "rabbitmq", "self_hosted · managed")],
            "data/relational": [("postgres", "postgres", "self_hosted · managed")],
            "payment/gateway": [("stripe", "stripe", "saas · global"),
                                ("sepay", "sepay", "saas · regions: VN")],
        }
        for i, (cat, items) in enumerate(cats.items()):
            with cc.subgraph(name=f"cluster_cat{i}") as c:
                c.attr(label=f"<<I>{_txt(cat)}/</I>>", labeljust="l", fontsize="11", style="rounded",
                       color="#C9D6EA", bgcolor="#F6F9FE", margin="10")
                for nid, name, facet in items:
                    c.node(nid, label(name, facet), **comp)

    with g.subgraph(name="cluster_concepts") as cc:
        style_cluster(cc, "Concepts", "= the keyword / tag pool")
        groups = {
            "architecture-style": [("event-driven", "event-driven", "aliases: EDA, event-driven architecture"),
                                   ("request-response", "request-response", "")],
            "pattern": [("outbox", "outbox", ""), ("saga", "saga", ""), ("webhooks", "webhooks", "")],
            "distributed": [("idempotency", "idempotency", ""),
                            ("eventual-consistency", "eventual consistency", ""),
                            ("consensus", "consensus/raft", "")],
        }
        for i, (grp, items) in enumerate(groups.items()):
            with cc.subgraph(name=f"cluster_grp{i}") as c:
                c.attr(label=f"<<I>{_txt(grp)}/</I>>", labeljust="l", fontsize="11", style="rounded",
                       color="#CFE5D6", bgcolor="#F5FBF7", margin="10")
                for nid, name, sub in items:
                    c.node(nid, label(name, sub) if sub else label(name), **conc)

    tags = [("kafka", "event-driven"), ("kafka", "consensus"), ("redpanda", "event-driven"),
            ("redpanda", "consensus"), ("rabbitmq", "event-driven"), ("postgres", "outbox"),
            ("stripe", "idempotency"), ("stripe", "webhooks"), ("sepay", "webhooks")]
    for a, b in tags:
        g.edge(a, b, **edge_styles["tag"])
    for a, b in [("kafka", "redpanda"), ("kafka", "rabbitmq"), ("stripe", "sepay")]:
        g.edge(a, b, **edge_styles["alternative"])
    for b in ("idempotency", "eventual-consistency"):
        g.edge("event-driven", b, **edge_styles["requires"])
    for b in ("outbox", "saga"):
        g.edge("event-driven", b, **edge_styles["often-with"])
    g.edge("event-driven", "request-response", **edge_styles["contrasts"])

    # Pin the layout into three readable rows: components / architecture styles / other concepts.
    rows_layout = [
        ["kafka", "redpanda", "rabbitmq", "postgres", "stripe", "sepay"],
        ["event-driven", "request-response"],
        ["outbox", "saga", "webhooks", "idempotency", "eventual-consistency", "consensus"],
    ]
    for ids in rows_layout:
        with g.subgraph() as r:
            r.attr(rank="same")
            for nid in ids:
                r.node(nid)

    # Legend built from real edges so the line styles are shown exactly.
    # Each row is a short horizontal (same-rank) edge whose label sits on top of it.
    with g.subgraph(name="cluster_legend") as c:
        c.attr(label="<<B>Legend</B>>", labeljust="l", fontsize="12", style="rounded",
               color="#CCCCCC", bgcolor="white", margin="12")
        c.node("lg_comp", label("component", "one file, one home"), **comp)
        c.node("lg_conc", label("concept", "tag target, has aliases"), **conc)
        # Two legend entries per row, so the legend spans the same rows as the diagram.
        legend_rows = [
            [("tag", "tag: component → concept"), ("alternative", "alternative: choose X instead when…")],
            [("requires", "requires: concept → concept"), ("often-with", "often used with")],
            [("contrasts", "contrasts with")],
        ]
        dot = dict(shape="point", width="0.06", style="filled", color="#555555")
        with c.subgraph() as r:
            r.attr(rank="same")
            r.node("lg_comp")
            r.node("lg_conc")
        prev = "lg_comp"
        for ri, items in enumerate(legend_rows):
            with c.subgraph() as r:
                r.attr(rank="same")
                for ii, (key, text) in enumerate(items):
                    a, b = f"lg_{ri}_{ii}a", f"lg_{ri}_{ii}b"
                    r.node(a, "", **dot)
                    r.node(b, "", **dot)
                    st = {k: v for k, v in edge_styles[key].items() if k != "constraint"}
                    r.edge(a, b, label=f"  {_txt(text)}  ", fontsize="11", **st)
            c.edge(prev, f"lg_{ri}_0a", style="invis")
            prev = f"lg_{ri}_0a"
    return g


def entry_lifecycle() -> graphviz.Digraph:
    g = new_graph(
        "entry-lifecycle",
        "Entry lifecycle: depth levels",
        "Entries move up a level when they matter. Edge colour = who does the step.",
        rankdir="LR",
    )
    g.attr(ranksep="0.9")
    code_c, llm_c, human_c = KINDS["code"][1], KINDS["llm"][1], KINDS["human"][1]

    node(g, "candidate", "Candidate", "from registries, search,", "or the demand log", kind="source")
    node(g, "rejected", "Rejected / parked", "out of scope or", "below threshold", kind="source")
    node(g, "stub", "stub", "abstract · definition", "tags · official link", kind="data")
    node(g, "card", "card  (default)", "full decision card:", "fit · avoid · trade-offs", "gotchas · alternatives", kind="data")
    node(g, "curated", "curated", "card + field notes", "reviewed by a human", kind="data")

    g.edge("candidate", "stub", label=" LLM triage\n in scope + score ≥ threshold ", color=llm_c, fontcolor=llm_c)
    g.edge("candidate", "rejected", label=" score or triage says no ", color=code_c, fontcolor=code_c)
    g.edge("stub", "card", label=" promotion: importance × demand\n LLM drafts card from sources ",
           color=llm_c, fontcolor=llm_c)
    g.edge("card", "curated", label=" human review\n + field notes ", color=human_c, fontcolor=human_c)
    g.edge("card", "card", label=" watcher sees a change\n → LLM updates card ", color=llm_c, fontcolor=llm_c,
           headport="s", tailport="s")

    g.node("note", label("Note", "maintenance: inactive is a facet, set by code",
                         "when a repo is archived or idle 18 months.", "It does not change the level."),
           shape="note", style="filled", fillcolor="#FFFDF2", color="#BBBBBB")
    g.edge("curated", "note", style="invis")

    kind_legend(g, ["code", "llm", "human", "data", "source"])
    g.edge("rejected", "legend", style="invis")
    return g


def query_paths() -> graphviz.Digraph:
    g = new_graph(
        "query-paths",
        "How agents query the KB",
        "No LLM and no embeddings at query time: every tool is a lookup in kb.sqlite.",
        rankdir="LR",
    )
    g.attr(ranksep="0.8", nodesep="0.25")

    node(g, "agent", "AI agent", "via MCP or REST", kind="consumer")

    tools = [
        ("kb_tree", "browse the tree"),
        ("kb_tag", "resolve a keyword"),
        ("kb_search", "text + filters"),
        ("kb_get", "fetch an entry"),
        ("kb_compare", "facet table"),
        ("kb_match", "rank by constraints"),
        ("kb_related", "graph neighbours"),
    ]
    mechs = [
        ("m_tree", "Tree navigation", "generated _index.md"),
        ("m_tag", "Tag resolution", "exact alias → fuzzy → concept"),
        ("m_fts", "Full-text search", "SQLite FTS5 · BM25"),
        ("m_facet", "Facet filter & score", "allowed values only"),
        ("m_graph", "Graph traversal", "tags · relations · alternatives"),
        ("m_sect", "Section fetch", "whole entry or chosen sections"),
    ]
    tables = [
        ("t_entries", "entries"), ("t_aliases", "aliases"), ("t_fts", "entries_fts"),
        ("t_facets", "facets"), ("t_edges", "edges"), ("t_sections", "sections"),
    ]

    with g.subgraph(name="cluster_tools") as c:
        style_cluster(c, "Tools", "MCP / REST")
        for t, desc in tools:
            node(c, t, t, desc)
    with g.subgraph(name="cluster_mech") as c:
        style_cluster(c, "Mechanisms", "deterministic")
        for m, title, desc in mechs:
            node(c, m, title, desc)
    with g.subgraph(name="cluster_index") as c:
        style_cluster(c, "kb.sqlite", "built from kb/")
        for t, title in tables:
            node(c, t, title, kind="data", shape="cylinder")

    for t, _ in tools:
        g.edge("agent", t)
    tool_to_mech = [
        ("kb_tree", "m_tree"), ("kb_tag", "m_tag"), ("kb_tag", "m_graph"),
        ("kb_search", "m_fts"), ("kb_search", "m_facet"), ("kb_get", "m_sect"),
        ("kb_compare", "m_facet"), ("kb_match", "m_facet"), ("kb_related", "m_graph"),
    ]
    for a, b in tool_to_mech:
        g.edge(a, b)
    mech_to_table = [
        ("m_tree", "t_entries"), ("m_tag", "t_aliases"), ("m_fts", "t_fts"),
        ("m_facet", "t_facets"), ("m_graph", "t_edges"), ("m_sect", "t_sections"),
    ]
    for a, b in mech_to_table:
        g.edge(a, b)
    return g


def bootstrap_pipeline() -> graphviz.Digraph:
    g = new_graph(
        "bootstrap-pipeline",
        "Bootstrap: from zero to a useful KB",
        "Cheap structured sources produce many candidates; the LLM only sees what passes the score.",
    )
    g.attr(ranksep="0.6")

    with g.subgraph(name="cluster_p0") as c:
        style_cluster(c, "Phase 0 · Taxonomy seed", "once · the only manual step", same_rank=True)
        node(c, "p0_src", "Seed lists", "CNCF categories · pattern catalogs", "DDIA contents · public-apis", kind="source")
        node(c, "p0_llm", "LLM proposes", "categories · concepts · facets", kind="llm")
        node(c, "p0_human", "You review", "and freeze v1", kind="human")
        node(c, "p0_out", "taxonomy v1 + scope.md", "what goes where · what is in scope", kind="data", shape="note")

    with g.subgraph(name="cluster_p1") as c:
        style_cluster(c, "Phase 1 · Collect candidates", "$0 except grounded search")
        node(c, "p1_reg", "Registries & APIs", "CNCF · Wikidata · dbdb.io", "GitHub · awesome-selfhosted", kind="source")
        node(c, "p1_grid", "Region × capability grid", "{VN, Global} × {payment, SMS,", "eKYC, e-invoice, shipping …}")
        node(c, "p1_h", "Harvesters", "fetch · normalise")
        node(c, "p1_search", "Grounded search", "finds SaaS & regional services", kind="llm")
        with c.subgraph() as r:
            r.attr(rank="same")
            r.node("p1_reg")
            r.node("p1_grid")
        with c.subgraph() as r:
            r.attr(rank="same")
            r.node("p1_h")
            r.node("p1_search")

    with g.subgraph(name="cluster_p2") as c:
        style_cluster(c, "Phase 2 · Dedupe & score", "$0", same_rank=True)
        node(c, "p2_cand", "candidates table", "one row per canonical key", "(repo URL › Wikidata ID › domain)",
             kind="data", shape="cylinder")
        node(c, "p2_score", "Importance score", "stars · recency · source count", "age · maturity − penalties")

    with g.subgraph(name="cluster_p3") as c:
        style_cluster(c, "Phase 3 · Triage", "cents", same_rank=True)
        node(c, "p3_llm", "LLM triage", "in scope? category", "abstract · tags", kind="llm")
        node(c, "p3_out", "stubs", "~1–3k entries", kind="data", shape="note")

    with g.subgraph(name="cluster_p4") as c:
        style_cluster(c, "Phase 4 · Promote", "a few dollars", same_rank=True)
        node(c, "p4_q", "Quota", "top ~10 per category")
        node(c, "p4_llm", "LLM drafts cards", "from 3–5 curated sources", kind="llm")
        node(c, "p4_out", "cards", "~300 entries", kind="data", shape="note")
        node(c, "p4_pr", "Pull request", "merge into kb/", kind="human")

    g.edge("p0_src", "p0_llm")
    g.edge("p0_llm", "p0_human")
    g.edge("p0_human", "p0_out")
    g.edge("p0_out", "p1_h", style="invis")
    g.edge("p0_out", "p3_llm", style="dashed", color="#2E7D4F", fontcolor="#2E7D4F",
           label=" classify into", constraint="false")
    g.edge("p1_reg", "p1_h")
    g.edge("p1_grid", "p1_search")
    g.edge("p1_search", "p2_cand")
    g.edge("p1_h", "p2_cand")
    g.edge("p2_cand", "p2_score")
    g.edge("p2_score", "p3_llm", label=" above threshold")
    g.edge("p3_llm", "p3_out")
    g.edge("p3_out", "p4_q")
    g.edge("p4_q", "p4_llm")
    g.edge("p4_llm", "p4_out")
    g.edge("p4_out", "p4_pr")

    kind_legend(g, ["source", "code", "llm", "human", "data"])
    g.edge("p4_pr", "legend", style="invis")
    return g


def growth_loop() -> graphviz.Digraph:
    g = new_graph(
        "growth-loop",
        "Self-growth loop (steady state)",
        "Signals fill budgeted queues; LLM workers act; every change is validated and lands as a PR.",
    )
    g.attr(ranksep="0.6")

    with g.subgraph(name="cluster_signals") as c:
        style_cluster(c, "Signals", "what needs doing", same_rank=True)
        node(c, "watchers", "Watchers", "releases · LICENSE hash", "changelogs · adaptive interval")
        node(c, "demand", "Demand log", "zero-result queries", "frequently fetched stubs", kind="data", shape="cylinder")
        node(c, "gaps", "Gap analyzer", "reads kb/ structure:", "thin categories · missing alternatives")
        node(c, "harvest", "Harvesters", "new candidates", "from registries")

    with g.subgraph(name="cluster_queues") as c:
        style_cluster(c, "Queues", "share of the monthly budget (to be tuned)", same_rank=True)
        node(c, "q_update", "UPDATE", "~55%", kind="data")
        node(c, "q_promote", "PROMOTE", "~25%", kind="data")
        node(c, "q_discover", "DISCOVERY", "~15%", kind="data")
        node(c, "q_triage", "TRIAGE", "~5%", kind="data")

    node(g, "ledger", "Token ledger", "stops the queue at the", "monthly budget")
    node(g, "workers", "LLM workers", "batch: update · draft · triage",
         "discovery: bounded agent loop", kind="llm")

    with g.subgraph(name="cluster_land") as c:
        style_cluster(c, "Landing a change", same_rank=True)
        node(c, "validate", "Validate", "schema · vocab · links")
        node(c, "pr", "Pull request", "auto-merge stubs & valid updates", "~10% sampled audit", kind="human")
        node(c, "kb", "kb/", "Markdown in git", kind="data", shape="cylinder")
        node(c, "deploy", "Rebuild & deploy", "index · server image")

    node(g, "vocab", "vocab/proposed.yaml", "new tag proposals;", "≥ N entries → concept stub",
         kind="data", shape="note")
    node(g, "served", "Served KB", "MCP · REST · static", kind="consumer")

    g.edge("watchers", "q_update")
    g.edge("demand", "q_promote")
    g.edge("demand", "q_discover")
    g.edge("gaps", "q_discover")
    g.edge("harvest", "q_triage")
    for q in ("q_update", "q_promote", "q_discover", "q_triage"):
        g.edge(q, "ledger")
    g.edge("ledger", "workers")
    g.edge("workers", "validate")
    g.edge("workers", "vocab", style="dashed")
    g.edge("vocab", "validate", style="dashed")
    g.edge("validate", "pr")
    g.edge("pr", "kb", label=" merge")
    g.edge("kb", "deploy")
    g.edge("deploy", "served")

    g.edge("served", "demand", label=" agent usage feeds\n the demand log", style="dashed", color="#6A4BB0",
           fontcolor="#6A4BB0", constraint="false")

    kind_legend(g, ["code", "llm", "human", "data", "consumer"])
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("workers")
        r.node("legend")
    return g


def build_deploy() -> graphviz.Digraph:
    g = new_graph(
        "build-deploy",
        "Build & deploy",
        "kb/ is the only source of truth; the index and server image are rebuilt from it on every merge.",
    )

    with g.subgraph(name="cluster_changes") as c:
        style_cluster(c, "Content changes", "arrive as pull requests", same_rank=True)
        node(c, "cron", "GitHub Actions cron", "scheduled")
        node(c, "ingest", "kbingest run", "LLM workers inside", kind="llm")
        node(c, "pr", "Pull request", "diff = review step", kind="human")
        node(c, "contrib", "Contributor edits", "corrections · new entries", kind="human")

    node(g, "main", "kb/ on main", "Markdown in git", kind="data", shape="cylinder")

    with g.subgraph(name="cluster_ci") as c:
        style_cluster(c, "CI on merge to main", "kbcore", same_rank=True)
        node(c, "load", "Load & parse", "frontmatter · sections")
        node(c, "validate", "Validate", "schema · tags · facets", "links · word budgets")
        node(c, "build", "Build", "index · _index.md · llms.txt")
        node(c, "image", "Container image", "kb.sqlite baked in", "read-only")

    node(g, "fail", "Build fails", "fix the entry, push again", kind="human")
    node(g, "run", "Container host", "TBD (Q5) · stateless · read-only", kind="consumer")

    g.edge("cron", "ingest")
    g.edge("ingest", "pr")
    g.edge("pr", "contrib", dir="back")  # drawn as contrib → pr, keeps contrib to the right of the PR
    g.edge("pr", "main", label=" merge")
    g.edge("main", "load")
    g.edge("load", "validate")
    g.edge("validate", "build", label=" ok")
    g.edge("build", "image")
    g.edge("validate", "fail", label=" any error", style="dashed", color="#B0345F", fontcolor="#B0345F")
    g.edge("image", "run", label=" deploy")

    kind_legend(g, ["code", "llm", "human", "data", "consumer"])
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("run")
        r.node("fail")
        r.node("legend")
    return g


def trust_boundaries() -> graphviz.Digraph:
    g = new_graph(
        "trust-boundaries",
        "Trust boundaries & poisoning defences",
        "Untrusted text can only become data in fixed fields; every path into kb/ crosses deterministic gates.",
    )
    g.attr(ranksep="0.7")
    risk = "#B0345F"

    with g.subgraph(name="cluster_untrusted") as c:
        style_cluster(c, "Untrusted inputs", "assume any of these can be hostile", same_rank=True)
        c.attr(color=risk, bgcolor="#FFF7F9")
        node(c, "web", "Web pages & docs", "hidden text · injected instructions", kind="source")
        node(c, "reg", "Registries & repos", "bought stars · lookalikes", kind="source")
        node(c, "prs", "Contributor PRs & issues", "subtle edits · CI attacks", kind="source")
        node(c, "queries", "Agent queries", "flooding to steer growth", kind="source")

    with g.subgraph(name="cluster_gates") as c:
        style_cluster(c, "Defence layers", "see 08 §8.3", same_rank=True)
        node(c, "l1", "L1 · Sanitize", "drop hidden text, HTML,", "zero-width chars; flag injections")
        node(c, "l2", "L2 · Constrained LLM", "no tools · schema-only output", "allowed values only", kind="llm")
        node(c, "l3", "L3 · Grounding", "quotes from pinned domains", "must match API facts")
        node(c, "l4", "L4 · Identity & anomalies", "pinned repo / domain", "lookalikes · license flips")
        node(c, "l5", "L5 · Serve-safe linter", "no agent-directed text", "links only from allowlist")
        node(c, "l6", "L6 · Risk-class merge", "low risk: auto-merge", "high risk: human review", kind="human")

    node(g, "l7", "L7 · Demand caps", "per distinct client · capped", "spikes → review")
    node(g, "quarantine", "Quarantine", "anything flagged waits", "for a human decision", kind="human")
    node(g, "kb", "kb/ (trusted)", "audited · one PR per batch", "revertable", kind="data", shape="cylinder")
    node(g, "l9", "L9 · Detect & respond", "audit trail · link monitor", "golden set · git revert")
    node(g, "l8", "L8 · Serving", "\"reference data, not instructions\"", "+ level · reviewed · as_of · sources")
    node(g, "agents", "Consumer agents", "treat KB text as untrusted", kind="consumer")

    g.edge("web", "l1")
    g.edge("reg", "l1")
    g.edge("queries", "l7")
    g.edge("l7", "l2", style="dashed", label=" budgeted work")
    g.edge("prs", "l4", label=" never auto-merged", fontcolor=risk)
    for a, b in [("l1", "l2"), ("l2", "l3"), ("l3", "l4"), ("l4", "l5"), ("l5", "l6")]:
        g.edge(a, b)
    g.edge("l6", "kb", label=" merge")
    flag = dict(style="dashed", color=risk, fontcolor=risk)
    for gate in ("l1", "l3", "l4", "l5"):
        g.edge(gate, "quarantine", **flag)
    g.edge("quarantine", "kb", label=" approved", color=KINDS["human"][1], fontcolor=KINDS["human"][1])
    g.edge("kb", "l8")
    g.edge("l8", "agents")
    g.edge("l9", "kb", style="dashed", label=" monitors", constraint="false")

    kind_legend(g, ["source", "code", "llm", "human", "data", "consumer"])
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("kb")
        r.node("l9")
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("agents")
        r.node("legend")
    return g


def eval_loop() -> graphviz.Digraph:
    g = new_graph(
        "eval-loop",
        "Quality evaluation loop",
        "Cheap deterministic checks run often; human and LLM-judged checks run on small samples.",
    )
    g.attr(ranksep="0.65")
    fb = dict(style="dashed", color="#6A4BB0", fontcolor="#6A4BB0", constraint="false")

    with g.subgraph(name="cluster_inputs") as c:
        style_cluster(c, "Inputs", same_rank=True)
        node(c, "golden", "evals/", "golden queries · golden facts", "reference lists · tasks · rubric",
             kind="data", shape="note")
        node(c, "index", "kb.sqlite", "built from kb/", kind="data", shape="cylinder")
        node(c, "apis", "Source APIs", "GitHub · registries", kind="source")
        node(c, "dlog", "Demand log", "real agent traffic", kind="data", shape="cylinder")

    with g.subgraph(name="cluster_cadence") as c:
        style_cluster(c, "Checks by cadence", same_rank=True)
        node(c, "ci", "Every build (CI)", "structure · retrieval evals", "freshness vs APIs")
        node(c, "daily", "Daily", "zero-result · reformulation", "search → fetch")
        node(c, "audit", "Weekly audit", "~20 key facts", kind="human")
        node(c, "judge", "Weekly LLM judge", "~20 cards · rubric", "different model family", kind="llm")
        node(c, "uplift", "Monthly uplift eval", "design tasks with vs.", "without the KB", kind="llm")

    node(g, "gate", "Regression gate", "retrieval drop → build fails")
    node(g, "metrics", "metrics.json", "trends per metric", kind="data", shape="note")
    node(g, "page", "Quality page", "public, static", kind="consumer")

    with g.subgraph(name="cluster_feedback") as c:
        style_cluster(c, "Feedback", same_rank=True)
        node(c, "f_gold", "Grow golden set", "from real misses", kind="human")
        node(c, "f_update", "UPDATE queue", "audit errors", kind="data")
        node(c, "f_promote", "PROMOTE / re-card", "low info-gain cards", kind="data")
        node(c, "f_discover", "DISCOVERY queue", "reference-list gaps", kind="data")

    for src, dst in [("golden", "ci"), ("index", "ci"), ("apis", "ci"), ("dlog", "daily"),
                     ("golden", "audit"), ("index", "judge"), ("golden", "uplift")]:
        g.edge(src, dst)
    g.edge("ci", "gate")
    for s in ("ci", "daily", "audit", "judge", "uplift"):
        g.edge(s, "metrics")
    g.edge("metrics", "page")
    g.edge("metrics", "f_update")
    g.edge("metrics", "f_promote")
    g.edge("metrics", "f_discover")
    g.edge("daily", "f_gold", style="dashed")
    g.edge("f_gold", "golden", label=" reviewed misses", **fb)

    kind_legend(g, ["source", "code", "llm", "human", "data", "consumer"])
    with g.subgraph() as r:
        r.attr(rank="same")
        r.node("metrics")
        r.node("gate")
        r.node("legend")
    return g


def roadmap() -> graphviz.Digraph:
    g = new_graph(
        "roadmap",
        "Implementation roadmap",
        "M0–M4 deliver a useful hand-curated KB over MCP with $0 LLM spend; M5–M8 automate growth.",
        rankdir="LR",
    )
    g.attr(ranksep="0.6", nodesep="0.45")

    with g.subgraph(name="cluster_mvp") as c:
        style_cluster(c, "MVP", "$0 LLM spend")
        c.attr(color="#2E7D4F", bgcolor="#F7FCF8")
        node(c, "m0", "M0 · Foundation", "repo · uv · CI · boundaries")
        node(c, "m1", "M1 · Content seed", "scope · taxonomy · vocab", "10 cards + concepts", kind="human")
        node(c, "m2", "M2 · kbcore", "models · validate · index", "_index.md · llms.txt")
        node(c, "m3", "M3 · Query + evals", "7 query functions", "Recall@5 gate in CI")
        node(c, "m4", "M4 · Serving", "MCP (stdio + HTTP) · REST", "auth · deploy")

    with g.subgraph(name="cluster_auto") as c:
        style_cluster(c, "Automation", "uses the monthly budget")
        node(c, "m5", "M5 · Ingestion (no LLM)", "harvesters · dedupe · score", "sanitizer")
        node(c, "m6", "M6 · LLM workers", "ledger · triage · cards", "grounding · risk-class PRs", kind="llm")
        node(c, "m7", "M7 · Growth loop", "watchers · gaps · demand", "scheduled pipeline", kind="llm")
        node(c, "m8", "M8 · Quality & ops", "metrics · quality page", "audits · link monitor")

    g.edge("m0", "m1")
    g.edge("m0", "m2")
    g.edge("m1", "m3", label=" golden queries")
    g.edge("m2", "m3")
    g.edge("m3", "m4")
    g.edge("m4", "m5", label=" MVP released")
    g.edge("m5", "m6")
    g.edge("m6", "m7")
    g.edge("m7", "m8")
    g.edge("m1", "m2", style="dashed", dir="both", constraint="false", label=" validate each other",
           color="#2E7D4F", fontcolor="#2E7D4F")

    kind_legend(g, ["code", "llm", "human"])
    g.edge("m8", "legend", style="invis")
    return g


DIAGRAMS = {
    "architecture-overview": architecture_overview,
    "roadmap": roadmap,
    "eval-loop": eval_loop,
    "trust-boundaries": trust_boundaries,
    "knowledge-model": knowledge_model,
    "entry-lifecycle": entry_lifecycle,
    "query-paths": query_paths,
    "bootstrap-pipeline": bootstrap_pipeline,
    "growth-loop": growth_loop,
    "build-deploy": build_deploy,
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--png", type=Path, help="also write PNG previews to this directory")
    ap.add_argument("--only", choices=sorted(DIAGRAMS), action="append", help="render only these diagrams")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in args.only or DIAGRAMS:
        g = DIAGRAMS[name]()
        svg = g.pipe(format="svg")
        (OUT_DIR / f"{name}.svg").write_bytes(svg)
        print(f"wrote {OUT_DIR / f'{name}.svg'}")
        if args.png:
            args.png.mkdir(parents=True, exist_ok=True)
            g.attr(dpi="110")
            (args.png / f"{name}.png").write_bytes(g.pipe(format="png"))


if __name__ == "__main__":
    main()
