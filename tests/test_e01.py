import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sensorplacement.topology import load_topology, lookup_nodes
from sensorplacement.scenario import build_scenario, coverage

INPUT = ROOT / "data/topologies/Abilene_derived.json"


def setup():
    g, meta = load_topology(INPUT)
    s = build_scenario(g, lookup_nodes(g, "Seattle,New York"),
                       lookup_nodes(g, "Atlanta,Houston"), 2, 6)
    return g, s


def test_source_topology_exact_counts_and_connectivity():
    import networkx as nx
    g,_ = setup()
    assert len(g) == 11
    assert g.number_of_edges() == 14
    assert nx.is_connected(g)


def test_paths_valid_and_targets_not_eligible():
    g,s = setup()
    assert len(s.paths) > 0
    assert not (set(s.entries+s.targets) & set(s.eligible))
    assert len(s.eligible) == 7
    assert abs(sum(p.weight for p in s.paths) - 1) < 1e-9
    for p in s.paths:
        assert p.nodes[0] == p.entry
        assert p.nodes[-1] == p.target
        assert len(p.nodes) == len(set(p.nodes))
        assert all(g.has_edge(u, v) for u,v in zip(p.nodes, p.nodes[1:]))


def test_coverage_monotonic_and_bounds():
    g,s = setup()
    n1,n2 = s.eligible[:2]
    assert coverage(s, ()) == 0
    assert 0 <= coverage(s,(n1,)) <= coverage(s,(n1,n2)) <= 1.00000000001


def test_constraint_validation():
    _,s = setup()
    with pytest.raises(ValueError, match="budget"):
        coverage(s,s.eligible[:3])
    with pytest.raises(ValueError, match="eligible"):
        coverage(s,(s.entries[0],))
    with pytest.raises(ValueError, match="Duplicate"):
        coverage(s,(s.eligible[0], s.eligible[0]))


def test_deterministic_scenario_generation():
    g,s = setup()
    s2 = build_scenario(g, s.entries,s.targets,2,6)
    assert s.paths == s2.paths
