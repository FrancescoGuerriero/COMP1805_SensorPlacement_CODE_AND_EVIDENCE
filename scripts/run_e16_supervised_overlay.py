#!/usr/bin/env python3
"""E16: replay *Friday* CIC-IDS2017 numeric features through Topology Zoo TCP relays.

Uses a TRUSTED model.joblib generated locally by run_e16_supervised_ids.py;
records actual localhost node receipts and predictions only at deployed sensors.
No historical provider traffic or actual packet-level attack replay is performed.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario
from sensorplacement.supervised_ids import sample_stratified
from run_e07_larger_topologies import SCENARIOS
from run_e12_empirical_ids import hash_file
from run_e13_overlay_validation import (replay,read_placements,observation_metrics,
    write_csv)


def run(*,model_root:Path, output_root:Path, flows_per_class:int=100,
        seed:int=161806, placement_seed:int=81805,chunk_size:int=30000,
        topologies=None):
    import joblib
    import pandas as pd
    import numpy as np

    if not 10<=flows_per_class<=2000 or chunk_size<10:
        raise ValueError('flows_per_class must be 10..2000; chunk_size must be >=10')
    model_root=Path(model_root).resolve(strict=True)
    meta=json.loads((model_root/'manifest.json').read_text('utf8'))
    model_path=model_root/'model.joblib'
    if meta['experiment_id']!='E16_supervised_day_split_CIC_IDS2017' or hash_file(model_path)!=meta['model_sha256']:
        raise ValueError('E16 model manifest missing or the model hash differs')
    if meta['physical_topology_validation'] or meta['labels_used_as_features']:
        raise ValueError('Invalid model lineage / ground-truth leakage')
    # joblib uses pickle; load ONLY the locally fitted model saved by E16.
    artifact=joblib.load(model_path)
    model=artifact['model'];imputer=artifact['imputer']
    features=artifact['features'];threshold=float(artifact['threshold'])
    if features!=meta['feature_names'] or not 0<=threshold<=1:
        raise ValueError('E16 model does not match its verified training manifest')
    friday=[Path(p) for p in meta['source_files_by_partition']['test']]
    if not all(p.is_file() and hash_file(p)==meta['source_sha256'][str(p)] for p in friday):
        raise ValueError('Friday original labelled flow CSV missing or changed since E16 model run')
    sampled,source_counts=sample_stratified(friday,features,flows_per_class,seed,chunk_size)
    truth=sampled.pop('__truth_attack').astype(bool).to_numpy()
    x=imputer.transform(sampled)
    # As in E13, imputed numeric telemetry is sent without any class label.
    traces=[{'truth_attack':bool(truth[i]),
             'features':{name:float(x[i,j]) for j,name in enumerate(features)}}
            for i in range(len(sampled))]
    output_root=Path(output_root)
    output_root.mkdir(parents=True,exist_ok=True)
    selected=list(topologies or SCENARIOS)
    all_summary=[]
    manifest={
        'experiment_id':'E16_supervised_observed_overlay',
        'status':'measured_localhost_overlay_with_friday_flow_features',
        'model_manifest_sha256':hash_file(model_root/'manifest.json'),
        'model_sha256':hash_file(model_path),
        'friday_source_sha256':{str(p):hash_file(p) for p in friday},
        'flow_source_counts':source_counts,
        'features':features,'threshold':threshold,
        'flows_per_class':flows_per_class,'flow_count':len(traces),
        'seed':seed,'placement_seed':placement_seed,
        'routing':'unweighted shortest paths between synthetic entry/target nodes',
        'labels_sent_in_frames':False,'physical_network_validation':False,
        'per_topology':{},'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'scope_warning':'LOCAL TCP flow-feature replay only; no physical network, PCAP routing, or real historic provider IDS',
    }
    for topo in selected:
        graph,_=load_topology(ROOT/'data/topologies'/f'{topo}_derived.json')
        spec=SCENARIOS[topo]
        scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                    lookup_nodes(graph,spec['targets']),
                    sensor_budget=spec['k'],max_paths_per_pair=8)
        placements=read_placements(ROOT,topo,placement_seed,scenario)
        visits,hops,sent,captured=asyncio.run(replay(graph,traces,scenario,seed))
        nodes=set().union(*(set(s) for s in placements.values()))
        keys=sorted((fid,node) for fid,node in captured if node in nodes)
        observed=pd.DataFrame([captured[key] for key in keys],columns=features)
        # Only relay-received feature vectors are presented to the detector.
        probability=model.predict_proba(imputer.transform(observed))[:,1]
        scores=dict(zip(keys,map(float,probability)))
        predicted={key:score>threshold for key,score in scores.items()}
        summary,per_flow,alerts=observation_metrics(traces,visits,placements,predicted,scores)
        folder=output_root/topo;folder.mkdir(parents=True,exist_ok=True)
        for r in summary:
            r['attacks_missed_route']=flows_per_class-int(r['attack_visible_flows'])
            r['attacks_missed_detector']=int(r['attack_visible_flows'])-int(r['true_positives'])
            r['recall_if_visible']=r['true_positives']/r['attack_visible_flows'] if r['attack_visible_flows'] else 0.0
        for a in alerts:
            a['attack_probability']=a.pop('anomaly_score')
        write_csv(folder/'hop_observations.csv',hops,
                  ['flow_id','node','hop','received_bytes','feature_sha256'])
        write_csv(folder/'sensor_observations_and_alerts.csv',alerts,
                  ['method','flow_id','sensor_node','attack_probability','alert'])
        write_csv(folder/'per_flow_results.csv',per_flow,
                  ['method','flow_id','truth_attack','visible','alert','observed_sensor_nodes'])
        write_csv(folder/'summary.csv',summary,list(summary[0]))
        routefile=folder/'route_manifest.json'
        routefile.write_text(json.dumps({
            'routes':{str(fid):list(route) for fid,route in sent.items()},
            'sensor_placements':{k:list(v) for k,v in placements.items()},
            'source_graph_sha256':hash_file(ROOT/'data/topologies'/f'{topo}_derived.json'),
            'source_nodes':graph.number_of_nodes(),'source_edges':graph.number_of_edges(),
        },indent=2),encoding='utf8')
        names=('hop_observations.csv','sensor_observations_and_alerts.csv',
               'per_flow_results.csv','summary.csv','route_manifest.json')
        manifest['per_topology'][topo]={
            'flows_delivered':len(sent),'hop_receipts':len(hops),
            'sha256':{n:hash_file(folder/n) for n in names},
        }
        for r in summary:
            all_summary.append({'topology':topo,**r})
            print(f'{topo:<11} {r["method"]:<14} visible={r["attack_visible_flows"]:3}/{flows_per_class} '
                  f'tp={r["true_positives"]:3} recall={r["attack_recall_end_to_end"]:6.1%} '
                  f'FPR={r["false_positive_rate"]:6.1%} '
                  f'missed route={r["attacks_missed_route"]} detector={r["attacks_missed_detector"]}')
    write_csv(output_root/'summary.csv',all_summary,list(all_summary[0]))
    fig,ax=plt.subplots(figsize=(10,5))
    labels=[f'{r["topology"]}\n{r["method"]}' for r in all_summary]
    xx=range(len(all_summary))
    ax.bar(xx,[100*r['attack_visibility_rate'] for r in all_summary],label='Observed malicious flow',alpha=.5)
    ax.bar(xx,[100*r['attack_recall_end_to_end'] for r in all_summary],label='Detected malicious flow',alpha=.85)
    ax.set_xticks(list(xx),labels,rotation=50,ha='right',fontsize=8)
    ax.set_ylabel('% of sampled malicious flow-feature records')
    ax.set_ylim(0,100);ax.legend();ax.set_title('E16: observed overlay visibility vs supervised detection')
    fig.tight_layout();fig.savefig(output_root/'visibility_vs_detection.png',dpi=150);plt.close(fig)
    manifest['summary_sha256']=hash_file(output_root/'summary.csv')
    manifest['plot_sha256']=hash_file(output_root/'visibility_vs_detection.png')
    (output_root/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False),encoding='utf8')
    print('E16 supervised TCP overlay evidence:',output_root)
    print('LIMITATION: software-only emulator; not a physical Topology Zoo sensor deployment.')
    return manifest


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-root',type=Path,default=ROOT/'results/E16_supervised_ids')
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E16_supervised_overlay')
    p.add_argument('--flows-per-class',type=int,default=100)
    p.add_argument('--chunk-size',type=int,default=30000)
    p.add_argument('--seed',type=int,default=161806)
    p.add_argument('--placement-seed',type=int,default=81805)
    a=p.parse_args(argv)
    run(model_root=a.model_root,output_root=a.output_root,
        flows_per_class=a.flows_per_class,chunk_size=a.chunk_size,seed=a.seed,
        placement_seed=a.placement_seed)

if __name__=='__main__': main()
