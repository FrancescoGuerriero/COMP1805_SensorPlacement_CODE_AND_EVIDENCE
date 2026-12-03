"""E26 optional Linux network-namespace packet-capture harness.

Requires Linux root, iproute2, tcpdump and Python; suitable for a disposable
isolated lab VM. Creates veth-connected node namespaces, installs explicit
routes along a user-chosen path and transmits distinct UDP probe event IDs.
This does not emulate an operational provider network or run an IDS.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from sensorplacement.topology import load_topology


def execute(*args):
    subprocess.run(args,check=True,stdout=subprocess.DEVNULL)


def run_lab(topology:Path,path:list[str],sensors:list[str],out:Path,events:int=8):
    if platform.system()!="Linux" or os.geteuid()!=0:
        raise RuntimeError("Linux root (e.g. isolated lab VM) is required")
    for name in ("ip","tcpdump","python3"):
        if not shutil.which(name):raise RuntimeError("Missing program: "+name)
    if not 1<=events<=100:raise ValueError("event count must be 1–100")
    graph,meta=load_topology(topology)
    if (len(path)<2 or len(set(path))!=len(path)
        or any(n not in graph for n in path)
        or any(not graph.has_edge(a,b) for a,b in zip(path,path[1:]))):
        raise ValueError("Path must be a simple, valid connected graph route")
    if not sensors or len(set(sensors))!=len(sensors) or any(n not in graph for n in sensors):
        raise ValueError("Sensors must be distinct existing graph nodes")
    if graph.number_of_nodes()>100 or graph.number_of_edges()>250:
        raise ValueError("Lab restricted to at most 100 nodes and 250 links")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Output folder must be new or empty")
    out.mkdir(parents=True,exist_ok=True)
    nodes=list(graph.nodes)
    node_index={n:i for i,n in enumerate(nodes)}
    namespace={n:"sp26_"+str(i) for i,n in enumerate(nodes)}
    lo_address={n:"10.250."+str(i//250)+"."+str(i%250+1) for i,n in enumerate(nodes)}
    neighbors={}
    allocated=[]
    capture_proc=[]
    receiver=None
    try:
        for n in nodes:
            ns=namespace[n]
            execute("ip","netns","add",ns)
            allocated.append(ns)
            execute("ip","netns","exec",ns,"ip","link","set","lo","up")
            execute("ip","netns","exec",ns,"ip","addr","add",lo_address[n]+"/32","dev","lo")
            execute("ip","netns","exec",ns,"sysctl","-q","-w","net.ipv4.ip_forward=1")
        link_count={n:0 for n in nodes}
        for i,(a,b) in enumerate(graph.edges):
            va="v26_"+str(i)+"a";vb="v26_"+str(i)+"b"
            ia="eth"+str(link_count[a]);ib="eth"+str(link_count[b])
            link_count[a]+=1;link_count[b]+=1
            execute("ip","link","add",va,"type","veth","peer","name",vb)
            execute("ip","link","set",va,"netns",namespace[a])
            execute("ip","link","set",vb,"netns",namespace[b])
            execute("ip","netns","exec",namespace[a],"ip","link","set",va,"name",ia)
            execute("ip","netns","exec",namespace[b],"ip","link","set",vb,"name",ib)
            a_ip=f"10.120.{i}.1";b_ip=f"10.120.{i}.2"
            execute("ip","netns","exec",namespace[a],"ip","addr","add",a_ip+"/30","dev",ia)
            execute("ip","netns","exec",namespace[b],"ip","addr","add",b_ip+"/30","dev",ib)
            execute("ip","netns","exec",namespace[a],"ip","link","set",ia,"up")
            execute("ip","netns","exec",namespace[b],"ip","link","set",ib,"up")
            neighbors[a,b]=(ia,b_ip);neighbors[b,a]=(ib,a_ip)
        target=path[-1]
        for a,b in zip(path,path[1:]):
            interface,next_ip=neighbors[a,b]
            execute("ip","netns","exec",namespace[a],"ip","route","replace",
                    lo_address[target]+"/32","via",next_ip,"dev",interface)
        for n in sensors:
            capture=out/("sensor_"+str(node_index[n])+".pcap")
            proc=subprocess.Popen(["ip","netns","exec",namespace[n],"tcpdump",
               "-i","any","-s","0","-U","-w",str(capture),
               "udp and port 46260"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            capture_proc.append((n,capture,proc))
        receive_code=("import socket,sys\n"
                      "s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)\n"
                      "s.bind((sys.argv[1],46260));s.settimeout(9)\n"
                      "try:\n"
                      "  for i in range(int(sys.argv[2])): s.recvfrom(2048)\n"
                      "except socket.timeout: pass\n"
                      "finally: s.close()\n")
        receiver=subprocess.Popen(["ip","netns","exec",namespace[target],"python3","-c",
             receive_code,lo_address[target],str(events)],
             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        time.sleep(1.0)
        if any(proc.poll() is not None for _,_,proc in capture_proc):
            raise RuntimeError("tcpdump exited unexpectedly; verify kernel capture permissions")
        send_code=("import socket,sys,time\n"
                   "s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)\n"
                   "s.sendto(sys.argv[2].encode('ascii'),(sys.argv[1],46260))\n"
                   "s.close()\n")
        event_rows=[]
        for i in range(events):
            token=f"E26{node_index[path[0]]:03d}{i:06d}"
            execute("ip","netns","exec",namespace[path[0]],"python3","-c",
                    send_code,lo_address[target],token)
            event_rows.append({"event_id":token,"entry":path[0],"target":target,
                               "path_nodes":";".join(path),"label":"benign"})
            time.sleep(.1)
        time.sleep(.8)
    finally:
        if receiver and receiver.poll() is None:
            receiver.terminate()
            try:receiver.wait(timeout=3)
            except subprocess.TimeoutExpired:receiver.kill()
        for _,_,proc in capture_proc:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=4)
                except subprocess.TimeoutExpired:proc.kill()
        for ns in reversed(allocated):
            subprocess.run(["ip","netns","del",ns],capture_output=True)
    with (out/"events.csv").open("w",newline="",encoding="utf-8") as file:
        writer=csv.DictWriter(file,fieldnames=["event_id","entry","target","path_nodes","label"])
        writer.writeheader();writer.writerows(event_rows)
    provenance={
        "stage":"E26","status":"LAB_PACKET_CAPTURE_REQUIRES_INDEPENDENT_VERIFICATION",
        "model":"Explicit Linux namespace veth routes, UDP probes; no attacks or IDS used",
        "node_to_namespace":namespace,"loopback_addresses":lo_address,
        "source":path[0],"target":target,"path":path,
        "sensors":{n:str(c) for n,c,_ in capture_proc},
        "event_count":events,
        "topology_sha256":hashlib.sha256(topology.read_bytes()).hexdigest(),
        "notes":"A configured route is not independent proof of traversal; inspect packet captures, tcpdump statistics and routes. All emitted probes are benign."
    }
    (out/"capture_provenance.json").write_text(json.dumps(provenance,indent=2),encoding="utf-8")
    return provenance


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--topology",type=Path,default=ROOT/"data/topologies/Abilene_derived.json")
    p.add_argument("--path",required=True,help="Comma-separated node IDs in a valid graph path")
    p.add_argument("--sensors",required=True,help="Comma-separated node IDs to capture")
    p.add_argument("--events",type=int,default=8)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=run_lab(args.topology,args.path.split(","),args.sensors.split(","),args.output,args.events)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
