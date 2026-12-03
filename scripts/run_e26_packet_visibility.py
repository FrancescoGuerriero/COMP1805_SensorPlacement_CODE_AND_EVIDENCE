"""E26: audit measured packet visibility from *real* packet-capture files.

This stage NEVER generates substitute packet observations. A manifest with verified
event IDs and source/target paths plus sensor-specific PCAPs is mandatory.
A local tshark installation is required. No privileged capture is performed here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sensorplacement.topology import load_topology

EVENT_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_manifest(path: Path, graph):
    """Required columns: event_id,entry,target,path_nodes,label.

    path_nodes is a semicolon-separated, externally recorded ordered route.
    This is NOT inferred from the topology and cannot establish the real route
    without independently validated routing evidence.
    """
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"event_id", "entry", "target", "path_nodes", "label"}
        if not reader.fieldnames or not required <= set(reader.fieldnames):
            raise ValueError("Missing manifest columns: " + ", ".join(sorted(required)))
        rows = list(reader)
    if not rows:
        raise ValueError("Packet event manifest is empty")
    seen = set()
    for row in rows:
        event_id = row["event_id"].strip()
        nodes = [n.strip() for n in row["path_nodes"].split(";")]
        if not EVENT_ID.fullmatch(event_id) or event_id in seen:
            raise ValueError("Invalid or duplicated event_id: " + event_id)
        seen.add(event_id)
        if (len(nodes) < 2 or any(n not in graph for n in nodes)
            or nodes[0] != row["entry"] or nodes[-1] != row["target"]
            or any(not graph.has_edge(a, b) for a,b in zip(nodes,nodes[1:]))):
            raise ValueError("Invalid recorded path for event " + event_id)
        if row["label"] not in ("attack", "benign"):
            raise ValueError("label must be attack or benign")
        row["event_id"] = event_id
        row["path_nodes"] = nodes
    return rows


def payload_ids(capture: Path, tshark: str = "tshark") -> set[str]:
    """Extract event_id when the *whole* UDP payload is its ASCII token.

    Never use a regex over a packet dump: bytes must match the exact token,
    preventing accidental matching of unrelated payloads.
    """
    command = [tshark, "-r", str(capture), "-Y", "udp.payload",
               "-T", "fields", "-e", "udp.payload"]
    result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=90)
    ids = set()
    for line in result.stdout.splitlines():
        for field in line.split(","):
            try:
                raw = bytes.fromhex(field.strip().replace(":", ""))
                token = raw.decode("ascii")
                if EVENT_ID.fullmatch(token):
                    ids.add(token)
            except (ValueError, UnicodeError):
                continue
    return ids


def evaluate(manifest: Path, topology: Path, captures: dict[str, Path],
             *, extractor=payload_ids) -> tuple[list[dict], dict]:
    if not captures:
        raise ValueError("At least one real capture must be supplied")
    graph, _ = load_topology(topology)
    if any(node not in graph for node in captures):
        raise ValueError("Capture sensor not in topology")
    if any(not path.is_file() or not path.stat().st_size for path in captures.values()):
        raise ValueError("All capture files must exist and be nonempty")
    events = parse_manifest(manifest, graph)
    observed = {node: extractor(path) for node, path in captures.items()}
    known = {e["event_id"] for e in events}
    unknown = set().union(*observed.values()) - known
    if unknown:
        raise ValueError("Unregistered event IDs in capture files: " + ", ".join(sorted(unknown)[:5]))
    rows = []
    for event in events:
        expected = sorted(set(event["path_nodes"]) & set(captures))
        actual = sorted(node for node, ids in observed.items() if event["event_id"] in ids)
        rows.append({
            "event_id": event["event_id"], "label": event["label"],
            "predicted_visible": int(bool(expected)),
            "measured_visible": int(bool(actual)),
            "expected_sensors": ";".join(expected),
            "observed_sensors": ";".join(actual),
            "unexpected_sensor_receipt": int(bool(set(actual)-set(expected))),
        })
    agreement = sum(r["predicted_visible"] == r["measured_visible"] for r in rows)
    unexpected = sum(r["unexpected_sensor_receipt"] for r in rows)
    meta = {
        "stage": "E26", "status": "MEASURED_PACKET_CAPTURE_ANALYSIS",
        "events": len(rows), "visibility_agreement": agreement/len(rows),
        "unexpected_sensor_receipts": unexpected,
        "topology_sha256": digest(topology),
        "manifest_sha256": digest(manifest),
        "capture_sha256": {node:digest(path) for node,path in sorted(captures.items())},
        "limitations": ("A manifest-recorded route is not proof of an actual routed path. "
                        "Packet presence is not equivalent to IDS detection. "
                        "Capture provenance and routing configuration require independent verification."),
    }
    return rows,meta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--topology",type=Path,default=ROOT/"data/topologies/Abilene_derived.json")
    p.add_argument("--events",type=Path,required=True)
    p.add_argument("--capture",action="append",required=True,metavar="NODE=CAPTURE.pcap")
    p.add_argument("--output",type=Path,default=ROOT/"results/E26_packet_visibility")
    args=p.parse_args()
    capture_map={}
    for item in args.capture:
        if "=" not in item: p.error("--capture must use NODE=CAPTURE.pcap")
        node,name=item.split("=",1)
        if node in capture_map or not node: p.error("Duplicate/blank capture sensor")
        capture_map[node]=Path(name)
    if not shutil.which("tshark"):
        p.error("tshark not found; install Wireshark/TShark and ensure it is on PATH")
    rows,meta=evaluate(args.events,args.topology,capture_map)
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/"observations.csv").open("w",newline="",encoding="utf-8") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (args.output/"manifest.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    print(json.dumps(meta,indent=2))


if __name__=="__main__": main()
