#!/usr/bin/env python3
"""Documented extracts from the Internet Topology Zoo historical GMLs.
Reproducible one-time creation of undirected graph JSON. The listed SHA are
GitHub blob IDs of the upstream GML, not hashes of these derived JSONs.
Source: https://github.com/mroughan/InternetTopologyZoo/tree/main/gml
"""
from pathlib import Path
import json
from networkx import Graph, is_connected
ROOT=Path(__file__).resolve().parents[1]
SOURCES={
'Nsfnet':{
 'sha':'40686c419bb701e36709c91b71e35d3fa4bc47be',
 'labels':['SEQSUINET, Rice University, Houston','Jon Von Neumann Center, Princeton, NJ','SURANET, Georgia Tech, Atlanta','Pittsburgh Supercomputer Center','Cornell Theory Center, Ithaca NY','NorthWestNet, Seattle','BARRnet, Palo Alto','San Diego Supercomputer Center','Westnet, Salt Lake City','NCAR, Boulder','MIDnet, Lincoln, NE','NCSA, University of Illinois, Champaign','Merit Univ of Michigan, Ann Arbor'],
 'edges':[(0,2),(0,11),(0,7),(1,2),(1,4),(3,12),(4,12),(5,9),(5,6),(6,12),(6,7),(8,9),(9,11),(10,11),(11,12)]},
'Canerie':{
 'sha':'22610294be2b28b0d699697d5159a81ac134e95f',
 'labels':['Thunder Bay','Chicago','Regina','Winnipeg','Ottawa','Montreal','Windsor/Detroit','Toronto','Fredericton','Charlottetown','Asie-Pacifique','Boston','Asia-Pacific','Amerique du Nord et Amerique du Sud','Europe','New York',"St John\'s",'Halifax','North and South America','Europe and other countries','Europe et autres pays','Europe and other countries','Calgary','Saskatoon','Whitehorse','Yellowknife','Edmonton','Kamloops','Kelowna','Vancouver','Victoria','Seattle'],
 'edges':[(0,3),(0,7),(1,3),(1,6),(1,13),(1,18),(1,19),(1,22),(1,31),(2,3),(2,22),(3,7),(3,22),(3,23),(4,5),(4,7),(5,8),(5,17),(5,11),(6,7),(7,15),(8,9),(9,17),(10,31),(11,15),(12,31),(14,16),(15,17),(15,20),(15,21),(16,17),(22,27),(22,26),(23,26),(24,26),(25,26),(27,28),(27,29),(29,30),(29,31),(30,31)]},
'Janetbackbone':{
 'sha':'cb7e0c2f636e81a431d4ab9022fbf7c5aca14b96',
 'labels':['TVN','SWERN','MidMAN','WREN','LMN','EastNet','LeNSE','Kentish MAN','EMMAN','Dublin','Sco-locate','Reading','Leeds','Warrington','Glasgow','Telehouse','Telecity','London','Bristol','C&NLMAN','NIRAN','UHIMI','AbMAN','FaTMAN','EaStMAN','Clydenet','NorMAN','YHMAN','NNW'],
 'edges':[(0,11),(0,4),(1,18),(1,3),(2,12),(2,13),(3,11),(4,17),(5,17),(5,12),(6,17),(6,18),(7,17),(7,11),(8,17),(8,12),(9,20),(9,13),(10,12),(10,14),(11,13),(11,16),(11,18),(12,13),(12,17),(12,23),(12,24),(12,26),(12,27),(13,14),(13,19),(13,28),(14,19),(14,20),(14,21),(14,25),(14,26),(14,28),(15,16),(15,17),(17,18),(21,22),(22,23),(24,25),(27,28)]}}

def generate():
 out=[]
 for name,spec in SOURCES.items():
  graph=Graph();graph.add_nodes_from(range(len(spec['labels'])));graph.add_edges_from(spec['edges'])
  if not is_connected(graph): raise AssertionError(f'Disconnected {name}')
  data={'name':name,'source':f'https://github.com/mroughan/InternetTopologyZoo/blob/main/gml/{name}.gml',
        'upstream_github_blob_sha':spec['sha'],'source_type':'Internet Topology Zoo historical operator topology',
        'transformation':'GML node IDs and labels, undirected simple links; geographical and nonessential attributes omitted',
        'original_node_count':len(spec['labels']),'original_edge_records':len(spec['edges']),
        'nodes':[{'id':str(i),'label':label} for i,label in enumerate(spec['labels'])],
        'edges':[[str(u),str(v)] for u,v in spec['edges']]}
  p=ROOT/'data/topologies'/f'{name}_derived.json';p.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
  out.append((name,graph.number_of_nodes(),graph.number_of_edges(),str(p)))
 return out

if __name__=='__main__':
 for row in generate():print(*row)
