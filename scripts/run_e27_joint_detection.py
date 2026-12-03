"""E27: verify alert-to-ground-truth detection using E26 observed packet IDs.

Accepts only explicit event-level alert exports; never assumes Suricata's native
EVE JSON contains a ground-truth event_id. Integration requires a separately
verified enrichment pipeline linking network flows, packet IDs and IDS alerts.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def read_csv(path: Path, fields: set[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream)
        if not reader.fieldnames or not fields <= set(reader.fieldnames):
            raise ValueError(f"{path}: required fields {sorted(fields)}")
        return list(reader)


def divide(num: int, den: int) -> float | None:
    return num/den if den else None


def evaluate(events_path: Path, observations_path: Path, alerts_path: Path):
    """Alerts CSV schema: event_id,sensor_id,alert (0 or 1).

    Rows are explicit mappings from the detector's event/flow log to the
    experimental event_id. Native IDS alert records do not supply this by default.
    """
    events=read_csv(events_path,{"event_id","label"})
    observations=read_csv(observations_path,{"event_id","measured_visible","observed_sensors"})
    alerts=read_csv(alerts_path,{"event_id","sensor_id","alert"})
    if not events or not observations: raise ValueError("Input event/observation ledger is empty")
    truth={}
    for e in events:
        eid=e["event_id"]
        if eid in truth or e["label"] not in ("attack","benign"):
            raise ValueError("Invalid or repeated ground-truth event")
        truth[eid]=e["label"]=="attack"
    observations_by_id={}
    for row in observations:
        eid=row["event_id"]
        if eid not in truth or eid in observations_by_id or row["measured_visible"] not in ("0","1"):
            raise ValueError("Invalid or repeated capture observation ID")
        sensors=set(filter(None,row["observed_sensors"].split(";")))
        if (row["measured_visible"]=="1")!=bool(sensors):
            raise ValueError("Capture visibility and sensor list disagree")
        observations_by_id[eid]=sensors
    if set(observations_by_id)!=set(truth):
        raise ValueError("Capture ledger must cover every ground-truth event")
    detections=set()
    alert_pairs=set()
    for row in alerts:
        eid,sensor,flag=row["event_id"],row["sensor_id"],row["alert"]
        if eid not in truth or flag not in ("0","1") or (eid,sensor) in alert_pairs:
            raise ValueError("Unknown, duplicate or invalid alert record")
        if sensor not in observations_by_id[eid]:
            raise ValueError("Alert sensor never observed this event: "+eid+"/"+sensor)
        alert_pairs.add((eid,sensor))
        if flag=="1": detections.add(eid)
    tp=sum(truth[eid] and eid in detections for eid in truth)
    fp=sum(not truth[eid] and eid in detections for eid in truth)
    fn=sum(truth[eid] and eid not in detections for eid in truth)
    tn=sum(not truth[eid] and eid not in detections for eid in truth)
    vtp=sum(truth[eid] and bool(observations_by_id[eid]) for eid in truth)
    metrics={
        "tp":tp,"fp":fp,"fn":fn,"tn":tn,
        "precision":divide(tp,tp+fp),"attack_recall":divide(tp,tp+fn),
        "f1":divide(2*tp,2*tp+fp+fn),"false_positive_rate":divide(fp,fp+tn),
        "attack_visibility_recall":divide(vtp,sum(truth.values())),
        "alerts_linked":len(detections),"events":len(truth),
    }
    result={
        "stage":"E27", "status":"LINKED_IDS_ALERT_EVALUATION",
        "metrics":metrics,
        "input_sha256":{name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in
                        [("events",events_path),("observations",observations_path),("alerts",alerts_path)]},
        "limitations":("Event-to-alert linkage must be independently verified using detector flow IDs, "
                       "timestamps, 5-tuples and capture traces. This evaluation does not independently "
                       "prove that the provided alerts originate from a real IDS.")
    }
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--events",type=Path,required=True)
    p.add_argument("--observations",type=Path,required=True)
    p.add_argument("--alerts",type=Path,required=True)
    p.add_argument("--output",type=Path,default=Path("results/E27_joint_ids"))
    args=p.parse_args()
    result=evaluate(args.events,args.observations,args.alerts)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"metrics.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
