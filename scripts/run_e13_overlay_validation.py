#!/usr/bin/env python3
"""E13 measured localhost-overlay sensor observations + labelled CIC flow IDS.

Genuine-data mode requires Monday and Tuesday *flow feature CSVs*, not PCAPs.
In a TCP overlay of actual local forwarders, each Tuesday record is transmitted
as an application-layer feature message (not original capture packets). The
selected sensors are evaluated against hop receipts, and a Monday-only-trained
Isolation Forest emits *offline* IDS alerts on observed flow telemetry.

This demonstrates instrumented *emulated* visibility, NOT real sensor deployment
or captured routing/alerts in the historical Topology Zoo provider networks.
"""
from __future__ import annotations
import argparse
import asyncio
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

from sensorplacement.overlay_observation import LocalTCPOverlay, verified_visits
from sensorplacement.topology import load_topology, lookup_nodes
from sensorplacement.scenario import build_scenario
from sensorplacement.baselines import greedy_placement
from run_e07_larger_topologies import SCENARIOS
from run_e12_empirical_ids import (hash_file, inspect_columns, reservoir_benign,
                                  chunks, numerical_features, metric_from_counts)


def write_csv(path: Path, rows: list[dict], columns: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def read_placements(root: Path, topology: str, seed: int, scenario) -> dict[str, tuple[str, ...]]:
    """Pre-registered choices from E09, no E13 labels consulted."""
    placements={}
    with (root/'results/E09_seed_robustness/runs.csv').open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['topology']==topology and int(r['seed'])==seed and r['method'] in (
                'GA_reference','BPSO_reference','random_search'):
                placements[r['method']]=tuple(r['sensors'].split(';'))
    placements['greedy']=greedy_placement(scenario)[0].sensors
    if set(placements) != {'GA_reference','BPSO_reference','random_search','greedy'}:
        raise ValueError('E09 reference placements missing: run E09 first')
    for method, sensors in placements.items():
        if len(sensors)!=scenario.sensor_budget or len(set(sensors))!=len(sensors) or not set(sensors)<=set(scenario.eligible):
            raise ValueError(f'Infeasible E09 placement for {method}')
    return placements


def _stratified_tuesday(path: Path, features: list[str], sample_each: int, seed: int,
                        chunk_size: int) -> list[dict]:
    """Stream genuine Tuesday flows and deterministically sample both classes.

    Class labels are stored only in the assessment metadata outside transport.
    No Tuesday labels or features are used for training, hyperparameter tuning,
    routing, or sensor placement.
    """
    import numpy as np
    rng = np.random.default_rng(seed)
    stores: dict[bool,list[tuple[float,dict]]] = {False:[],True:[]}
    for part in chunks(path,features,chunk_size):
        numeric=numerical_features(part,features)
        labels=part['Label'].astype(str).str.strip().str.upper().ne('BENIGN').to_numpy()
        keys=rng.random(len(part))
        # Candidate priority sample: only max 2*sample_each materialized per chunk
        for cls in (False,True):
            ids=np.flatnonzero(labels==cls)
            if len(ids)>sample_each:
                ids=ids[np.argpartition(keys[ids],sample_each-1)[:sample_each]]
            entries=stores[cls]
            for i in ids:
                entries.append((float(keys[i]),{'truth_attack':bool(cls),
                    'features':{name:(float(val) if math.isfinite(float(val)) else None)
                                for name,val in zip(features,numeric.iloc[int(i)].to_numpy())}}))
            entries.sort(key=lambda x:x[0])
            del entries[sample_each:]
    if any(len(stores[c])<sample_each for c in stores):
        raise ValueError('Insufficient Tuesday benign and attack flows for stratified sample')
    rows=[r for key,r in stores[False]+stores[True]]
    random.Random(seed).shuffle(rows)
    return rows


def fit_detector(train: Path, eval_file: Path, sample_size: int, each: int, seed: int,
                 chunk_size: int, calibration_fpr: float) -> tuple[object,object,float,list[str],list[dict]]:
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import train_test_split
    mapping,ftrain=inspect_columns(train)
    mapping2,feval=inspect_columns(eval_file)
    features=[f for f in ftrain if f in feval]
    if len(features)<8:
        raise ValueError('Fewer than eight shared CIC features')
    sampled,_=reservoir_benign(train,features,sample_size,seed,chunk_size)
    if len(sampled)<200:
        raise ValueError('Insufficient benign training records')
    training,calibration=train_test_split(sampled,test_size=.25,random_state=seed)
    imputer=SimpleImputer(strategy='median',keep_empty_features=True)
    x=imputer.fit_transform(training)
    cal=imputer.transform(calibration)
    model=IsolationForest(n_estimators=100,max_samples=min(256,len(training)),
                          random_state=seed,n_jobs=1)
    model.fit(x)
    threshold=float(np.quantile(model.decision_function(cal),calibration_fpr))
    rows=_stratified_tuesday(eval_file,features,each,seed+1,chunk_size)
    return model,imputer,threshold,features,rows


def observation_metrics(traces: list[dict], visits: dict[int,set[str]],
                        placements: dict[str,tuple[str,...]],
                        predicted: dict[tuple[int,str],bool], scores: dict[tuple[int,str],float]) -> tuple[list[dict],list[dict],list[dict]]:
    all_rows=[]; sensor_rows=[]; summary=[]
    for method,sensors in placements.items():
        tp=fp=tn=fn=0
        observable_attacks=0
        for fid,rec in enumerate(traces):
            selected=set(sensors) & visits[fid]
            visible=bool(selected)
            alert=any(predicted[(fid,s)] for s in selected)
            truth=rec['truth_attack']
            if truth and visible:observable_attacks+=1
            if truth and alert:tp+=1
            elif truth and not alert:fn+=1
            elif not truth and alert:fp+=1
            else:tn+=1
            for sensor in sorted(selected):
                sensor_rows.append({'method':method,'flow_id':fid,'sensor_node':sensor,
                                    'anomaly_score':scores[(fid,sensor)],
                                    'alert':int(predicted[(fid,sensor)])})
            all_rows.append({'method':method,'flow_id':fid,'truth_attack':int(truth),
                             'visible':int(visible),'alert':int(alert),
                             'observed_sensor_nodes':';'.join(sorted(selected))})
        metrics=metric_from_counts(tp,fp,tn,fn)
        summary.append({'method':method,'flows':len(traces),'sensors':';'.join(sensors),
                        'observed_visible_flows':sum(int(r['visible']) for r in all_rows if r['method']==method),
                        'attack_visible_flows':observable_attacks,
                        'attack_visibility_rate':observable_attacks / (tp+fn),
                        'attack_recall_end_to_end':metrics['attack_recall'],
                        'precision':metrics['precision'],'f1':metrics['f1'],
                        'false_positive_rate':metrics['false_positive_rate'],
                        'true_positives':tp,'false_positives':fp,'true_negatives':tn,'false_negatives':fn})
    return summary,all_rows,sensor_rows


async def replay(graph, traces: list[dict], scenario, seed: int) -> tuple[dict[int,set[str]],list[dict],dict[int,tuple[str,...]]]:
    rng=random.Random(seed)
    sent={}; hops=[]
    async with LocalTCPOverlay(graph) as net:
        for fid,rec in enumerate(traces):
            entry=rng.choice(scenario.entries)
            target=rng.choice(scenario.targets)
            # Routing is deliberately independent of E07 scenario paths / weights.
            route=tuple(__import__('networkx').shortest_path(graph,entry,target))
            sent[fid]=route
            # Only numeric, per-flow features cross the localhost transport.
            payload={key: (0.0 if value is None else value) for key,value in rec['features'].items()}
            await net.send(fid,route,payload)
        visits=verified_visits(graph,sent,net.hops,net.delivered_ids)
        hops=[{'flow_id':h.flow_id,'node':h.node,'hop':h.hop,
               'received_bytes':h.received_bytes, 'feature_sha256':h.feature_sha256} for h in net.hops]
        captures=dict(net.captured_features)
    return visits,hops,sent,captures



def plot_measured_results(rows: list[dict], output: Path, field: str, label: str) -> None:
    # Plot only after actual overlay runs and classification; never embed
    # hypothetical or E07 weighted path coverage as a measured observation.
    topologies=list(SCENARIOS)
    methods=['GA_reference','BPSO_reference','random_search','greedy']
    fig,ax=plt.subplots(figsize=(10,5))
    width=.19
    for j,method in enumerate(methods):
        values=[]
        for topo in topologies:
            match=[r for r in rows if r['topology']==topo and r['method']==method]
            values.append(100*float(match[0][field]) if match else 0.0)
        ax.bar([i+(j-1.5)*width for i in range(len(topologies))],values,
               width=width,label=method)
    ax.set_xticks(list(range(len(topologies))),topologies)
    ax.set_ylim(0,101)
    ax.set_ylabel(label+' (%)')
    ax.set_title('E13: measured localhost TCP overlay — '+label)
    ax.legend(ncol=2,fontsize=8)
    ax.grid(axis='y',alpha=.2)
    fig.text(.02,.01,'CIC-IDS2017 labelled flow FEATURES through simulated routes; NOT historical provider-network measurements.',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,1))
    fig.savefig(output,dpi=170)
    plt.close(fig)

