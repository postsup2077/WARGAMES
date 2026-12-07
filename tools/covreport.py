"""Merge coverage from matrix results and list never-executed code lines per program."""
import json, sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from play import program_lines
dsk, *results = sys.argv[1:]
progs = program_lines(dsk)
cov = {}
for rf in results:
    for l in open(rf):
        r = json.loads(l)
        for p, lines in r.get('coverage', {}).items(): cov.setdefault(p, set()).update(lines)
tot_code = tot_hit = 0; report = {}
for name, lines in progs.items():
    code = []
    for L in lines:
        n, _, body = L.partition(' ')
        b = body.strip()
        if b.startswith('REM') or b.startswith('DATA'): continue
        code.append((int(n), b))
    hit = [n for n, _ in code if n in cov.get(name, set())]
    miss = [(n, b) for n, b in code if n not in cov.get(name, set())]
    tot_code += len(code); tot_hit += len(hit)
    report[name] = (len(hit), len(code), miss)
    print(f'{name:9s} {len(hit):4d}/{len(code):4d} lines executed ({100*len(hit)/max(1,len(code)):5.1f}%)')
print(f'TOTAL     {tot_hit}/{tot_code} ({100*tot_hit/tot_code:.1f}%)')
if '-v' in os.environ.get('COV', ''):
    for name, (h, c, miss) in report.items():
        if miss: print(f'\n--- {name} never executed:'); [print(f'  {n}: {b[:90]}') for n, b in miss]
json.dump({k: [m[0] for m in v[2]] for k, v in report.items()}, open('build/uncovered.json', 'w'))
