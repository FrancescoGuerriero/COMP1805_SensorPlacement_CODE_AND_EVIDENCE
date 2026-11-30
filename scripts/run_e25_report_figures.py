#!/usr/bin/env python3
"""Generate reproducible synthesis charts from archived E25 evidence and E16 terminal metrics.

E16 values originate from the student's genuine-data terminal output; the CIC CSVs
are not redistributed. Figure explicitly notes that provenance.
"""
from __future__ import annotations
import csv,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import networkx as nx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from sensorplacement.topology import load_topology
OUT=ROOT/'report/figures'
OUT.mkdir(parents=True,exist_ok=True)

fig,ax=plt.subplots(figsize=(9.7,5.2))
metric=['Attack recall','F1 score','False-positive rate','ROC AUC']
rf=[46.29,61.40,3.12,91.60]
iso=[28.21,39.85,9.33,66.26]
xs=list(range(4))
ax.bar([x-.19 for x in xs],iso,.37,label='Isolation Forest')
ax.bar([x+.19 for x in xs],rf,.37,label='Random Forest')
ax.set_xticks(xs,metric);ax.set_ylabel('Percent, with ROC AUC ×100')
ax.set_ylim(0,105);ax.grid(alpha=.18,axis='y');ax.legend(loc='upper left')
ax.set_title('E16: same-Friday CIC-IDS2017 flow-classification comparison')
fig.text(.5,.01,'Data: user-supplied E16 terminal logs; raw Friday data not included in downloadable archive.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.035,1,1));fig.savefig(OUT/'e16_matched_friday.png',dpi=190);plt.close(fig)

names=['Nsfnet','Canerie','Janetbackbone'];fig,axes=plt.subplots(1,3,figsize=(13,4.6))
for ax,name in zip(axes,names):
    g,_=load_topology(ROOT/'data/topologies'/f'{name}_derived.json')
    layout=nx.spring_layout(g,seed=125,iterations=80)
    nx.draw_networkx_edges(g,layout,ax=ax,width=.75,alpha=.45)
    nx.draw_networkx_nodes(g,layout,ax=ax,node_size=60)
    ax.set_title(f'{name}: {g.number_of_nodes()} nodes, {g.number_of_edges()} links')
    ax.axis('off')
fig.suptitle('E25: previously unused historical Topology Zoo graph extracts')
fig.text(.5,.01,'Links are historical; entries/targets, intrusion routes and outage scenarios are hypothetical.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.04,1,.94));fig.savefig(OUT/'e25_new_topologies.png',dpi=190);plt.close(fig)

p=ROOT/'results/E25_out_of_distribution'
rows=list(csv.DictReader((p/'paired_bootstrap.csv').open()))
chosen=[next(r for r in rows if r['topology']==name and r['left']=='GA_r1' and r['right']=='GA_nominal_costmatched' and r['metric']=='test_minimum') for name in names]
mean=[float(r['difference'])*100 for r in chosen];lower=[float(r['ci_low'])*100 for r in chosen];upper=[float(r['ci_high'])*100 for r in chosen]
fig,ax=plt.subplots(figsize=(8.8,4.7))
ax.axvline(0,linewidth=.9,linestyle='--')
for i, (m,lo,hi) in enumerate(zip(mean,lower,upper)):
    ax.plot([lo,hi],[i,i],linewidth=2)
    ax.plot(m,i,marker='o',markersize=7)
ax.set_yticks(range(len(names)),names);ax.invert_yaxis()
ax.set_xlabel('Robust GA − cost-matched nominal GA (percentage points)')
ax.set_title('E25: held-out worst-case coverage, paired seed bootstrap intervals')
ax.grid(alpha=.17,axis='x')
fig.text(.5,.015,'Exploratory 95% intervals across 15 random seeds; fixed synthetic scenarios, no multiple-comparison correction.',ha='center',fontsize=8)
fig.tight_layout(rect=(0,.055,1,1));fig.savefig(OUT/'e25_paired_differences.png',dpi=190);plt.close(fig)
print('Figure outputs:',*(str(f) for f in sorted(OUT.glob('*.png'))),sep='\n')