def run(argv=None) -> dict:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train-csv',type=Path,required=True)
    p.add_argument('--eval-csv',type=Path,required=True)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--flows-per-class',type=int,default=100)
    p.add_argument('--train-size',type=int,default=6000)
    p.add_argument('--seed',type=int,default=131805)
    p.add_argument('--placement-seed',type=int,default=81805)
    p.add_argument('--chunk-size',type=int,default=30000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E13_overlay_validation')
    args=p.parse_args(argv)
    if not 25<=args.flows_per_class<=2000 or args.train_size<400 or args.chunk_size<100:
        p.error('Require flows-per-class 25–2000, train-size >= 400, chunk-size >= 100')
    train=args.train_csv.resolve(strict=True); evaluation=args.eval_csv.resolve(strict=True)
    if train==evaluation or 'monday' not in train.name.lower() or 'tuesday' not in evaluation.name.lower():
        p.error('Use original Monday benign and Tuesday benign/attack CSVs')
    if hash_file(train)==hash_file(evaluation):
        p.error('Training and evaluation datasets must be different')
    model,imputer,threshold,features,traces=fit_detector(train,evaluation,args.train_size,
                                                args.flows_per_class,args.seed,args.chunk_size,.05)
    import pandas as pd
    import numpy as np
    x=imputer.transform(pd.DataFrame([r['features'] for r in traces],columns=features))
    for i, record in enumerate(traces):
        record['features']={name:float(x[i,j]) for j,name in enumerate(features)}
    args.output_root.mkdir(parents=True,exist_ok=True)
    manifest={
        'experiment_id':'E13_observed_tcp_overlay',
        'status':'measured_localhost_overlay_using_labelled_CIC_flow_features',
        'evidence_scope':'emulated Topology Zoo graph using localhost TCP forwarders; NOT provider network validation',
        'source_dataset':'CIC-IDS2017 Monday/Tuesday labelled CSV',
        'train_file':str(train),'eval_file':str(evaluation),
        'train_sha256':hash_file(train),'eval_sha256':hash_file(evaluation),
        'labels_sent_in_tcp_frames':False,
        'transport':'real localhost TCP connections, application-layer flow-feature JSON frames (NOT replayed original packets)',
        'routing_policy':'networkx unweighted shortest path, independent of E07 weighted path scenarios',
        'detector':'isolation forest fitted ONLY on Monday benign features, calibrated on Monday benign',
        'detection_mode':'offline anomaly scoring on telemetry observed by selected virtual sensors',
        'calibrated_threshold':threshold,'feature_names':features,
        'flow_count':len(traces),'flows_per_class':args.flows_per_class,
        'seed':args.seed,'placement_seed':args.placement_seed,
        'per_topology':{},'physical_topology_validation':False,
        'source_authenticity':'user-provided CIC CSVs; recorded hashes are repeatability checks, not institutional authenticity certification',
        'timestamp_utc':datetime.now(timezone.utc).isoformat(),
    }
    all_summaries=[]
    for topology in args.topologies:
        graph,_=load_topology(ROOT/'data/topologies'/f'{topology}_derived.json')
        spec=SCENARIOS[topology]
        scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                                lookup_nodes(graph,spec['targets']),
                                sensor_budget=spec['k'],max_paths_per_pair=8)
        placements=read_placements(ROOT,topology,args.placement_seed,scenario)
        visits,hops,sent,captures=asyncio.run(replay(graph,traces,scenario,args.seed))
        # All alert scores originate in decoded frames actually received at
        # selected virtual sensors; never use labels or pre-transmission scores.
        deployed_nodes=set().union(*(set(s) for s in placements.values()))
        captured_keys=sorted((fid,node) for (fid,node) in captures if node in deployed_nodes)
        captured_rows=pd.DataFrame([captures[key] for key in captured_keys],columns=features)
        # Captured relay telemetry matches the Monday model's training schema.
        x_seen=imputer.transform(captured_rows)
        observed_scores=model.decision_function(x_seen)
        scores={key:float(score) for key,score in zip(captured_keys,observed_scores)}
        predicted={key:score<threshold for key,score in scores.items()}
        summary,per_flow,alerts=observation_metrics(traces,visits,placements,predicted,scores)
        folder=args.output_root/topology
        folder.mkdir(parents=True,exist_ok=True)
        write_csv(folder/'hop_observations.csv',hops,['flow_id','node','hop','received_bytes','feature_sha256'])
        write_csv(folder/'sensor_observations_and_alerts.csv',alerts,
                  ['method','flow_id','sensor_node','anomaly_score','alert'])
        write_csv(folder/'per_flow_results.csv',per_flow,
                  ['method','flow_id','truth_attack','visible','alert','observed_sensor_nodes'])
        write_csv(folder/'summary.csv',summary,list(summary[0]))
        with (folder/'route_manifest.json').open('w',encoding='utf8') as f:
            json.dump({'routes':{str(fid):list(route) for fid,route in sent.items()},
                       'routing_policy':manifest['routing_policy'],
                       'source_graph_sha256':hash_file(ROOT/'data/topologies'/f'{topology}_derived.json'),
                       'nodes':graph.number_of_nodes(),'links':graph.number_of_edges(),
                       'sensor_placements':{k:list(v) for k,v in placements.items()}},f,indent=2)
        manifest['per_topology'][topology]={
            'flows_delivered':len(sent),'hop_receipts':len(hops),
            'observed_sensor_messages':len(alerts),
            'sha256':{p:hash_file(folder/p) for p in (
                'hop_observations.csv','sensor_observations_and_alerts.csv',
                'per_flow_results.csv','summary.csv','route_manifest.json')},
        }
        for row in summary:
            all_summaries.append({'topology':topology,**row})
            print(f"{topology:<11} {row['method']:<14} observed {row['observed_visible_flows']:>3}/{len(traces)}, "
                  f"attack recall {100*row['attack_recall_end_to_end']:5.1f}%, "
                  f"FPR {100*row['false_positive_rate']:5.1f}%")
    write_csv(args.output_root/'summary.csv',all_summaries,list(all_summaries[0]))
    plot_measured_results(all_summaries,args.output_root/'attack_visibility.png',
                          'attack_visibility_rate','Observed attack-flow visibility')
    plot_measured_results(all_summaries,args.output_root/'attack_recall.png',
                          'attack_recall_end_to_end','End-to-end attack recall')
    manifest['top_level_sha256']={p:hash_file(args.output_root/p) for p in
                   ('summary.csv','attack_visibility.png','attack_recall.png')}
    (args.output_root/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('E13 emulated TCP overlay evidence written to',args.output_root)
    print('CAUTION: Traffic observations are measurements in a localhost software overlay, not historical operator-network measurements.')
    return manifest

if __name__=='__main__':
    run()
