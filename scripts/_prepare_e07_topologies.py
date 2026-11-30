"""One-time dataset conversion record from the cited Topology Zoo GraphML files.

The labelled nodes/links below were transcribed from the corresponding
mroughan/InternetTopologyZoo GraphML blobs, retaining every node and each
unique undirected link. The original source has one record per node/edge;
we store compact JSON for use by the E01 loader.
"""
import json
from pathlib import Path

DEST = Path(__file__).resolve().parents[1] / 'data' / 'topologies'

DATASETS = {
'Aarnet': {
 'sha': 'eae22a33e22e504c327a9710fc0325ae0f577b65',
 'labels': 'Sydney1|Brisbane2|Canberra1|Sydney2|Townsville|Cairns|Brisbane1|Rockhampton|Armidale|Hobart|Canberra2|Perth1|Perth2|Adelaide1|Adelaide2|Melbourne1|Melbourne2|Alice Springs|Darwin',
 'edges': '0-10 0-3 0-6 1-3 1-6 2-10 2-15 3-8 3-16 4-5 4-7 6-7 9-16 9-15 11-12 11-13 12-14 13-18 13-14 13-15 14-16 14-17 15-16 17-18',
},
'Geant2012': {
 'sha': 'a61eb6798dae90a000ed2f64a43241a075b05ed3',
 'labels': 'NL|BE|DK|PL|DE|CZ|LU|FR|CH|IT|UA|MD|BG|RO|TR|GR|CY|IL|MT|BY|MK|ME|HU|SK|PT|ES|RS|HR|SL|AT|LT|RU|IS|IE|UK|NO|SE|FI|EE|LV',
 'edges': '0-1 0-2 0-4 0-34 0-30 1-33 2-32 2-35 2-4 2-38 2-36 2-31 3-10 3-19 3-4 3-5 3-30 4-5 4-6 4-8 4-16 4-17 4-29 4-31 5-23 6-7 7-8 7-25 7-34 8-9 8-25 9-25 9-18 9-29 9-15 11-13 12-14 12-20 12-13 12-22 12-15 13-22 13-14 15-29 16-34 17-30 21-27 22-26 22-27 22-23 23-29 24-25 24-34 27-28 28-29 30-39 32-34 33-34 35-36 36-37 38-39',
},
'Garr201201': {
 'sha': '9d6bc6036f9c47f25b0d6dbc0444dd548fc2d87d',
 'labels': 'Svizzera|CA|Global Crossing|GEANT|CA-1|NAMEX|AQ-1|SS|PA-2|Pv-1|RM-1|PG|CZ|TIX|BO|MI-3|VSIX|TS-1|NA|ME|CS|CT|PA|EUMED CONNECT|MIX|Level 3|BO-3|Cogent|FUC|FI|Fi|PD-2|BR|VE|PD|MI-1|TN|MI-2|MI-4|GE|TO|SA|PZ|CB|FRA|AQ|AN|MT|LE|BA|FG|Google|GEANT|BS|TO-PIX|RM-2|CO|Fe|Pv|PI|Ur',
 'edges': '0-35 1-4 2-35 3-37 4-10 4-55 4-7 4-7 5-55 6-45 6-55 6-55 8-22 9-58 9-58 10-44 10-45 10-21 10-55 10-55 11-55 12-20 13-29 14-34 14-35 14-35 14-35 14-46 14-49 14-55 14-57 14-57 14-26 14-29 15-35 15-53 15-37 16-34 17-56 17-34 18-41 18-41 18-43 18-43 18-21 18-55 18-49 19-21 20-21 21-22 21-23 24-37 25-37 27-55 28-55 29-30 29-59 31-33 31-33 31-34 31-34 31-34 32-49 32-49 34-35 34-36 35-37 35-52 35-56 36-37 37-51 37-38 37-39 37-40 37-56 37-55 37-58 37-58 38-56 39-59 40-59 40-54 42-49 44-55 46-60 47-49 48-49 49-50 55-59',
},
}


def main():
    import networkx as nx
    for name, info in DATASETS.items():
        labels = info['labels'].split('|')
        input_links = [tuple(t.split('-')) for t in info['edges'].split()]
        simple = nx.Graph()
        simple.add_nodes_from((str(i), {'label': label}) for i, label in enumerate(labels))
        simple.add_edges_from(input_links)
        # Original GraphML permits parallel links; our optimisation is node-placement
        # on a simple unweighted connectivity graph, so parallel links are collapsed.
        nodes = [{'id': str(i), 'label': label} for i, label in enumerate(labels)]
        edges = [list(e) for e in sorted(simple.edges(), key=lambda x: (int(x[0]), int(x[1])))]
        data = {
            'name': name,
            'source': f'https://github.com/mroughan/InternetTopologyZoo/blob/main/graphml/{name}.graphml',
            'upstream_github_blob_sha': info['sha'],
            'source_type': 'Internet Topology Zoo, historic operator connectivity',
            'transformation': 'GraphML node IDs, labels, edges retained as undirected simple graph; parallel links collapsed; unsupported attributes omitted',
            'original_node_count': len(labels),
            'original_edge_records': len(input_links),
            'component_sizes': sorted([len(c) for c in nx.connected_components(simple)], reverse=True),
            'nodes': nodes, 'edges': edges,
        }
        path = DEST / f'{name}_derived.json'
        path.write_text(json.dumps(data, indent=2), encoding='utf-8')
        print(name, len(labels), len(input_links), simple.number_of_edges(), data['component_sizes'])


if __name__ == '__main__': main()
