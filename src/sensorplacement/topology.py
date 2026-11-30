"""Load a documented real topology, preserving label and coordinates."""
from __future__ import annotations

import json
from pathlib import Path
import networkx as nx


def load_topology(path: str | Path) -> tuple[nx.Graph, dict]:
    path = Path(path)
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        graph = nx.Graph(name=data.get("name", path.stem))
        for node in data["nodes"]:
            node_id = str(node["id"])
            if node_id in graph:
                raise ValueError(f"Duplicate node ID: {node_id}")
            graph.add_node(node_id, **{k:v for k,v in node.items() if k != "id"})
        for u, v in data["edges"]:
            if str(u) not in graph or str(v) not in graph or u == v:
                raise ValueError(f"Invalid edge {u!r}-{v!r}")
            graph.add_edge(str(u), str(v))
        metadata = {k:v for k,v in data.items() if k not in ("nodes", "edges")}
    elif path.suffix.lower() == ".graphml":
        raw = nx.read_graphml(path)
        graph = nx.Graph(raw)
        graph.remove_edges_from(nx.selfloop_edges(graph))
        graph = nx.relabel_nodes(graph, {n: str(n) for n in graph})
        metadata = {"name": path.stem, "source_file": str(path), "transformation": "GraphML imported as an undirected simple graph"}
    elif path.suffix.lower() == ".gml":
        raw = nx.read_gml(path)
        graph = nx.Graph(raw)
        graph.remove_edges_from(nx.selfloop_edges(graph))
        graph = nx.relabel_nodes(graph, {n: str(n) for n in graph})
        metadata = {"name": path.stem, "source_file": str(path), "transformation": "GML imported as an undirected simple graph"}
    else:
        raise ValueError("Only .json, .graphml and .gml topology inputs are supported")

    if graph.number_of_nodes() < 4 or graph.number_of_edges() == 0:
        raise ValueError("Topology must have at least four nodes and some edges")
    if not nx.is_connected(graph):
        raise ValueError("Topology is disconnected; choose or prepare a connected benchmark")
    return graph, metadata


def lookup_nodes(graph: nx.Graph, text: str) -> tuple[str, ...]:
    """Resolve comma-separated node IDs/labels, with ambiguity checking."""
    terms = [x.strip() for x in text.split(",") if x.strip()]
    result = []
    for term in terms:
        matches = [str(n) for n, attrs in graph.nodes(data=True)
                   if str(n).lower() == term.lower() or str(attrs.get("label", "")).lower() == term.lower()]
        if len(matches) != 1:
            raise ValueError(f"Node {term!r} matches {len(matches)} IDs; choose a unique label/ID")
        if matches[0] in result:
            raise ValueError(f"Duplicate node requested: {term}")
        result.append(matches[0])
    if not result:
        raise ValueError("At least one node must be supplied")
    return tuple(result)
