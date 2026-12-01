"""Evidence verifier for E13; never treats a software overlay as a live network."""
from __future__ import annotations
import csv
import hashlib
import json
import math
from pathlib import Path
from collections import defaultdict


def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path):
    with path.open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))


def check_e13(root: Path) -> tuple[str, str]:
    output=root/'results/E13_overlay_validation'
    mf=output/'manifest.json'
    if not mf.is_file():
        return 'WARN', 'No E13 measured overlay trace. Run the E13 runner with original Monday and Tuesday CIC-IDS2017 CSVs.'
    try:
        m=json.loads(mf.read_text('utf-8'))
        if (m.get('experiment_id')!='E13_observed_tcp_overlay' or
            m.get('status')!='measured_localhost_overlay_using_labelled_CIC_flow_features' or
            m.get('physical_topology_validation') is not False or
            m.get('labels_sent_in_tcp_frames') is not False):
            return 'FAIL','E13 manifest contains invalid experiment type or misleading validation claims'
        if len(m['per_topology'])!=3 or set(m['per_topology'])!={'Aarnet','Geant2012','Garr201201'}:
            return 'WARN','E13 measured data are incomplete: require all three source topologies'
        if m['flow_count']<200 or m['flows_per_class']<100:
            return 'WARN','E13 requires at least 100 benign and 100 attack labelled flow records'
        for field, hashname in [('train_file','train_sha256'),('eval_file','eval_sha256')]:
            path=Path(m[field])
            if not path.is_file():
                return 'WARN',f'E13 source data missing: {field} (cannot re-check original inputs)'
            if sha256(path)!=m[hashname]:
                return 'FAIL',f'E13 original dataset hash mismatch for {field}'
        for filename,digest in m.get('top_level_sha256',{}).items():
            if filename not in ('summary.csv','attack_visibility.png','attack_recall.png') or sha256(output/filename)!=digest:
                return 'FAIL',f'E13 overall output file modified: {filename}'
        if set(m.get('top_level_sha256',{}))!={'summary.csv','attack_visibility.png','attack_recall.png'}:
            return 'FAIL','E13 missing documented summary and measured comparison plots'
        for name in ('Aarnet','Geant2012','Garr201201'):
            folder=output/name
            info=m['per_topology'][name]
            if info['flows_delivered']!=m['flow_count'] or info['hop_receipts']<m['flow_count']:
                return 'FAIL',f'E13 {name} flow/hop tally inconsistent'
            for filename, expected in info['sha256'].items():
                path=folder/filename
                if not path.is_file() or sha256(path)!=expected:
                    return 'FAIL',f'E13 {name} evidence file modified or absent: {filename}'
            rm=json.loads((folder/'route_manifest.json').read_text('utf8'))
            derived=root/'data/topologies'/f'{name}_derived.json'
            if sha256(derived)!=rm['source_graph_sha256']:
                return 'FAIL',f'E13 {name} source topology changed'
            source=json.loads(derived.read_text('utf8'))
            edges={frozenset((str(a),str(b))) for a,b in source['edges']}
            routes={int(k):tuple(v) for k,v in rm['routes'].items()}
            if set(routes)!=set(range(m['flow_count'])):
                return 'FAIL',f'E13 {name} incomplete route list'
            for route in routes.values():
                if len(route)<2 or any(frozenset((u,v)) not in edges for u,v in zip(route,route[1:])):
                    return 'FAIL',f'E13 {name} invalid graph route'
            hops=read_csv(folder/'hop_observations.csv')
            receipt_by_id=defaultdict(list)
            for h in hops:
                fid=int(h['flow_id'])
                if fid not in routes or int(h['received_bytes'])<20:
                    return 'FAIL',f'E13 {name} unrecognised or undersized hop receipt'
                receipt_by_id[fid].append(h)
            if len(hops)!=info['hop_receipts'] or set(receipt_by_id)!=set(routes):
                return 'FAIL',f'E13 {name} hop receipt counts inconsistent'
            for fid, route in routes.items():
                observed=sorted(receipt_by_id[fid],key=lambda h:int(h['hop']))
                if ([int(h['hop']) for h in observed]!=list(range(len(route))) or
                    tuple(h['node'] for h in observed)!=route or
                    len({h['feature_sha256'] for h in observed})!=1):
                    return 'FAIL',f'E13 {name} missing or altered hop trace {fid}'
            sensor_events=read_csv(folder/'sensor_observations_and_alerts.csv')
            perflow=read_csv(folder/'per_flow_results.csv')
            summary=read_csv(folder/'summary.csv')
            placements={k:set(v) for k,v in rm['sensor_placements'].items()}
            if set(placements)!={'GA_reference','BPSO_reference','random_search','greedy'}:
                return 'FAIL',f'E13 {name} missing a registered comparison'
            sensors=defaultdict(list)
            for e in sensor_events:
                method=e['method'];fid=int(e['flow_id']); node=e['sensor_node']
                if method not in placements or fid not in routes or node not in placements[method] or node not in routes[fid]:
                    return 'FAIL',f'E13 {name} sensor event not grounded in a recorded relay hop'
                if e['alert'] not in ('0','1') or not math.isfinite(float(e['anomaly_score'])):
                    return 'FAIL',f'E13 {name} invalid anomaly score or alert flag'
                sensors[(method,fid)].append(e)
            if len(sensor_events)!=info['observed_sensor_messages'] or len(perflow)!=m['flow_count']*4:
                return 'FAIL',f'E13 {name} alert/per-flow totals inconsistent'
            truth_by_id={}
            counted={method:{'tp':0,'fp':0,'tn':0,'fn':0} for method in placements}
            seen=set()
            for row in perflow:
                method=row['method'];fid=int(row['flow_id']);key=(method,fid)
                if key in seen or method not in placements or fid not in routes:
                    return 'FAIL',f'E13 {name} unexpected duplicate per-flow result'
                seen.add(key)
                truth=int(row['truth_attack']); visible=int(row['visible']); alert=int(row['alert'])
                if truth not in (0,1) or visible not in (0,1) or alert not in (0,1):
                    return 'FAIL',f'E13 {name} invalid binary flags'
                if fid in truth_by_id and truth_by_id[fid]!=truth:
                    return 'FAIL',f'E13 {name} inconsistent ground truth across methods'
                truth_by_id[fid]=truth
                expected=set(routes[fid]) & placements[method]
                events=sensors[key]
                if (bool(visible)!=bool(expected) or
                    set(row['observed_sensor_nodes'].split(';') if row['observed_sensor_nodes'] else [])!=expected or
                    set(e['sensor_node'] for e in events)!=expected or
                    len(events)!=len(expected) or
                    bool(alert)!=any(e['alert']=='1' for e in events)):
                    return 'FAIL',f'E13 {name} alert/visibility not grounded in measured hops'
                counts=counted[method]
                if truth and alert: counts['tp']+=1
                elif truth: counts['fn']+=1
                elif alert: counts['fp']+=1
                else: counts['tn']+=1
            for row in summary:
                method=row['method']
                if method not in counted:
                    return 'FAIL',f'E13 {name} unsupported method summary'
                c=counted[method]
                for col,k in [('true_positives','tp'),('false_positives','fp'),('true_negatives','tn'),('false_negatives','fn')]:
                    if int(row[col])!=c[k]:
                        return 'FAIL',f'E13 {name} confusion matrix count mismatch'
                recall=c['tp']/(c['tp']+c['fn'])
                fpr=c['fp']/(c['fp']+c['tn'])
                if (not math.isclose(float(row['attack_recall_end_to_end']),recall,abs_tol=1e-10) or
                    not math.isclose(float(row['false_positive_rate']),fpr,abs_tol=1e-10)):
                    return 'FAIL',f'E13 {name} reported IDS performance differs from raw records'
            if len(summary)!=4 or sum(truth_by_id.values())!=m['flows_per_class']:
                return 'FAIL',f'E13 {name} topology summary/ground-truth totals inconsistent'
        return 'PASS',('E13 verified: labelled CIC flow *features* transmitted through 3 measured localhost TCP overlays; '
                       'per-sensor visibility and offline IDS alerts audited. This is software-emulated deployment, '
                       'NOT live provider-network IDS validation.')
    except (OSError,ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,json.JSONDecodeError) as exc:
        return 'FAIL',f'E13 evidence failed verification: {type(exc).__name__}: {exc}'
