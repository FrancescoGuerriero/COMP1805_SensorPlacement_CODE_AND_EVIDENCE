"""Aggregate independent E07 runs at 40, 100 and 400 objective evaluations.

Reads existing E07 result JSON; no extra optimisation runs or modified data.
"""
from pathlib import Path
import argparse
import csv
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]


def run(argv=None):
    p=argparse.ArgumentParser(description='Summarise E07 objective-budget sensitivity')
    p.add_argument('--results-root',type=Path,default=ROOT/'results')
    args=p.parse_args(argv)
    groups={40:'E07_budget40',100:'E07_larger_topologies',400:'E07_budget400'}
    records=[]
    for budget,folder in groups.items():
        for topo in ['Aarnet','Geant2012','Garr201201']:
            manifest=json.loads((args.results_root/folder/topo/'summary.json').read_text(encoding='utf-8'))
            for algorithm in ['GA','BPSO','random_search']:
                statistics=manifest['results'][algorithm]
                records.append({'topology':topo,'budget':budget,'algorithm':algorithm,
                                'mean_coverage':statistics['mean'],
                                'sample_sd':statistics['sample_sd'],
                                'runs':statistics['runs'],
                                'optimum':manifest['exact_optimum']['weighted_coverage'] if manifest['exact_optimum'] else None,
                                'greedy':manifest['greedy']['weighted_coverage']})
    out=args.results_root/'E07_budget_comparison'
    out.mkdir(exist_ok=True,parents=True)
    with (out/'budget_summary.csv').open('w',encoding='utf-8',newline='') as fh:
        fields=['topology','budget','algorithm','mean_coverage','sample_sd','runs','optimum','greedy']
        wr=csv.DictWriter(fh,fieldnames=fields);wr.writeheader();wr.writerows(records)
    for topo in ['Aarnet','Geant2012','Garr201201']:
        fig,ax=plt.subplots(figsize=(8.2,4.9))
        rs=[r for r in records if r['topology']==topo]
        for algorithm in ['GA','BPSO','random_search']:
            a=sorted([r for r in rs if r['algorithm']==algorithm],key=lambda r:r['budget'])
            ax.errorbar([r['budget'] for r in a],[100*r['mean_coverage'] for r in a],
                        yerr=[100*r['sample_sd'] for r in a],fmt='-o',capsize=4,
                        label='Random search' if algorithm=='random_search' else algorithm)
        ax.axhline(100*rs[0]['greedy'],linestyle='--',label='Greedy (not equal budget)')
        ax.set(xlabel='Objective-function evaluation budget per run',
               ylabel='Mean best weighted coverage (%) ± sample SD',
               title=f'E07: evaluation-budget sensitivity — {topo}')
        ax.grid(alpha=.25);ax.legend()
        fig.tight_layout()
        fig.savefig(out/f'{topo}_budget_sensitivity.png',dpi=170)
        plt.close(fig)
    print(f'E07 budget summary: {out}')
    return records

if __name__=='__main__':run()
