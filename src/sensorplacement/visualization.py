"""Scientific topology plot with an explicit simulated-path disclaimer."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx


def draw_scenario(graph, scenario, output, example_sensors=()):
    layout = {}
    for node, attrs in graph.nodes(data=True):
        try:
            layout[node] = (float(attrs["lon"]), float(attrs["lat"]))
        except (KeyError, TypeError, ValueError):
            try:
                layout[node] = (float(attrs["Longitude"]), float(attrs["Latitude"]))
            except (KeyError, TypeError, ValueError):
                layout = None
                break
    if layout is None:
        layout = nx.spring_layout(graph, seed=1805)
    fig, ax = plt.subplots(figsize=(13, 6.5))
    nx.draw_networkx_edges(graph, layout, ax=ax, width=1.6, alpha=0.55, edge_color="#72849b")
    types = [
        (scenario.eligible, "#CBD5E1", "Eligible locations"),
        (scenario.entries, "#F59E0B", "Simulated entry points"),
        (scenario.targets, "#DC2626", "Simulated protected assets"),
        (example_sensors, "#0F766E", "Example sensor placement"),
    ]
    for nodes, color, label in types:
        present = list(nodes)
        if present:
            nx.draw_networkx_nodes(graph, layout, nodelist=present, node_color=color, node_size=510,
                                   edgecolors="#344054", linewidths=.7, label=label, ax=ax)
    nx.draw_networkx_labels(graph, layout, labels={n: attrs.get("label",str(n)) for n,attrs in graph.nodes(data=True)},
                            font_size=8, font_weight="medium", ax=ax)
    ax.set_title("Abilene topology — hypothetical cybersecurity coverage scenario")
    ax.legend(loc="lower right", fontsize=9, frameon=False)
    ax.text(.01, -.06, "Real connectivity: Internet Topology Zoo (2005 Abilene) • Entry/asset roles and attack paths: simulated",
            transform=ax.transAxes, fontsize=8, color="#555")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(output, dpi=180, bbox_inches="tight")
    plt.close(fig)
