#!/usr/bin/env python3
"""E11 evidence preflight: checks project files and optional user deliverables.

This checks local artefacts and internal consistency only. It does not produce or
validate assessed interpretation, verify Moodle submission, or attest real IDS accuracy.
"""
from __future__ import annotations
import argparse
import csv
import json
import re
import sys
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
# Core code/evidence required in this archive; assessed artefacts are separate.
REQUIRED={
    'Dataset attribution':'ATTRIBUTION.md',
    'E07 experiment summary':'results/E07_larger_topologies/summary.csv',
    'E07 experiment manifest':'results/E07_larger_topologies/manifest.json',
    'E08 parameter summary':'results/E08_parameter_sensitivity/summary.csv',
    'E09 confirmation summary':'results/E09_seed_robustness/summary.csv',
    'E09 sensor failure references':'results/E09_seed_robustness/deterministic_references.csv',
    'E09 paired comparisons':'results/E09_seed_robustness/paired_bootstrap.csv',
    'E10 audit record':'results/E10_evidence_audit/audit_manifest.json',
}



def _file_sha256(path: Path) -> str:
    import hashlib
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def empirical_id_check(root: Path) -> tuple[str,str]:
    """Do not certify experimental evidence without raw labelled inputs and a coherent confusion matrix."""
    path=root/'results/E12_empirical_ids/metrics.json'
    if not path.is_file():
        return ('WARN',
                'No labelled-flow IDS experiment recorded. E01–E10 contain only simulated path coverage; '
                'run the optional E12 experiment on official CIC-IDS2017 files, or disclose this limitation.')
    try:
        data=json.loads(path.read_text(encoding='utf8'))
        m=data['metrics']
        train=Path(data['training_file'])
        test=Path(data['evaluation_file'])
        if data['experiment_id']!='E12_empirical_flow_ids' or data['status']!='measured_on_labelled_flows':
            return 'WARN','E12 evidence has unsupported experiment type or incomplete status'
        if train==test or not train.is_file() or not test.is_file():
            return 'WARN','E12 evidence exists but raw Monday/Tuesday CSV files cannot be rechecked'
        if _file_sha256(train)!=data['training_sha256'] or _file_sha256(test)!=data['evaluation_sha256']:
            return 'FAIL','E12 raw dataset hashes do not match recorded evidence'
        if data.get('sensor_placement_empirically_validated') is not False:
            return 'FAIL','E12 must not claim empirical network sensor-placement validation'
        counts=[int(m[k]) for k in ['true_positives','false_positives','true_negatives','false_negatives']]
        if min(counts)<0 or sum(counts)!=int(m['observations']):
            return 'FAIL','E12 confusion matrix internally inconsistent'
        if (int(m['observations'])<1000 or int(m['attack_flows'])<100 or
            int(m['benign_flows'])<100 or int(data['sampled_benign_rows'])<200):
            return 'WARN','E12 evidence too small to meet the preflight minimum (1,000 evaluation flows, >=100 per class)'
        if (counts[0]+counts[3]!=int(m['attack_flows']) or
            counts[1]+counts[2]!=int(m['benign_flows'])):
            return 'FAIL','E12 class totals do not match confusion matrix'
        from math import isclose
        calc_recall=counts[0]/(counts[0]+counts[3]); calc_fpr=counts[1]/(counts[1]+counts[2])
        if not (isclose(calc_recall,float(m['attack_recall']),abs_tol=1e-8) and
                isclose(calc_fpr,float(m['false_positive_rate']),abs_tol=1e-8)):
            return 'FAIL','E12 recorded recall/FPR do not match the confusion matrix'
        return ('PASS',f'E12 held-out labelled-flow IDS evaluation verified locally: '
                f'{m["observations"]} Tuesday flows, attack recall {m["attack_recall"]:.3f}, '
                f'FPR {m["false_positive_rate"]:.3f}. Source authenticity and sensor-placement efficacy remain unverified.')
    except (ValueError,KeyError,TypeError,AttributeError,OSError,ZeroDivisionError,json.JSONDecodeError) as exc:
        return 'FAIL',f'E12 evidence could not be verified: {type(exc).__name__}: {exc}'


