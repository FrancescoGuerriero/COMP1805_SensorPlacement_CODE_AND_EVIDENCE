"""Verify docs-only archive SHA256 manifest and relative Markdown links. Stdlib only."""
from pathlib import Path
import csv,hashlib,re,sys,urllib.parse
HERE=Path(__file__).resolve().parent
with (HERE/'FILE_MANIFEST.csv').open(newline='', encoding='utf8') as file:
 rows=list(csv.DictReader(file))
errors=[]
for row in rows:
 p=HERE/row['path_relative_to_docs']
 if not p.is_file(): errors.append('MISSING '+str(p));continue
 if p.stat().st_size!=int(row['bytes']) or hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:
  errors.append('CHANGED '+str(p))
for p in HERE.glob('*.md'):
 text=p.read_text(encoding='utf8')
 # Verify explicit relative Markdown links; links outside docs/ point to the canonical project.
 for link in re.findall(r'(?<!!)\[[^\]]+\]\(([^)]+)\)',text):
  url=link.strip().split(' ')[0]
  if url.startswith(('https:','http:','mailto:','#')):continue
  rel=urllib.parse.unquote(url.split('#')[0])
  if not rel or rel.startswith('../'):continue
  if not (p.parent/rel).exists():errors.append('LINK '+p.name+' -> '+rel)
for e in errors:print(e)
print(f'Files verified: {len(rows)}; docs Markdown: {len(list(HERE.glob("*.md")))}; errors: {len(errors)}')
sys.exit(bool(errors))
