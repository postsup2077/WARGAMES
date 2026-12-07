"""mk_clean.py - build the WARGAMES DOS 3.3 disk on CLEAN boot tracks.

Boot tracks 0-2 come from a slave disk that genuine Apple DOS 3.3 (System Master, Jan 1 1983)
wrote with INIT HELLO inside the test emulator.  Earlier builds grafted tracks 0-2 from a
reference disk that carried a self-replicating RWTS hook; this builder never touches that image.

Usage: python3 mk_clean.py <clean_slave.dsk> <srcdir> <out.dsk>
"""
import sys, os, struct, io, contextlib, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('mk', os.path.join(HERE, 'mk_disk.py'))
mk = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(mk)
sys.path.insert(0, HERE)
import vscan

FILES = [  # (catalog name, source file, type, load address for B files)
    ('HELLO', 'HELLO.BAS', 'A', None),
    ('TITLE', 'TITLE.BAS', 'A', None),
    ('WARGAMES', 'WARGAMES.BAS', 'A', None),
    ('SCHOOL', 'SCHOOL.BAS', 'A', None),
    ('MAP', 'MAP.BAS', 'A', None),
    ('CHESS', 'CHESS.BAS', 'A', None),
    ('POKER', 'POKER.BAS', 'A', None),
    ('HEARTS', 'HEARTS.BAS', 'A', None),
    ('BRIDGE', 'BRIDGE.BAS', 'A', None),
    ('CHECKERS', 'CHECKERS.BAS', 'A', None),
    ('GIN', 'GIN.BAS', 'A', None),
    ('WARZONE', 'WARZONE.BAS', 'A', None),
    ('TARGETS', 'TARGETS.BAS', 'A', None),
    ('SPEECH', 'SPEECH.BIN', 'B', 0x8C00),
    ('CLOCK', 'CLOCK.BIN', 'B', 0x8F00),
    ('CHIRP', 'CHIRP.BIN', 'B', 0x033F),
    ('WORLD.PIC', 'WORLD.PIC', 'B', 0x4000),
    ('POLAR.PIC', 'POLAR.PIC', 'B', 0x4000),
    ('CONUS.PIC', 'CONUS.PIC', 'B', 0x4000),
    ('ALASKA.PIC', 'ALASKA.PIC', 'B', 0x4000),
    ('EUROPE.PIC', 'EUROPE.PIC', 'B', 0x4000),
    ('MIDEAST.PIC', 'MIDEAST.PIC', 'B', 0x4000),
    ('CENTAM.PIC', 'CENTAM.PIC', 'B', 0x4000),
    ('TGTSU.PIC', 'TGTSU.PIC', 'B', 0x4000),
    ('TGTUS.PIC', 'TGTUS.PIC', 'B', 0x4000),
]

def sec_off(t, s): return (t * 16 + s) * 256

class Disk:
    def __init__(self, clean):
        base = open(clean, 'rb').read()
        assert len(base) == 143360
        r = vscan.scan(clean)
        if r['status'] != 'clean': raise SystemExit(f'REFUSING: boot source {clean} is {r["status"]}')
        self.d = bytearray(143360)
        self.d[0:3 * 4096] = base[0:3 * 4096]           # DOS 3.3 boot + image, tracks 0-2
        v = bytearray(base[sec_off(17, 0):sec_off(17, 0) + 256])
        for i in range(0x38, 0x100): v[i] = 0                 # clear bitmap and marker byte $FF
        v[1], v[2] = 17, 15                                    # first catalog sector
        for t in range(35):
            if t in (0, 1, 2, 17): continue
            v[0x38 + t * 4] = 0xFF; v[0x39 + t * 4] = 0xFF   # all 16 sectors free
        v[0x30] = 17; v[0x31] = 1                              # last track allocated / direction
        self.d[sec_off(17, 0):sec_off(17, 0) + 256] = v
        for s in range(15, 0, -1):                             # catalog chain S15..S1
            c = bytearray(256)
            if s > 1: c[1], c[2] = 17, s - 1
            self.d[sec_off(17, s):sec_off(17, s) + 256] = c
        self.order = [t for t in range(18, 35)] + [t for t in range(16, 2, -1)]

    def alloc(self):
        v = self.d
        for t in self.order:
            o = sec_off(17, 0) + 0x38 + t * 4
            bits = v[o] << 8 | v[o + 1]
            for s in range(15, -1, -1):
                if bits & (1 << s):
                    bits &= ~(1 << s); v[o] = bits >> 8; v[o + 1] = bits & 0xFF
                    return t, s
        raise SystemExit('DISK FULL')

    def write_file(self, name, ftype, payload):
        nsec = (len(payload) + 255) // 256
        tsl_t, tsl_s = self.alloc()
        tsl = bytearray(256); data_ts = []
        for i in range(nsec):
            t, s = self.alloc(); data_ts.append((t, s))
            chunk = payload[i * 256:(i + 1) * 256]
            self.d[sec_off(t, s):sec_off(t, s) + len(chunk)] = chunk
        if nsec > 122: raise SystemExit('file needs >1 TS list')
        for i, (t, s) in enumerate(data_ts): tsl[0x0C + i * 2] = t; tsl[0x0D + i * 2] = s
        self.d[sec_off(tsl_t, tsl_s):sec_off(tsl_t, tsl_s) + 256] = tsl
        typ = {'T': 0x00, 'I': 0x01, 'A': 0x02, 'B': 0x04}[ftype]
        for s in range(15, 0, -1):
            o = sec_off(17, s)
            for e in range(7):
                eo = o + 0x0B + e * 35
                if self.d[eo] in (0x00, 0xFF):
                    self.d[eo] = tsl_t; self.d[eo + 1] = tsl_s; self.d[eo + 2] = typ
                    nm = name.ljust(30)[:30]
                    for k, ch in enumerate(nm): self.d[eo + 3 + k] = ord(ch) | 0x80
                    n = nsec + 1
                    self.d[eo + 33] = n & 0xFF; self.d[eo + 34] = n >> 8
                    return nsec + 1
        raise SystemExit('CATALOG FULL')

