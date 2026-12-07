"""mk_images.py - write a DOS 3.3 .dsk as .do, .po (ProDOS sector order), .nib (6656-byte nibble tracks) and .woz
(WOZ 2 bitstream, 10-bit sync bytes), then decode every output back to sectors and check it matches the .dsk.

Usage: python3 mk_images.py DISK.dsk OUTBASE  -> OUTBASE.do OUTBASE.po OUTBASE.nib OUTBASE.woz"""
import sys, struct, zlib, os

WT = [0x96,0x97,0x9A,0x9B,0x9D,0x9E,0x9F,0xA6,0xA7,0xAB,0xAC,0xAD,0xAE,0xAF,0xB2,0xB3,0xB4,0xB5,0xB6,0xB7,0xB9,0xBA,0xBB,0xBC,
      0xBD,0xBE,0xBF,0xCB,0xCD,0xCE,0xCF,0xD3,0xD6,0xD7,0xD9,0xDA,0xDB,0xDC,0xDD,0xDE,0xDF,0xE5,0xE6,0xE7,0xE9,0xEA,0xEB,0xEC,
      0xED,0xEE,0xEF,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,0xF9,0xFA,0xFB,0xFC,0xFD,0xFE,0xFF]
RT = {v: i for i, v in enumerate(WT)}
DOS_P2L = [0, 7, 14, 6, 13, 5, 12, 4, 11, 3, 10, 2, 9, 1, 8, 15]          # physical sector -> DOS 3.3 logical
PRO_L2P = [0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15]          # ProDOS logical -> physical

def enc62(src):
    work = []; off = 0xAC
    while off != 0x02:
        v = 0
        for d in (0x56, 0x56, 0x53):
            a = src[off]; v = ((v << 2) | ((a & 1) << 1) | ((a & 2) >> 1)) & 0xFF; off = (off - d) & 0xFF
        work.append((v << 2) & 0xFF)
    work[-2] &= 0x3F; work[-1] &= 0x3F
    work += list(src)
    out = []; s = 0
    for w in work: out.append(WT[(s ^ w) >> 2]); s = w
    out.append(WT[s >> 2]); return out

