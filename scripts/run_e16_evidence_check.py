#!/usr/bin/env python3
"""E16 evidence verification. PASS never means historical physical-network validation."""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_e12_empirical_ids import hash_file
from run_e16_supervised_ids import validate_day_splits


def rows(path):
    with Path(path).open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def check_detector(root):
    folder=root/'results/E16_supervised_ids'
    manifest=folder/'manifest.json'
    if not manifest.exists():return 'PENDING','Supervised IDS not run on genuine CIC Friday files'
    try:
        m=json.loads(manifest.read_text('utf8'))
        if (m.get('experiment_id')!='E16_supervised_day_split_CIC_IDS2017' or
            m['physical_topology_validation'] is not False or m['labels_used_as_features'] is not False or
            not math.isclose(m['target_calibration_fpr'],.05,abs_tol=1e-12)):
            return 'FAIL','Wrong model provenance, threshold protocol or physical-validation claim'
        files={k:[Path(p) for p in v] for k,v in m['source_files_by_partition'].items()}
        allfiles=validate_day_splits(files['training'],files['validation'],files['test'],check_hashes=False)
        if set(map(str,allfiles))!=set(m['source_sha256']):return 'FAIL','Unrecorded or missing input hashes'
        if any(hash_file(p)!=m['source_sha256'][str(p)] for p in allfiles):
            return 'FAIL','Original CIC CSV digest changed'
        model=folder/'model.joblib'
        if hash_file(model)!=m['model_sha256']:return 'FAIL','Locally trained model differs from manifest'
        if any(hash_file(folder/n)!=digest for n,digest in m['files_sha256'].items()):
            return 'FAIL','E16 derived results altered'
        output=rows(folder/'day_metrics.csv')
        if len(output)!=2:return 'FAIL','Expected validation and test metrics'
        byfile=rows(folder/'per_file_metrics.csv')
        if len(byfile)!=len(allfiles)-len(files['training']):
            return 'FAIL','Daily files not individually reported'
        t=m['friday_test_metrics']
        if t['observations']<100 or not t['attack_flows'] or not t['benign_flows']:
            return 'FAIL','Insufficient attack and benign Friday evidence'
        for col in ('true_positives','false_positives','true_negatives','false_negatives'):
            if int(sum(int(r[col]) for r in byfile if r['partition']=='Friday final test'))!=t[col]:
                return 'FAIL',f'Friday {col} does not reconcile to per-file rows'
        if not math.isclose(t['attack_recall'],t['true_positives']/t['attack_flows'],abs_tol=1e-10):
            return 'FAIL','Friday recall inconsistent'
        if not math.isclose(t['false_positive_rate'],t['false_positives']/t['benign_flows'],abs_tol=1e-10):
            return 'FAIL','Friday false-positive rate inconsistent'
        return 'PASS',(f'E16 supervised detector validated mechanically on complete, separately held-out '
                        f'Friday CSVs: n={t["observations"]:,}; recall={t["attack_recall"]:.2%}; '
                        f'FPR={t["false_positive_rate"]:.2%}; F1={t["f1"]:.2%}. '
                        f'No real sensor placement inferred.')
    except (OSError,ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,json.JSONDecodeError) as e:
        return 'FAIL',f'Supervised evidence invalid: {type(e).__name__}: {e}'


