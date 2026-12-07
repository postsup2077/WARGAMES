"""play.py - scripted and randomized play-testing of the WARGAMES disk in the a2emu harness.

Each Session is one power-on of an emulated Enhanced Apple IIe booting the real .dsk.
Only one Session may exist per process (the C core is a singleton); scenarios run in a
multiprocessing pool so each gets its own process.
"""
import os, sys, re, time, random, json, io, contextlib, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import a2
import dos33

def prog_signatures(dsk):
    """Map coverage signature -> program name by loading each A file at $0801 exactly as DOS does."""
    d = open(dsk, 'rb').read(); sigs = {}
    for name, typ, t, s, secs in dos33.catalog(d):
        if typ != 0x02: continue
        raw = dos33.read_file(d, t, s); ln = raw[0] | raw[1] << 8; prog = raw[2:2 + ln]
        for base in (0x801, 0x4001):
            pr = bytearray(prog); a = 0
            while a + 1 < len(pr):          # relink line pointers as DOS LOAD does
                nx = pr[a] | pr[a + 1] << 8
                if nx == 0: break
                nn = nx - 0x801 + base; pr[a] = nn & 0xFF; pr[a + 1] = nn >> 8; a = nx - 0x801
            mem = bytearray(0x10000); mem[base:base + len(pr)] = pr
            h = 2166136261
            for i in range(base, base + 0x40): h ^= mem[i]; h = (h * 16777619) & 0xFFFFFFFF
            sigs.setdefault(h, name)
    return sigs

def program_lines(dsk):
    d = open(dsk, 'rb').read(); out = {}
    for name, typ, t, s, secs in dos33.catalog(d):
        if typ != 0x02: continue
        raw = dos33.read_file(d, t, s); ln = raw[0] | raw[1] << 8
        out[name] = dos33.detok(raw[:2 + ln])
    return out

class Fail(Exception): pass

