"""Tiny two-pass 6502 assembler on top of py65's single-statement assembler.
Syntax: one statement per line; 'label:' prefixes; ';' comments; directives:
  .org $9000   .byte 1,$20,"TEXT"   .word label   name = value
Label references are always assembled absolute (or relative for branches)."""
import re, sys
from py65.devices.mpu65c02 import MPU
from py65.assembler import Assembler

BRANCH = {'BCC', 'BCS', 'BEQ', 'BNE', 'BMI', 'BPL', 'BVC', 'BVS', 'BRA'}

def num(s, syms):
    s = s.strip()
    m = re.fullmatch(r'([<>]?)(.+?)([+-]\d+)?', s)
    pre, core, off = m.group(1), m.group(2), int(m.group(3) or 0)
    if core.startswith('$'): v = int(core[1:], 16)
    elif core.startswith('%'): v = int(core[1:], 2)
    elif core.isdigit(): v = int(core)
    elif core.startswith("'") and len(core) == 3: v = ord(core[1]) | 0x80
    else: v = syms[core]
    v += off
    if pre == '<': v &= 0xFF
    if pre == '>': v = (v >> 8) & 0xFF
    return v

def assemble(src, origin=0x9000):
    mpu = MPU(); asm = Assembler(mpu)
    lines = []
    for raw in src.splitlines():
        line = raw.split(';', 1)[0].rstrip()
        if not line.strip(): continue
        lines.append(line)
    syms = {}
    prev = None
    for pas in (1, 2, 2, 2, 2, 2):
        if pas == 2 and prev == syms: break
        prev = dict(syms)
        pc = origin; out = bytearray()
        for line in lines:
            m = re.match(r'^\s*([A-Za-z_]\w*)\s*=\s*(.+)$', line)
            if m:
                syms[m.group(1)] = num(m.group(2), syms); continue
            m = re.match(r'^\s*([A-Za-z_]\w*):(.*)$', line)
            if m:
                syms[m.group(1)] = pc; line = m.group(2)
                if not line.strip(): continue
            st = line.strip()
            op = st.split()[0].upper()
            arg = st[len(op):].strip()
            if op == '.ORG':
                pc = num(arg, syms); continue
            if op == '.BYTE':
                for part in re.findall(r'"[^"]*"|[^,]+', arg):
                    part = part.strip()
                    if part.startswith('"'):
                        for ch in part[1:-1]: out.append(ord(ch) | 0x80); pc += 1
                    else:
                        out.append(num(part, syms) & 0xFF if pas == 2 else 0); pc += 1
                continue
            if op == '.WORD':
                for part in arg.split(','):
                    v = num(part, syms) if pas == 2 else 0
                    out += bytes([v & 0xFF, v >> 8]); pc += 2
                continue
            if op == '.PAD':
                tgt = num(arg, syms)
                if tgt < pc: raise SystemExit(f'.pad {arg}: already at ${pc:04X}')
                out += bytes(tgt - pc); pc = tgt; continue
            if op == '.RES':
                n = num(arg, syms); out += bytes(n); pc += n; continue
            # replace symbolic operand with a number
            def sub(expr, width):
                if pas == 1:
                    return '$%04X' % (pc + 2) if op in BRANCH else ('$%0*X' % (width, 0x1234 if width == 4 else 0x12))
                return '$%0*X' % (width, num(expr, syms))
            text = st
            mm = re.match(r'^(\w+)\s+(#?)([^,()]+?)(,[XY])?$', st, re.I)
            mi = re.match(r'^(\w+)\s+\(([^,()]+)\)(,Y)?$', st, re.I)
            mx = re.match(r'^(\w+)\s+\(([^,()]+),X\)$', st, re.I)
            if mm and not mm.group(3).strip().upper() in ('A',):
                imm = mm.group(2) == '#'
                expr = mm.group(3).strip()
                if imm: text = f'{op} #{sub(expr, 2)}'
                elif op in BRANCH:
                    text = f'{op} {sub(expr, 4)}'
                    if pas == 2:
                        d = num(expr, syms) - (pc + 2)
                        if not -128 <= d <= 127: raise SystemExit(f'branch out of range at ${pc:04X}: {st!r} ({d:+d})')
                else:
                    if re.fullmatch(r'\$[0-9A-Fa-f]+', expr): zp = len(expr) <= 3
                    else:
                        try: zp = num(expr, syms) < 256
                        except KeyError: zp = False
                    text = f'{op} {sub(expr, 2 if zp else 4)}{(mm.group(4) or "").upper()}'
            elif mi:
                text = f'{op} ({sub(mi.group(2), 2)}){(mi.group(3) or "").upper()}'
            elif mx:
                text = f'{op} ({sub(mx.group(2), 2)},X)'
            code = asm.assemble(text, pc)
            if code is None: raise SystemExit(f'cannot assemble: {st!r} -> {text!r}')
            out += bytes(code); pc += len(code)
    return bytes(out), syms

if __name__ == '__main__':
    src = open(sys.argv[1]).read()
    data, syms = assemble(src)
    open(sys.argv[2], 'wb').write(data)
    for k in sorted(syms, key=lambda k: syms[k]):
        if k.isupper() and syms[k] >= 0x9000: print(f'{k:12s} ${syms[k]:04X} {syms[k]}')
    print(len(data), 'bytes')