def evaluate(root: Path = ROOT, report_pdf: Path | None=None,
             video: Path | None=None, wiki: Path | None=None) -> list[dict]:
    """Return transparent PASS/WARN/PENDING statuses; never mark missing assessed work complete."""
    results=[]
    def add(name, status, detail): results.append({'check':name,'status':status,'detail':detail})
    for label, rel in REQUIRED.items():
        path=root/rel
        add(label,'PASS' if path.is_file() else 'FAIL',str(rel))

    def readcsv(rel):
        with (root/rel).open(newline='',encoding='utf-8') as f:
            return list(csv.DictReader(f))
    if all((root/v).is_file() for v in REQUIRED.values()):
        e07=readcsv('results/E07_larger_topologies/summary.csv')
        add('Three E07 topologies','PASS' if len(e07)==3 else 'FAIL',f'Rows observed: {len(e07)}')
        e08=readcsv('results/E08_parameter_sensitivity/runs.csv')
        add('E08 repeated-run data','PASS' if len(e08)==1440 else 'WARN',f'Rows observed: {len(e08)} (archive reference 1440)')
        e09=readcsv('results/E09_seed_robustness/runs.csv')
        observed={int(r['seed']) for r in e09}
        expect=set(range(81805,81835))
        add('E09 unused confirmation seeds','PASS' if observed==expect else 'FAIL',f'{len(e09)} runs; {len(observed)} unique seeds; expected 81805–81834')
        add('E09 fixed evaluation budget','PASS' if all(int(r['evaluations'])==100 for r in e09) else 'FAIL', 'Each E09 run must record 100 objective evaluations')
        add('Nominal upper bounds','PASS' if all(max(float(r['GA_mean']),float(r['BPSO_mean']),float(r['random_mean']))<=float(r['oracle'])+1e-10 for r in e07) else 'FAIL','Checks reported E07 averages do not exceed exact optimum')
        status, detail = empirical_id_check(root)
        add('Empirical flow-level IDS validation',status,detail)
        sys.path.insert(0, str(root/'src'))
        from sensorplacement.overlay_validation import check_e13
        overlay_status, overlay_detail = check_e13(root)
        add('Observed Topology Zoo-based sensor/IDS overlay',overlay_status,overlay_detail)
        add('Live physical-network placement validation','LIMITATION',
            'NOT PERFORMED: historical AARNet/GÉANT/GARR deployments were not accessible or instrumented. '
            'E13 records localhost TCP relay telemetry and offline sensor alerts only. '
            'Actual field validation requires authorised live sensors, traffic traces, and operational IDS alerts; '
            'no field-performance claim is supported.')
    else:
        add('Numerical cross-checks','PENDING','Skipped because one or more required E11/E10 evidence files are missing')

    if report_pdf is None:
        add('Student report PDF','PENDING','No final student-authored PDF supplied; does not imply completion')
    elif not report_pdf.is_file():
        add('Student report PDF','FAIL',f'Not found: {report_pdf}')
    else:
        # A supplied invalid file is a failure even if optional pypdf is absent.
        try:
            with report_pdf.open('rb') as source:
                signature = source.read(5)
        except OSError as exc:
            add('Student report PDF','FAIL',f'Cannot read PDF: {exc}')
        else:
            if signature != b'%PDF-':
                add('Student report PDF','FAIL','Invalid PDF header (expected %PDF-)')
            else:
                try:
                    from pypdf import PdfReader
                except ImportError:
                    add('Student report PDF','WARN','PDF header confirmed; install optional pypdf for complete inspection: python -m pip install pypdf')
                else:
                    try:
                        reader=PdfReader(str(report_pdf))
                        extracted='\n'.join(page.extract_text() or '' for page in reader.pages)
                        words=len(re.findall(r"\b[\w'-]+\b",extracted))
                        ok=len(extracted.strip())>=500
                        add('Student report searchable text','PASS' if ok else 'FAIL',f'{len(reader.pages)} pages; extracted {len(extracted)} characters; approximate {words} tokens/words')
                        names=['abstract','introduction','methods','experiments','discussion','conclusion','references']
                        missing=[x for x in names if x not in extracted.lower()]
                        add('Template section heading check','WARN' if missing else 'PASS',f'Missing simple word matches: {missing or "none"}; manual review required')
                        ai=re.search(r'(?i)ai[- ]use reflection|ai reflection|use of (generative )?ai',extracted)
                        rr=re.search(r'(?i)\breferences\b',extracted)
                        add('AI reflection position','PASS' if ai and rr and ai.start()<rr.start() else 'WARN','Reflection heading must precede References; 100–150 words must be manually verified')
                        add('1800-word report check','WARN' if words>2100 or words<1500 else 'PASS',f'Approximate extracted word count={words} INCLUDING headings, captions, references, etc.; confirm module counting method')
                    except Exception as exc:
                        add('Student report PDF','FAIL',f'Unreadable PDF: {exc}')

    if video is None:
        add('Student video','PENDING','No student-recorded video supplied; target 3–5 minutes')
    elif not video.is_file():
        add('Student video','FAIL',f'Not found: {video}')
    else:
        add('Student video','WARN',f'File exists ({video.stat().st_size} bytes); inspect duration 3–5 min, audio, and playback manually')
    if wiki is None:
        add('Weekly Moodle wiki','PENDING','Cannot assess live Moodle entries without user evidence/export')
    elif not wiki.exists():
        add('Weekly Moodle wiki','FAIL',f'Not found: {wiki}')
    else:
        add('Weekly Moodle wiki','WARN','Local export exists; review actual weekly entries, figures and Moodle timestamps manually')
    return results


def main(argv=None):
    p=argparse.ArgumentParser(description='E11 submission evidence and user-deliverable preflight')
    p.add_argument('--report-pdf',type=Path)
    p.add_argument('--video',type=Path)
    p.add_argument('--wiki',type=Path)
    p.add_argument('--output',type=Path,default=ROOT/'results/E11_submission_preflight/status.json')
    a=p.parse_args(argv)
    checks=evaluate(ROOT,a.report_pdf,a.video,a.wiki)
    summary={k:sum(r['status']==k for r in checks) for k in ['PASS','WARN','LIMITATION','PENDING','FAIL']}
    report={'name':'E11 submission preparation preflight','generated_at':datetime.now(timezone.utc).isoformat(),
            'purpose':'Checks archived evidence and optional local student deliverables; not Moodle verification',
            'counts':summary,'checks':checks}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    for r in checks: print(f"{r['status']:7s} {r['check']}: {r['detail']}")
    print('Summary:',summary,'\nSaved:',a.output)
    return 1 if summary['FAIL'] else 0

if __name__=='__main__':
    raise SystemExit(main())