def dec62(n):
    vals = [RT[x] for x in n]; s = 0; seq = []
    for v in vals[:342]: s ^= v; seq.append(s)
    if s ^ vals[342]: return None
    aux = seq[:86]; pri = seq[86:]; out = bytearray(256)
    for i in range(256):
        a = aux[i % 86] >> (2 * (i // 86)); out[i] = ((pri[i] << 2) | ((a & 1) << 1) | ((a & 2) >> 1)) & 0xFF
    return bytes(out)

def fourfour(b): return [((b >> 1) | 0xAA), (b | 0xAA)]

def track_fields(dsk, t):
    """Yield ('sync', n) and ('bytes', [...]) pieces for one 16-sector track."""
    yield ('sync', 40)
    for p in range(16):
        vol, ck = 254, 254 ^ t ^ p
        yield ('bytes', [0xD5, 0xAA, 0x96] + fourfour(vol) + fourfour(t) + fourfour(p) + fourfour(ck) + [0xDE, 0xAA, 0xEB])
        yield ('sync', 6)
        L = DOS_P2L[p]
        yield ('bytes', [0xD5, 0xAA, 0xAD] + enc62(dsk[(t * 16 + L) * 256:(t * 16 + L + 1) * 256]) + [0xDE, 0xAA, 0xEB])
        yield ('sync', 16)

def to_po(dsk):
    out = bytearray(143360)
    for t in range(35):
        for pl in range(16):
            phys = PRO_L2P[pl]; dl = DOS_P2L[phys]
            out[(t * 16 + pl) * 256:(t * 16 + pl + 1) * 256] = dsk[(t * 16 + dl) * 256:(t * 16 + dl + 1) * 256]
    return bytes(out)

def to_nib(dsk):
    out = bytearray()
    for t in range(35):
        tr = []
        for kind, v in track_fields(dsk, t): tr += [0xFF] * v if kind == 'sync' else v
        assert len(tr) <= 6656, len(tr)
        tr += [0xFF] * (6656 - len(tr)); out += bytes(tr)
    return bytes(out)

def track_bits(dsk, t):
    bits = []
    for kind, v in track_fields(dsk, t):
        if kind == 'sync':
            for _ in range(v): bits += [1] * 8 + [0, 0]          # self-sync FF: 10 bit cells
        else:
            for b in v: bits += [(b >> (7 - i)) & 1 for i in range(8)]
    return bits

def to_woz(dsk, creator='WARGAMES mk_images.py'):
    tracks = [track_bits(dsk, t) for t in range(35)]
    blocks = 13
    info = bytearray(60)
    info[0] = 2; info[1] = 1; info[2] = 0; info[3] = 0; info[4] = 1
    info[5:37] = creator.encode().ljust(32, b' ')[:32]
    info[37] = 1; info[38] = 1; info[39] = 32
    struct.pack_into('<HHH', info, 40, 0, 48, blocks)
    tmap = bytearray([0xFF] * 160)
    for t in range(35):
        for q in (4 * t - 1, 4 * t, 4 * t + 1):
            if 0 <= q < 160: tmap[q] = t
    trk = bytearray(1280); data = bytearray()
    for t, bits in enumerate(tracks):
        raw = bytearray((len(bits) + 7) // 8)
        for i, b in enumerate(bits):
            if b: raw[i >> 3] |= 0x80 >> (i & 7)
        assert len(raw) <= blocks * 512
        struct.pack_into('<HHI', trk, t * 8, 3 + t * blocks, blocks, len(bits))
        data += raw + bytes(blocks * 512 - len(raw))
    body = b'INFO' + struct.pack('<I', 60) + bytes(info) + b'TMAP' + struct.pack('<I', 160) + bytes(tmap)
    body += b'TRKS' + struct.pack('<I', 1280 + len(data)) + bytes(trk) + bytes(data)
    assert 12 + 8 + 60 + 8 + 160 + 8 + 1280 == 1536
    return b'WOZ2\xff\n\r\n' + struct.pack('<I', zlib.crc32(body) & 0xFFFFFFFF) + body

# ------------------------------------------------------------------ independent decoders
def sectors_from_nibbles(stream, t, img, seen):
    n = len(stream); s2 = stream + stream[:800]
    i = 0
    while i < n:
        if s2[i] == 0xD5 and s2[i + 1] == 0xAA and s2[i + 2] == 0x96:
            f = s2[i + 3:i + 11]
            vol, trk, sec, ck = [((f[2 * k] << 1) | 1) & f[2 * k + 1] for k in range(4)]
            if vol ^ trk ^ sec ^ ck == 0 and trk == t:
                j = i + 14
                while j < i + 60 and not (s2[j] == 0xD5 and s2[j + 1] == 0xAA and s2[j + 2] == 0xAD): j += 1
                seg = s2[j + 3:j + 346]
                try: d = dec62(seg) if len(seg) == 343 else None
                except KeyError: d = None                         # a field cut at the loop point: it is read whole elsewhere
                if d is not None:
                    L = DOS_P2L[sec]; img[(t * 16 + L) * 256:(t * 16 + L + 1) * 256] = d; seen.add((t, sec))
            i += 14
        else: i += 1

def check_nib(nib):
    img = bytearray(143360); seen = set()
    for t in range(35): sectors_from_nibbles(list(nib[t * 6656:(t + 1) * 6656]), t, img, seen)
    return bytes(img), len(seen)

def check_woz(woz):
    assert woz[:8] == b'WOZ2\xff\n\r\n' and struct.unpack('<I', woz[8:12])[0] == zlib.crc32(woz[12:]) & 0xFFFFFFFF, 'header/crc'
    p = 12; chunks = {}
    while p < len(woz):
        cid = woz[p:p + 4]; size = struct.unpack('<I', woz[p + 4:p + 8])[0]; chunks[cid] = (p + 8, size); p += 8 + size
    tmap = woz[chunks[b'TMAP'][0]:chunks[b'TMAP'][0] + 160]; trks = chunks[b'TRKS'][0]
    img = bytearray(143360); seen = set()
    for t in range(35):
        idx = tmap[4 * t]; sb, bc, nbits = struct.unpack('<HHI', woz[trks + idx * 8:trks + idx * 8 + 8])
        raw = woz[sb * 512:sb * 512 + bc * 512]
        bits = [(raw[i >> 3] >> (7 - (i & 7))) & 1 for i in range(nbits)]
        bits = bits + bits[:4000]                                  # the track is a loop
        nibs = []; sh = 0
        for b in bits:                                             # Disk II latch: shift until the high bit is set
            sh = ((sh << 1) | b) & 0xFF
            if sh & 0x80: nibs.append(sh); sh = 0
        sectors_from_nibbles(nibs, t, img, seen)
    return bytes(img), len(seen)

def check_po(po, dsk): return to_po(dsk) == po and all(
    po[(t * 16 + pl) * 256:(t * 16 + pl + 1) * 256] == dsk[(t * 16 + DOS_P2L[PRO_L2P[pl]]) * 256:(t * 16 + DOS_P2L[PRO_L2P[pl]] + 1) * 256]
    for t in range(35) for pl in range(16))

if __name__ == '__main__':
    src, base = sys.argv[1], sys.argv[2]
    dsk = open(src, 'rb').read(); assert len(dsk) == 143360
    outs = {'.do': dsk, '.po': to_po(dsk), '.nib': to_nib(dsk), '.woz': to_woz(dsk)}
    for ext, b in outs.items(): open(base + ext, 'wb').write(b)
    n_img, n_sec = check_nib(outs['.nib']); w_img, w_sec = check_woz(outs['.woz'])
    print('nib', 'OK' if n_img == dsk and n_sec == 560 else f'BAD {n_sec}', '| woz', 'OK' if w_img == dsk and w_sec == 560 else f'BAD {w_sec}',
          '| po', 'OK' if check_po(outs['.po'], dsk) else 'BAD', '| do identical')
