import ctypes, os, re
_lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'liba2emu.so'))
_lib.emu_cycles.restype = ctypes.c_ulonglong
_lib.emu_run.argtypes = [ctypes.c_longlong]
_lib.emu_speaker.restype = ctypes.c_long
_lib.emu_c02_count.restype = ctypes.c_long
_lib.emu_lc_count.restype = ctypes.c_long
_lib.emu_set_typing.argtypes = [ctypes.c_long, ctypes.c_long]
ROM = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'iie_enh.rom')
ERRS = {0:'NEXT WITHOUT FOR',16:'SYNTAX',22:'RETURN WITHOUT GOSUB',42:'OUT OF DATA',53:'ILLEGAL QUANTITY',
 69:'OVERFLOW',77:'OUT OF MEMORY',90:"UNDEF'D STATEMENT",107:'BAD SUBSCRIPT',120:"REDIM'D ARRAY",133:'DIVISION BY ZERO',
 163:'TYPE MISMATCH',176:'STRING TOO LONG',191:'FORMULA TOO COMPLEX',224:"UNDEF'D FUNCTION",254:'REENTER',255:'BREAK'}
MHZ = 1_020_484
MODELS = {'iie': 0, 'iiplus': 1, 'iic': 2, 'iigs': 3}
class Apple:
    """One emulated machine. Single instance per process (C core is global)."""
    def __init__(self, dsk):
        r = _lib.emu_init(ROM.encode(), dsk.encode())
        if r: raise RuntimeError(f'emu_init {r}')
        global MHZ
        self.model = MODELS.get(os.environ.get('A2MODEL', 'iie'), 0)
        _lib.emu_set_model(self.model)
        MHZ = 2_600_000 if self.model == 3 else 1_020_484
        _lib.emu_reset()
        self.errors = []
    def run(self, cyc=200_000): return _lib.emu_run(cyc)
    def secs(self): return _lib.emu_cycles() / MHZ
    def model_flags(self):
        return {'c02_ops': _lib.emu_c02_count(), 'c02_first_pc': _lib.emu_c02_pc(), 'c02_op': _lib.emu_c02_op(),
                'lowercase_writes': _lib.emu_lc_count(), 'lc_first_addr': _lib.emu_lc_addr(), 'lc_val': _lib.emu_lc_val()}
    def screen(self):
        buf = ctypes.create_string_buffer(24 * 82 + 1)
        _lib.emu_screen(buf)
        return buf.value.decode('latin-1')
    def peek(self, a): return _lib.emu_peek_main(a)
    def peek16(self, a): return self.peek(a) | self.peek(a+1) << 8
    def key(self, s):
        for ch in s: _lib.emu_key(13 if ch == '\n' else ord(ch))
    def pending(self): return _lib.emu_keys_pending()
    def direct_mode(self): return self.peek(0x76) == 0xFF
    def curline(self): return self.peek16(0x75)
    def err(self):
        c = _lib.emu_err_code()
        return None if c < 0 else (c, ERRS.get(c, f'ERR{c}'), _lib.emu_err_line())
    def clear_err(self): _lib.emu_clear_err()
    def speaker(self): return _lib.emu_speaker()
    # ---- Applesoft variable reader ----
    def _fp(self, b):
        e = b[0]
        if e == 0: return 0.0
        m = ((b[1] | 0x80) << 24) | (b[2] << 16) | (b[3] << 8) | b[4]
        v = m / (1 << 32) * (2.0 ** (e - 128))
        return -v if b[1] & 0x80 else v
    def vars(self):
        vt, at = self.peek16(0x69), self.peek16(0x6B)
        out = {}
        a = vt
        while a < at:
            n1, n2 = self.peek(a), self.peek(a+1)
            nm = chr(n1 & 0x7F) + (chr(n2 & 0x7F) if n2 & 0x7F else '')
            b = [self.peek(a+2+i) for i in range(5)]
            if n1 & 0x80 and n2 & 0x80:
                out[nm + '%'] = (b[0] << 8 | b[1]) - (65536 if b[0] & 0x80 else 0)
            elif n2 & 0x80:
                ln, p = b[0], b[1] | b[2] << 8
                out[nm + '$'] = ''.join(chr(self.peek(p+i) & 0x7F) for i in range(ln))
            elif not (n1 & 0x80):
                out[nm] = self._fp(b)
            a += 7
        return out
    def kw_pc(self): return _lib.emu_kw_pc()
    def wait_input(self, maxsecs=600, chunk=2_000_000, stop_on_poll=False):
        """Run until a genuine INPUT/GET wait (ROM keyboard routine), an error, END, or timeout.
        Keyboard polling from BASIC PEEK(-16384) delay loops is run through unless stop_on_poll."""
        start = self.secs()
        while True:
            r = self.run(chunk)
            if r == 5: return 'LINE'
            if r == 2:
                e = self.err(); self.errors.append((e, self.curline(), self.screen())); return 'ERROR'
            if r == 1 and self.pending() == 0:
                pc = self.kw_pc()
                if 0xE000 <= pc < 0xF800:      # Applesoft PEEK in a program delay loop
                    if stop_on_poll: return 'POLL'
                else:
                    return 'END' if self.direct_mode() else 'WAIT'
            if self.secs() - start > maxsecs: return 'TIMEOUT'

