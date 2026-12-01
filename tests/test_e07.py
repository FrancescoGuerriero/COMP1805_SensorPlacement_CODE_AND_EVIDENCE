"""E07 validations of the actual sourced connectivity and experiment contract."""
import sys
from pathlib import Path
import math

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))

from sensorplacement.topology import load_topology, lookup_nodes
from sensorplacement.scenario import build_scenario
from sensorplacement.ga import genetic_algorithm,GAConfig
from sensorplacement.bpso import binary_pso,BPSOConfig
from run_e07_larger_topologies import SCENARIOS,summarise


def test_source_topologies_match_transcribed_shapes():
    expected={'Aarnet':(19,24),'Geant2012':(40,61),'Garr201201':(61,75)}
    for name, counts in expected.items():
        graph, metadata=load_topology(ROOT/'data'/'topologies'/f'{name}_derived.json')
        assert (graph.number_of_nodes(),graph.number_of_edges())==counts
        assert metadata['upstream_github_blob_sha']
        assert len(set(graph.nodes))==graph.number_of_nodes()


def test_scenarios_are_feasible_and_weights_normalised():
    for name,spec in SCENARIOS.items():
        graph,_=load_topology(ROOT/'data'/'topologies'/f'{name}_derived.json')
        scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                        lookup_nodes(graph,spec['targets']),spec['k'],4)
        assert len(scenario.entries)==len(scenario.targets)==3
        assert len(set(scenario.eligible))==graph.number_of_nodes()-6
        assert math.isclose(sum(p.weight for p in scenario.paths),1.0)
        assert all(len(p.nodes)>=2 for p in scenario.paths)
        assert len(scenario.paths)>=9


def test_small_e07_repeatable_under_matched_budget():
    graph,_=load_topology(ROOT/'data'/'topologies'/'Aarnet_derived.json')
    spec=SCENARIOS['Aarnet']
    s=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],4)
    ga_cfg=GAConfig(population_size=6,evaluation_budget=18)
    bpso_cfg=BPSOConfig(swarm_size=6,evaluation_budget=18)
    for fn,cfg in [(genetic_algorithm,ga_cfg),(binary_pso,bpso_cfg)]:
        a=fn(s,seed=87,config=cfg).result
        b=fn(s,seed=87,config=cfg).result
        assert a.sensors==b.sensors
        assert a.weighted_coverage==b.weighted_coverage
        assert a.evaluations==b.evaluations==18
        assert len(a.sensors)==spec['k']


def test_summary_sample_sd():
    result=summarise([0.1,0.2,0.3])
    assert result['runs']==3
    assert math.isclose(result['mean'],0.2)
    assert math.isclose(result['sample_sd'],0.1)