def check_overlay(root):
    folder=root/'results/E16_supervised_overlay'; mf=folder/'manifest.json'
    if not mf.exists():return 'PENDING','E16 supervised detector has not been replayed through the TCP overlay'
    try:
        m=json.loads(mf.read_text('utf8'))
        if (m['experiment_id']!='E16_supervised_observed_overlay' or
            m['physical_network_validation'] is not False or m['labels_sent_in_frames'] is not False):
            return 'FAIL','Invalid physical validation or ground-truth-leakage claim'
        src=root/'results/E16_supervised_ids';dm=src/'manifest.json'
        if hash_file(dm)!=m['model_manifest_sha256'] or hash_file(src/'model.joblib')!=m['model_sha256']:
            return 'FAIL','Overlay detector differs from fitted E16 model'
        if any(hash_file(Path(p))!=digest for p,digest in m['friday_source_sha256'].items()):
            return 'FAIL','Friday source CSVs unavailable or mismatched'
        if hash_file(folder/'summary.csv')!=m['summary_sha256'] or hash_file(folder/'visibility_vs_detection.png')!=m['plot_sha256']:
            return 'FAIL','Overlay summary or plot hash mismatch'
        if set(m['per_topology'])!={'Aarnet','Geant2012','Garr201201'}:
            return 'FAIL','Expected all three Topology Zoo networks'
        all_summary=rows(folder/'summary.csv')
        if len(all_summary)!=12:return 'FAIL','Expected four placements on each of three topologies'
        for topo,source in m['per_topology'].items():
            directory=folder/topo
            if any(hash_file(directory/n)!=digest for n,digest in source['sha256'].items()):
                return 'FAIL',f'{topo} trace data modified'
            rm=json.loads((directory/'route_manifest.json').read_text('utf8'))
            topofile=root/'data/topologies'/f'{topo}_derived.json'
            if hash_file(topofile)!=rm['source_graph_sha256']:
                return 'FAIL',f'{topo} source graph changed'
            graph=json.loads(topofile.read_text('utf8'))
            edges={frozenset((str(a),str(b))) for a,b in graph['edges']}
            routes={int(fid):tuple(route) for fid,route in rm['routes'].items()}
            if set(routes)!=set(range(m['flow_count'])):
                return 'FAIL',f'{topo} incomplete flow IDs'
            for route in routes.values():
                if len(route)<2 or any(frozenset((str(a),str(b))) not in edges for a,b in zip(route,route[1:])):
                    return 'FAIL',f'{topo} route not supported by graph edges'
            hops=rows(directory/'hop_observations.csv')
            by_flow=defaultdict(list)
            for h in hops:by_flow[int(h['flow_id'])].append(h)
            if len(hops)!=source['hop_receipts'] or set(by_flow)!=set(routes):
                return 'FAIL',f'{topo} receipts incomplete'
            for fid,route in routes.items():
                obs=sorted(by_flow[fid],key=lambda x:int(x['hop']))
                if tuple(r['node'] for r in obs)!=route or [int(x['hop']) for x in obs]!=list(range(len(route))) or len({r['feature_sha256'] for r in obs})!=1:
                    return 'FAIL',f'{topo} relay receipt mismatch for flow {fid}'
            places={k:set(v) for k,v in rm['sensor_placements'].items()}
            flowrows=rows(directory/'per_flow_results.csv')
            alerts=rows(directory/'sensor_observations_and_alerts.csv')
            events=defaultdict(list)
            for a in alerts:
                key=(a['method'],int(a['flow_id']))
                if not 0<=float(a['attack_probability'])<=1 or a['alert'] not in ('0','1'):
                    return 'FAIL',f'{topo} invalid model probability'
                events[key].append(a)
            if len(flowrows)!=m['flow_count']*4:
                return 'FAIL',f'{topo} per-flow records missing'
            confusion=defaultdict(lambda:defaultdict(int))
            seen=set()
            for row in flowrows:
                method=row['method'];fid=int(row['flow_id']);key=(method,fid)
                if key in seen or method not in places or fid not in routes:
                    return 'FAIL',f'{topo} duplicate/unknown observed flow'
                seen.add(key)
                sensors=set(routes[fid]) & places[method]
                received=events[key]
                if set(a['sensor_node'] for a in received)!=sensors or len(received)!=len(sensors):
                    return 'FAIL',f'{topo} sensor event does not match recorded route'
                visible=bool(sensors);alert=any(a['alert']=='1' for a in received)
                truth=bool(int(row['truth_attack']))
                if bool(int(row['visible']))!=visible or bool(int(row['alert']))!=alert:
                    return 'FAIL',f'{topo} visibility/alert flag inconsistent'
                confusion[method]['tp' if truth and alert else 'fn' if truth else 'fp' if alert else 'tn']+=1
            for r in rows(directory/'summary.csv'):
                c=confusion[r['method']]
                if any(int(r[k])!=c[v] for k,v in [('true_positives','tp'),('false_positives','fp'),('true_negatives','tn'),('false_negatives','fn')]):
                    return 'FAIL',f'{topo} confusion counts differ'
                if int(r['attacks_missed_route'])+int(r['attacks_missed_detector'])+int(r['true_positives'])!=m['flows_per_class']:
                    return 'FAIL',f'{topo} false negatives do not reconcile'
        return 'PASS','E16 Friday flow-feature relay receipts and per-sensor supervised alerts verified on three localhost overlays. NOT live physical-network deployment.'
    except (OSError,ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,json.JSONDecodeError) as e:
        return 'FAIL',f'Supervised overlay evidence invalid: {type(e).__name__}: {e}'


def check_iforest_reference(root):
    folder=root/'results/E16_supervised_ids'; f=folder/'iforest_friday_reference.json'
    if not f.is_file():
        return 'PENDING','Optional matched-Friday Isolation Forest baseline not executed'
    try:
        m=json.loads(f.read_text('utf8'))
        source=json.loads((folder/'manifest.json').read_text('utf8'))
        if (m['experiment_id']!='E16_monday_IsolationForest_friday_reference' or
            m['no_friday_training_or_threshold_selection'] is not True or
            m['physical_topology_validation'] is not False or
            m['features']!=source['feature_names'] or
            m['model_manifest_sha256']!=hash_file(folder/'manifest.json')):
            return 'FAIL','Isolation Forest comparator training or feature lineage inconsistent'
        for path,digest in m['friday_source_sha256'].items():
            if hash_file(Path(path))!=digest or source['source_sha256'][path]!=digest:
                return 'FAIL','Isolation Forest and RF did not assess identical Friday original CSVs'
        d=m['friday_metrics']; rf=source['friday_test_metrics']
        if d['observations']!=rf['observations'] or d['attack_flows']!=rf['attack_flows']:
            return 'FAIL','Different Friday test denominators across detectors'
        return 'PASS',(f'Matched-Friday IF recall {d["attack_recall"]:.2%}, '
                       f'F1 {d["f1"]:.2%}, FPR {d["false_positive_rate"]:.2%}; '
                       f'RF recall {rf["attack_recall"]:.2%}, F1 {rf["f1"]:.2%}, '
                       f'FPR {rf["false_positive_rate"]:.2%}. These are flow-level, not physical placements.')
    except (OSError,ValueError,TypeError,KeyError,ZeroDivisionError,json.JSONDecodeError) as e:
        return 'FAIL',f'Matched-Friday baseline evidence invalid: {type(e).__name__}: {e}'


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project-root',type=Path,default=ROOT)
    a=p.parse_args(argv)
    statuses=[]
    for title,fn in [('E16 supervised IDS',check_detector),('E16 matched-Friday Isolation Forest',check_iforest_reference),('E16 supervised overlay',check_overlay)]:
        status,reason=fn(a.project_root);statuses.append(status)
        print(f'{status:<8} {title}: {reason}')
    print('LIMITATION Live provider network deployment: NOT PERFORMED / not implied by software evidence.')
    return int('FAIL' in statuses)

if __name__=='__main__':raise SystemExit(main())