_lib.emu_prog_sig.restype = ctypes.c_uint
_lib.emu_sig_now.restype = ctypes.c_uint
def coverage():
    """{signature: set(lines)} for every program that ran in this process."""
    out = {}
    for k in range(_lib.emu_nprog()):
        out[_lib.emu_prog_sig(k)] = {l for l in range(65536) if _lib.emu_cov(k, l)}
    return out
def sig_now(): return _lib.emu_sig_now()

def _arrays(self):
    """Return {name: list} for 1-D/2-D integer, real and string arrays (row-major by first index)."""
    at, se = self.peek16(0x6B), self.peek16(0x6D)
    out = {}; a = at
    while a < se:
        n1, n2 = self.peek(a), self.peek(a+1); off = self.peek16(a+2); nd = self.peek(a+4)
        if off == 0: break
        dims = [(self.peek(a+5+2*i) << 8) | self.peek(a+6+2*i) for i in range(nd)]
        nm = chr(n1 & 0x7F) + (chr(n2 & 0x7F) if n2 & 0x7F else '')
        data = a + 5 + 2*nd
        if n1 & 0x80 and n2 & 0x80:   # integer
            cnt = 1
            for d in dims: cnt *= d
            vals = []
            for i in range(cnt):
                v = (self.peek(data+2*i) << 8) | self.peek(data+2*i+1); vals.append(v - 65536 if v & 0x8000 else v)
            out[nm + '%'] = (list(reversed(dims)), vals)
        elif n2 & 0x80:                # string
            cnt = 1
            for d in dims: cnt *= d
            vals = []
            for i in range(cnt):
                ln = self.peek(data+3*i); p = self.peek16(data+3*i+1)
                vals.append(''.join(chr(self.peek(p+k) & 0x7F) for k in range(ln)))
            out[nm + '$'] = (list(reversed(dims)), vals)
        a += off
    return out
Apple.arrays = _arrays
def _int1d(self, name):
    arr = self.arrays().get(name)
    if not arr: return None
    dims, vals = arr
    return vals
Apple.int1d = _int1d
def _free(self):
    """Free bytes between top of arrays (STREND) and bottom of strings (FRETOP)."""
    return self.peek16(0x6F) - self.peek16(0x6D)
Apple.free = _free

def _set_int1d(self, name, vals):
    """Overwrite a 1-D integer array in place (name like 'BD%')."""
    at, se = self.peek16(0x6B), self.peek16(0x6D); a = at
    while a < se:
        n1, n2 = self.peek(a), self.peek(a+1); off = self.peek16(a+2); nd = self.peek(a+4)
        nm = chr(n1 & 0x7F) + (chr(n2 & 0x7F) if n2 & 0x7F else '') + '%'
        if n1 & 0x80 and n2 & 0x80 and nm == name:
            data = a + 5 + 2*nd
            for i, v in enumerate(vals):
                v &= 0xFFFF; _lib.emu_poke_main(data+2*i, v >> 8); _lib.emu_poke_main(data+2*i+1, v & 0xFF)
            return True
        a += off
    raise KeyError(name)
Apple.set_int1d = _set_int1d
def _run_to_line(self, line, maxsecs=600):
    _lib.emu_stop_line(line)
    try: return self.wait_input(maxsecs=maxsecs)
    finally: _lib.emu_stop_line(-1)
Apple.run_to_line = _run_to_line

def _set_real(self, name, val):
    """Overwrite a simple real variable already present in the variable table."""
    import math
    vt, at = self.peek16(0x69), self.peek16(0x6B); a = vt
    while a < at:
        n1, n2 = self.peek(a), self.peek(a+1)
        nm = chr(n1 & 0x7F) + (chr(n2 & 0x7F) if n2 & 0x7F else '')
        if not (n1 & 0x80) and not (n2 & 0x80) and nm == name:
            if val == 0: b = [0, 0, 0, 0, 0]
            else:
                m, e = math.frexp(abs(val)); mi = int(m * (1 << 32)) & 0xFFFFFFFF
                b = [e + 128, ((mi >> 24) & 0x7F) | (0x80 if val < 0 else 0), (mi >> 16) & 0xFF, (mi >> 8) & 0xFF, mi & 0xFF]
            for i in range(5): _lib.emu_poke_main(a + 2 + i, b[i])
            return True
        a += 7
    raise KeyError(name)
Apple.set_real = _set_real
