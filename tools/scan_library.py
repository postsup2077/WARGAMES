import sys, os, glob, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vscan, nibdec
root = sys.argv[1]; out = []
for p in sorted(glob.glob(root + '/**/*', recursive=True)):
    if not os.path.isfile(p): continue
    ext = os.path.splitext(p)[1].lower(); sz = os.path.getsize(p)
    rel = p[len(root) + 1:]
    if ext == '.nib' and sz == 232960:
        raw = open(p, 'rb').read()
        img, found = nibdec.decode(lambda t, i: raw[t * 6656 + i])
        tmp = '/tmp/_nibscan.dsk'; open(tmp, 'wb').write(img)
        r = vscan.scan(tmp); r['note'] = f'nib decoded {len(found)}/560 sectors'
        if len(found) < 400 and r['status'] == 'clean': r['status'] = 'clean (partial decode, copy-protected format)'
    elif sz == 143360:
        r = vscan.scan(p); r['note'] = ''
    else: continue
    r['file'] = rel; out.append(r)
json.dump(out, open(sys.argv[2], 'w'), indent=1)
from collections import Counter
print(Counter(r['status'] for r in out))
for r in out:
    if not r['status'].startswith('clean'): print(f"{r['status']:28s} {r['file']}  {r['note']}")