STRIP_REMS = {'TITLE', 'WARGAMES', 'SCHOOL', 'MAP', 'CHESS', 'POKER', 'HEARTS', 'BRIDGE', 'CHECKERS', 'GIN', 'WARZONE', 'TARGETS'}
# comment text is left out of the disk copy (the commented source stays in src14); each program keeps its first-line title

def strip_rems(text):
    """Keep every line (GOTO/GOSUB targets stay valid) but drop REM text: 'N REM ...' -> 'N REM', ': REM ...' -> ''."""
    out = []
    first = True
    for raw in text.splitlines():
        s = raw.rstrip()
        parts = s.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit():
            body = parts[1]
            if first and body.startswith('REM'): first = False; out.append(s); continue
            first = False
            if body.startswith('REM'): s = parts[0] + ' REM'
            else:
                q = 0; cut = None
                for i, ch in enumerate(body):
                    if ch == '"': q ^= 1
                    elif not q and body.startswith(': REM', i): cut = i; break
                    elif not q and body.startswith(':REM', i): cut = i; break
                if cut is not None: s = parts[0] + ' ' + body[:cut].rstrip()
        out.append(s)
    return '\n'.join(out) + '\n'

def check_source(name, text):
    """Warn about the line-order traps that sorting would otherwise hide."""
    nums, warn = [], []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or not s[0].isdigit(): continue
        n = int(s.split()[0].rstrip(':'))
        if n in nums: warn.append(f'{name}: DUPLICATE line {n}')
        if nums and n < nums[-1]: warn.append(f'{name}: line {n} appears after {nums[-1]} in source (fall-through changes after sort)')
        if len(raw) > 239: warn.append(f'{name}: line {n} is {len(raw)} chars (>239)')
        nums.append(n)
    return warn

def build(clean, srcdir, out):
    disk = Disk(clean)
    warnings, report = [], []
    for name, fn, ftype, addr in FILES:
        path = os.path.join(srcdir, fn)
        if ftype == 'A':
            text = open(path).read()
            warnings += check_source(name, text)
            if name in STRIP_REMS: text = strip_rems(text)
            with contextlib.redirect_stdout(io.StringIO()):
                prog = bytes(mk.tokenize_program(text))
            payload = struct.pack('<H', len(prog)) + prog
        else:
            body = open(path, 'rb').read()
            payload = struct.pack('<HH', addr, len(body)) + body
        n = disk.write_file(name, ftype, payload)
        report.append((ftype, name, n, len(payload)))
    open(out, 'wb').write(disk.d)
    r = vscan.scan(out)
    if r['status'] != 'clean': raise SystemExit(f'BUILD OUTPUT FAILED VIRUS SCAN: {r}')
    return report, warnings

if __name__ == '__main__':
    rep, warns = build(sys.argv[1], sys.argv[2], sys.argv[3])
    for ftype, name, n, ln in rep: print(f' {ftype} {n:03d} {name}  ({ln} bytes)')
    free = sum(bin(open(sys.argv[3], 'rb').read()[sec_off(17, 0) + 0x38 + t * 4]).count('1') + bin(open(sys.argv[3], 'rb').read()[sec_off(17, 0) + 0x39 + t * 4]).count('1') for t in range(35))
    print(f'free sectors: {free}')
    for w in warns: print('WARNING', w)
    print('virus scan: clean')