class Session:
    def __init__(self, dsk, seed=None, skip_title=True, log=True, no_wait=False, setup=False):
        self.dsk = dsk
        self.m = a2.Apple(dsk)
        self.sigs = prog_signatures(dsk)
        self.events = []          # (secs, kind, detail)
        self.screens = []         # (secs, prog, line, screen)
        self.rng = random.Random(seed)
        self.log = log
        self.last_status = None
        self.lc_seen = set()
        if no_wait: return
        self.setup = setup
        if skip_title: self.m.key('\x1b' if setup else ' ')   # any key skips TITLE's hold; Esc also opens setup
        self.wait()

    # ---- state ----
    def prog(self):
        s = a2.sig_now(); return self.sigs.get(s, f'?{s:08x}')
    def line(self): return self.m.curline()
    def screen(self):
        # the WOPR clock owns rows 23-24; prompts are judged on the 22-row window above it
        rows = self.m.screen().split('\n')
        if len(rows) >= 24 and rows[22].startswith(' ELAPSED ') and rows[23].lstrip().startswith('DEFCON'):
            rows = rows[:22]
        return '\n'.join(rows)
    def text(self): return '\n'.join(l.rstrip() for l in self.screen().splitlines())
    def vars(self): return self.m.vars()
    def secs(self): return self.m.secs()
    def has(self, s): return s in self.text()

    # ---- driving ----
    deadline = None
    def wait(self, maxsecs=900):
        if self.deadline and time.time() > self.deadline: raise Fail(f'real-time limit exceeded at {self.prog()} line {self.line()}\n' + self.text())
        st = self.m.wait_input(maxsecs=maxsecs)
        self.last_status = st
        snap = (round(self.secs(), 2), self.prog(), self.line(), self.screen())
        self.screens.append(snap)
        if len(self.screens) > 40: self.screens = self.screens[-40:]
        if st == 'WAIT':
            cv = self.m.peek(0x25); row = self.screen().splitlines()[cv] if cv < 24 else ''
            if row.startswith(']') and self.m.peek(0x24) <= 2: st = 'END'; self.last_status = 'END'
        if os.environ.get('A2MODEL') == 'iiplus' and self.m.peek(0xC01A) is not None:
            self._lc_scan()
        if st == 'ERROR':
            e = self.m.err(); self.events.append((snap[0], 'ERROR', f'{snap[1]} line {e[2]}: ?{e[1]} ERROR'))
            self.m.clear_err()
        elif st == 'END': self.events.append((snap[0], 'END', f'{snap[1]} dropped to ] prompt (line {snap[2]})'))
        elif st == 'TIMEOUT': self.events.append((snap[0], 'TIMEOUT', f'{snap[1]} line {snap[2]} no input request in {maxsecs}s'))
        return st
    def _lc_scan(self):
        # characters a II Plus cannot show: codes $E0-$FF (lowercase and { | } ~) on text page 1
        cv, ch = self.m.peek(0x25), self.m.peek(0x24)
        for r in range(24):
            base = 0x400 + (r & 7) * 0x80 + (r >> 3) * 0x28
            for c in range(40):
                v = self.m.peek(base + c)
                if v >= 0xE0 and not (r == cv and c == ch):
                    row = ''.join(chr(self.m.peek(base + k) & 0x7F) if self.m.peek(base + k) >= 0xA0 else '.' for k in range(40)).rstrip()
                    key = (self.prog(), row)
                    if key not in self.lc_seen:
                        self.lc_seen.add(key); self.events.append((round(self.secs(), 1), 'IIPLUS_LOWERCASE', f'{self.prog()} line {self.line()}: {row!r}'))
                    break
    lc_seen = None
    def _human(self):
        a2._lib.emu_set_typing(self.rng.randint(30, 4000), 400)
    hold_clock = True   # regression default: keep the 20-minute countdown from ending long scenarios
    def _clock_hold(self):
        # regression: park it at 99 hours; storyboard (WG_CLOCK_FLOOR=1): only stop it from reaching zero, and keep the
        # display honest (under 20 minutes, as a player sees it) by winding the minutes back instead of adding hours
        floor = int(os.environ.get('WG_CLOCK_FLOOR', '0'))
        if self.hold_clock and self.m.peek(36880):
            if floor:
                if self.m.peek(36885) == 0 and self.m.peek(36886) < 6: a2._lib.emu_poke_main(36886, 16)
            elif self.m.peek(36885) < 50: a2._lib.emu_poke_main(36885, 99)
    def send(self, text, maxsecs=900):
        self._clock_hold(); self._human(); self.m.key(text + '\r'); return self.wait(maxsecs)
    def key(self, ch, maxsecs=900):
        self._clock_hold(); self._human(); self.m.key(ch); return self.wait(maxsecs)
    def tail(self, n=3):
        lines = [l.rstrip() for l in self.text().splitlines() if l.strip()]
        return '\n'.join(lines[-n:])
    def at_prompt(self, s, n=3): return s in self.tail(n)
    def expect(self, s, what=''):
        if s not in self.text():
            raise Fail(f'expected "{s}" {what} | prog={self.prog()} line={self.line()} status={self.last_status}\n{self.text()}')
    def ok(self): return self.last_status == 'WAIT'

    # ---- common flows ----
    def options(self, display='1', mouse='1', speech='1', school='BYE'):
        st = self._options(display, mouse, speech)
        # the school break-in runs between the options and the WOPR logon
        if school is not None and self.prog() == 'SCHOOL' and self.has('STAFF PASSWORD'):
            st = self.send(school)
        return st
    def _options(self, display='1', mouse='1', speech='1'):
        if not self.setup:   # no setup menu: boot goes straight to the school with the defaults
            if (display, mouse, speech) != ('1', '1', '1'): raise Fail('non-default options need Session(setup=True)')
            self.expect('STAFF PASSWORD', 'at boot'); return self.last_status
        self.expect('SELECT DISPLAY MODE', 'at boot')
        if mouse != '1': raise Fail('there is no input-mode choice any more (keyboard only)')
        self.send(display); self.expect('SELECT SPEECH')
        return self.send(speech)
    def logon(self, name='JOSHUA'):
        self.expect('LOGON:'); return self.send(name)
    def chat(self, answers=('HELLO THERE', 'I AM FINE', 'THEY MADE A MISTAKE', 'YES THEY DO')):
        for a in answers:
            if not (self.ok() and self.tail(1).rstrip().endswith('>')): self.expect('> ', 'in chat')
            self.send(a)
        self.expect('SHALL WE PLAY A GAME?')
        return self.key(' ')
    def to_menu(self, **opt):
        self.options(**opt); self.logon(); self.chat(); self.expect('GAMES:', 'menu'); return self

    def coverage(self):
        cov = {}
        for sig, lines in a2.coverage().items():
            cov.setdefault(self.sigs.get(sig, f'?{sig:08x}'), set()).update(lines)
        return cov

    def result(self, name, ok, notes='', extra=None):
        return {'name': name, 'ok': ok, 'notes': notes, 'secs': round(self.secs(), 1),
                'events': self.events, 'coverage': {k: sorted(v) for k, v in self.coverage().items()},
                'last_screen': self.text(), 'extra': extra or {}, 'model': os.environ.get('A2MODEL', 'iie'), 'model_flags': self.m.model_flags()}

def run_scenario(args):
    """Pool entry: (dsk, scenario_name, seed). Scenario functions live in scenarios.py."""
    dsk, name, seed = args[:3]; limit = args[3] if len(args) > 3 else None
    import scenarios
    fn = getattr(scenarios, name.split(':')[0])
    s = None
    try:
        s = Session(dsk, seed=seed, setup=name.startswith('options') or name.startswith('mono'))
        if limit: s.deadline = time.time() + limit
        r = fn(s, name)
        return r
    except Fail as e:
        if s is None: return {'name': name, 'ok': False, 'notes': f'BOOT FAIL {e}', 'events': [], 'coverage': {}, 'last_screen': '', 'secs': 0}
        return s.result(name, False, f'FAIL: {e}')
    except Exception as e:
        import traceback
        if s is None: return {'name': name, 'ok': False, 'notes': 'CRASH ' + traceback.format_exc()[-800:], 'events': [], 'coverage': {}, 'last_screen': '', 'secs': 0}
        return s.result(name, False, 'HARNESS EXCEPTION: ' + traceback.format_exc()[-800:])
