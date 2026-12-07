"""Technical QA telemetry: response time, silent waits and memory at every input, driven by the existing scenarios.

Usage: A2MODEL=iie python3 tools/tq_perf.py DISK OUT.jsonl [scenario ...]
Each record: one input (send or key) with the program and prompt before it, the emulated seconds until the next
input request (dt), the longest stretch inside that wait with no change on screen (silent), and free memory
(gap = FRETOP-STREND before garbage collection, live = what a collection would leave)."""
import sys, os, json, time, multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, a2
import scenarios as sc

def w(m, a): return m.peek(a) | m.peek(a + 1) << 8

def live_free(m):
    """Bytes free after a garbage collection: MEMSIZ - STREND minus live strings held in string space."""
    vartab, arytab, strend, fretop, memsiz = w(m, 0x69), w(m, 0x6B), w(m, 0x6D), w(m, 0x6F), w(m, 0x73)
    if not (0x800 <= vartab <= arytab <= strend <= fretop <= memsiz <= 0xC000): return None
    live = 0
    a = vartab
    while a + 7 <= arytab:
        n0, n1 = m.peek(a), m.peek(a + 1)
        if n0 < 0x80 and n1 >= 0x80:                 # simple string
            ln, p = m.peek(a + 2), w(m, a + 3)
            if fretop <= p < memsiz: live += ln
        a += 7
    a = arytab
    guard = 0
    while a + 5 <= strend and guard < 400:
        guard += 1
        n0, n1 = m.peek(a), m.peek(a + 1); size = w(m, a + 2)
        if size == 0: break
        if n0 < 0x80 and n1 >= 0x80:                 # string array
            nd = m.peek(a + 4); e = a + 5 + 2 * nd
            while e + 3 <= a + size:
                ln, p = m.peek(e), w(m, e + 1)
                if fretop <= p < memsiz: live += ln
                e += 3
        a += size
    return (memsiz - strend) - live

class TSession(play.Session):
    rec = None
    def _go(self, keys, maxsecs):
        if self.rec is None: self.rec = []
        self._clock_hold(); self._human()
        p0, ln0, t0 = self.prog(), self.line(), self.secs()
        prompt = self.tail(1)[-38:]
        self.m.key(keys)
        last = self.screen(); last_t = t0; silent = 0.0; st = 'TIMEOUT'
        while self.secs() - t0 < maxsecs:
            st = self.m.wait_input(maxsecs=0.5, chunk=100_000)
            now = self.secs(); scr = self.screen()
            if scr != last: silent = max(silent, now - last_t); last, last_t = scr, now
            if st != 'TIMEOUT': break
        silent = max(silent, self.secs() - last_t)
        st = self.wait(maxsecs=5) if st != 'TIMEOUT' else 'TIMEOUT'
        m = self.m
        self.rec.append(dict(p0=p0, p1=self.prog(), line0=ln0, prompt=prompt, inp=keys[:24].replace('\r', '<CR>'),
                             dt=round(self.secs() - t0, 2), silent=round(min(silent, self.secs() - t0), 2), st=st,
                             gap=w(m, 0x6F) - w(m, 0x6D), live=live_free(m), t=round(self.secs(), 1)))
        return st
    def send(self, text, maxsecs=900): return self._go(text + '\r', maxsecs)
    def key(self, ch, maxsecs=900): return self._go(ch, maxsecs)

def boot_times(dsk):
    """Power-on to the title's key wait, and title to the school prompt."""
    s = TSession(dsk, seed=1, no_wait=True)
    t0 = s.secs(); st = s.m.wait_input(maxsecs=120); t_title = s.secs() - t0
    s.rec = []; s.key(' ')
    return {'boot_to_title': round(t_title, 2), 'title_to_school': s.rec[0]['dt'], 'school_screen': s.tail(1)}

DEFAULT = ['school:play', 'chess:play:12', 'checkers:60', 'gin:2', 'hearts:1', 'bridge:1', 'poker:6', 'blackjack:20',
           'maze:solve', 'ttt:first', 'warzone:1:play', 'warzone:2:play', 'warzone:3:play', 'warzone:4:play',
           'warzone:5:play', 'warzone:6:play', 'gtw:0:random', 'gtw:1:aggressive', 'realize']

def run_one(args):
    dsk, name, seed = args
    t = time.time()
    try:
        if name == 'boot': return {'name': name, 'ok': True, 'boot': boot_times(dsk), 'rec': []}
        s = TSession(dsk, seed=seed); s.rec = []
        fn = getattr(sc, name.split(':')[0])
        r = fn(s, name)
        return {'name': name, 'ok': r['ok'], 'notes': r['notes'][:200], 'rec': s.rec, 'real': round(time.time() - t, 1),
                'emu_total': round(s.secs(), 1), 'events': s.events[-5:]}
    except Exception as e:
        rec = getattr(locals().get('s'), 'rec', []) if 's' in locals() else []
        return {'name': name, 'ok': False, 'notes': 'EXC ' + str(e)[:400], 'rec': rec or [], 'real': round(time.time() - t, 1)}

if __name__ == '__main__':
    dsk = os.path.abspath(sys.argv[1]); out = sys.argv[2]; names = sys.argv[3:] or (['boot'] + DEFAULT)
    with mp.Pool(2, maxtasksperchild=1) as p, open(out, 'w') as f:
        for r in p.imap_unordered(run_one, [(dsk, n, 7) for n in names]):
            r['model'] = os.environ.get('A2MODEL', 'iie')
            f.write(json.dumps(r) + '\n'); f.flush()
            print(('ok  ' if r['ok'] else 'FAIL'), r['name'], len(r['rec']), 'inputs', r.get('notes', '')[:120], flush=True)
