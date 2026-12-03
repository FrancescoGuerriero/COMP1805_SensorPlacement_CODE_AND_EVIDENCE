"""E28: out-of-time calibration of externally sourced, independently documented link outages.

Input is a time-stamped series of observations including *non-failure* intervals.
No historical failure frequencies are derived from the Topology Zoo graph itself.
No random synthetic events are silently generated.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from sensorplacement.topology import load_topology


def read_observations(path:Path,graph):
    required={"timestamp_utc","link_u","link_v","failed","source_id"}
    with path.open(newline="",encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream)
        if not reader.fieldnames or not required<=set(reader.fieldnames):
            raise ValueError("Outage CSV missing required fields")
        records=list(reader)
    if len(records)<6: raise ValueError("At least six observation intervals required")
    bylink=defaultdict(list)
    keys=set()
    for row in records:
        if row["failed"] not in ("0","1"):
            raise ValueError("failed must be 0/1")
        u,v=row["link_u"],row["link_v"]
        if not graph.has_edge(u,v) or u==v:
            raise ValueError("Unknown network link: "+u+" / "+v)
        if not row["source_id"].strip():
            raise ValueError("Every observation requires independently documented source_id")
        try:
            stamp=datetime.fromisoformat(row["timestamp_utc"].replace("Z","+00:00"))
        except ValueError as exc:
            raise ValueError("Invalid timestamp_utc") from exc
        if stamp.tzinfo is None or stamp.utcoffset()!=timezone.utc.utcoffset(stamp):
            raise ValueError("timestamp_utc must include UTC timezone")
        edge=tuple(sorted((u,v)))
        key=(stamp,edge)
        if key in keys:raise ValueError("Duplicate time/link observation")
        keys.add(key)
        bylink[edge].append((stamp,int(row["failed"])))
    if len(bylink)<1:raise ValueError("No link observations")
    # Missing time intervals or unobserved edges are not silently treated as healthy.
    return bylink,len(records)


def score(rows:list[tuple[datetime,int]],train_ratio:float):
    items=sorted(rows)
    split=int(len(items)*train_ratio)
    if split<2 or len(items)-split<2:
        raise ValueError("At least two training and two held-out intervals per observed link required")
    train,test=items[:split],items[split:]
    if train[-1][0]>=test[0][0]:
        raise ValueError("Time overlap between train and held-out intervals")
    failures=sum(flag for _,flag in train)
    p=(failures+1)/(len(train)+2)  # Explicit Laplace smoothing: Beta(1,1)
    heldout=[flag for _,flag in test]
    brier=sum((p-y)**2 for y in heldout)/len(heldout)
    baseline=sum(flag for _,flag in train)/len(train)
    base_brier=sum((baseline-y)**2 for y in heldout)/len(heldout)
    return {
        "train_intervals":len(train),"test_intervals":len(test),
        "train_failure_count":failures,"test_failure_count":sum(heldout),
        "probability_laplace":p,"train_frequency_baseline":baseline,
        "test_failure_frequency":sum(heldout)/len(test),
        "heldout_brier":brier,"baseline_heldout_brier":base_brier,
        "train_ends":train[-1][0].isoformat(),"test_begins":test[0][0].isoformat(),
    }


def evaluate(source:Path,topology:Path,train_ratio:float=.7):
    if not .5<=train_ratio<=.85:raise ValueError("train_ratio must be in [0.5,0.85]")
    graph,meta=load_topology(topology)
    records,n=read_observations(source,graph)
    metrics=[]
    for edge,rows in sorted(records.items()):
        result=score(rows,train_ratio)
        metrics.append({"link_u":edge[0],"link_v":edge[1],**result})
    weighted=lambda key:sum(r[key]*r["test_intervals"] for r in metrics)/sum(r["test_intervals"] for r in metrics)
    return {
        "stage":"E28","status":"EXTERNAL_OBSERVATION_CALIBRATION",
        "input_observation_rows":n,"observed_links":len(metrics),
        "total_topology_links":graph.number_of_edges(),
        "time_split_ratio":train_ratio,"heldout_brier":weighted("heldout_brier"),
        "heldout_baseline_brier":weighted("baseline_heldout_brier"),
        "per_link":metrics,
        "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
        "topology_sha256":hashlib.sha256(topology.read_bytes()).hexdigest(),
        "limitations":("Data provenance and representativeness require external audit. "
                       "Only explicitly observed link/interval records are evaluated. "
                       "Failure probability calibration does not establish sensor placement efficacy; "
                       "independent held-out sensor placement experiments remain future work.")
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--outages",type=Path,required=True)
    p.add_argument("--topology",type=Path,default=ROOT/"data/topologies/Abilene_derived.json")
    p.add_argument("--train-ratio",type=float,default=.7)
    p.add_argument("--output",type=Path,default=ROOT/"results/E28_empirical_failures")
    args=p.parse_args()
    result=evaluate(args.outages,args.topology,args.train_ratio)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"calibration.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="per_link"},indent=2))


if __name__=="__main__":main()
