#!/usr/bin/env python3
"""
WARGAMES disk builder.
Tokenizes Applesoft BASIC source files and writes them to a DOS 3.3 disk image.
"""
import os
import struct
import sys

# Applesoft token table — descending by length so longest match wins
APPLESOFT_TOKENS = [
    ("HCOLOR=", 0x92), ("HGR2",   0x90), ("HGR",    0x91),
    ("HPLOT",   0x93), ("HTAB",   0x96), ("HLIN",   0x8E),
    ("HOME",    0x97), ("HIMEM:", 0xA3), ("LOMEM:", 0xA4),
    ("ROT=",    0x98), ("SCALE=", 0x99), ("SHLOAD", 0x9A),
    ("COLOR=",  0xA0), ("SPEED=", 0xA9), ("PRINT",  0xBA),
    ("ONERR",   0xA5), ("RESUME", 0xA6), ("RECALL", 0xA7),
    ("STORE",   0xA8), ("TRACE",  0x9B), ("NOTRACE",0x9C),
    ("NORMAL",  0x9D), ("INVERSE",0x9E), ("FLASH",  0x9F),
    ("RESTORE", 0xAE), ("GOSUB",  0xB0), ("RETURN", 0xB1),
    ("GOTO",    0xAB), ("GET",    0xBE), ("INPUT",  0x84),
    ("DIM",     0x86), ("READ",   0x87), ("DATA",   0x83),
    ("THEN",    0xC4), ("STEP",   0xC7), ("POKE",   0xB9),
    ("PEEK",    0xE2), ("CALL",   0x8C), ("WAIT",   0xB5),
    ("DRAW",    0x94), ("XDRAW",  0x95), ("DEF",    0xB8),
    ("TEXT",    0x89), ("CLEAR",  0xBD), ("VTAB",   0xA2),
    ("TAB(",    0xC0), ("SPC(",   0xC3), ("SCRN(",  0xD7),
    ("LEFT$",   0xE8), ("RIGHT$", 0xE9), ("MID$",   0xEA),
    ("STR$",    0xE4), ("CHR$",   0xE7), ("ASC",    0xE6),
    ("LEN",     0xE3), ("VAL",    0xE5), ("SGN",    0xD2),
    ("INT",     0xD3), ("ABS",    0xD4), ("USR",    0xD5),
    ("FRE",     0xD6), ("PDL",    0xD8), ("POS",    0xD9),
    ("SQR",     0xDA), ("RND",    0xDB), ("LOG",    0xDC),
    ("EXP",     0xDD), ("COS",    0xDE), ("SIN",    0xDF),
    ("TAN",     0xE0), ("ATN",    0xE1), ("REM",    0xB2),
    ("STOP",    0xB3), ("PLOT",   0x8D), ("VLIN",   0x8F),
    ("END",     0x80), ("FOR",    0x81), ("NEXT",   0x82),
    ("DEL",     0x85), ("PR#",    0x8A), ("IN#",    0x8B),
    ("POP",     0xA1), ("LET",    0xAA), ("RUN",    0xAC),
    ("IF",      0xAD), ("ON",     0xB4), ("LOAD",   0xB6),
    ("SAVE",    0xB7), ("CONT",   0xBB), ("LIST",   0xBC),
    ("NEW",     0xBF), ("TO",     0xC1), ("FN",     0xC2),
    ("AT",      0xC5), ("NOT",    0xC6), ("AND",    0xCD),
    ("OR",      0xCE), ("FN",     0xC2),
    ("&",       0xAF),
]
# Single-char operators tokenized
SINGLE_TOKENS = {
    '+': 0xC8, '-': 0xC9, '*': 0xCA, '/': 0xCB, '^': 0xCC,
    '>': 0xCF, '=': 0xD0, '<': 0xD1,
}

def tokenize_line(text):
    """Tokenize a single line's body (after the line number).
    Mirrors Applesoft's input tokenizer: strips spaces outside of strings
    and REM/DATA content (DATA keeps its spaces too are stripped outside strings).
    Returns bytes."""
    out = bytearray()
    i = 0
    n = len(text)
    in_string = False
    in_data = False
    in_rem = False
    while i < n:
        c = text[i]
        if in_rem:
            out.append(ord(c))
            i += 1
            continue
        if in_string:
            out.append(ord(c))
            i += 1
            if c == '"':
                in_string = False
            continue
        if c == '"':
            out.append(ord('"'))
            i += 1
            in_string = True
            continue
        if in_data:
            if c == ':':
                in_data = False
                # fall through to standard handling of ':' (literal)
            elif c == ' ':
                # Strip spaces between DATA items (outside strings)
                i += 1
                continue
            else:
                out.append(ord(c))
                i += 1
                continue
        # Strip whitespace outside strings and REM
        if c == ' ' or c == '\t':
            i += 1
            continue
        # Try to match longest keyword at this position
        matched = False
        upper = text[i:].upper()
        for kw, tok in APPLESOFT_TOKENS:
            if upper.startswith(kw):
                out.append(tok)
                i += len(kw)
                matched = True
                if tok == 0xB2:  # REM
                    in_rem = True
                elif tok == 0x83:  # DATA
                    in_data = True
                break
        if matched:
            continue
        if c in SINGLE_TOKENS:
            out.append(SINGLE_TOKENS[c])
            i += 1
            continue
        if c.islower():
            out.append(ord(c.upper()))
        else:
            out.append(ord(c))
        i += 1
    return bytes(out)


def tokenize_program(source_text, verbose=False):
    """Tokenize an entire BASIC program (newline-separated source lines).
    Returns bytes starting at $0801 layout.
    """
    load_addr = 0x0801
    lines = []
    for raw in source_text.splitlines():
        s = raw.rstrip()
        if not s:
            continue
        # Line number parse
        j = 0
        while j < len(s) and s[j].isdigit():
            j += 1
        if j == 0:
            continue
        line_num = int(s[:j])
        rest = s[j:]
        if rest.startswith(' '):
            rest = rest[1:]
        body = tokenize_line(rest)
        lines.append((line_num, body))
    # Sort by line number
    lines.sort(key=lambda t: t[0])
    # Assemble with next-line pointers
    out = bytearray()
    pos = load_addr
    chunks = []
    for ln, body in lines:
        # 2 pointer + 2 line# + body + 0x00 terminator
        line_len = 2 + 2 + len(body) + 1
        next_addr = pos + line_len
        chunk = bytearray()
        chunk += struct.pack('<H', next_addr)
        chunk += struct.pack('<H', ln)
        chunk += body
        chunk.append(0x00)
        chunks.append(bytes(chunk))
        pos = next_addr
    # Program terminator: pointer = 0
    chunks.append(b'\x00\x00')
    program = b''.join(chunks)
    if verbose:
        print(f"  Tokenized {len(lines)} lines → {len(program)} bytes")
    return program


# ---------- DOS 3.3 disk writer ----------

TRACKS = 35
SECTORS = 16
SECSIZE = 256
DISKSIZE = TRACKS * SECTORS * SECSIZE  # 143360

CATALOG_TRACK = 0x11
VTOC_SECTOR = 0

def ts_offset(track, sector):
    return (track * SECTORS + sector) * SECSIZE


def read_sector(disk, track, sector):
    off = ts_offset(track, sector)
    return bytearray(disk[off:off+SECSIZE])


def write_sector(disk, track, sector, data):
    off = ts_offset(track, sector)
    assert len(data) == SECSIZE
    disk[off:off+SECSIZE] = data


def init_vtoc(disk):
    """Create a fresh VTOC and empty catalog chain."""
    vtoc = bytearray(SECSIZE)
    vtoc[0] = 0x04         # unused
    vtoc[1] = CATALOG_TRACK  # first catalog track
    vtoc[2] = SECTORS - 1    # first catalog sector (F)
    vtoc[3] = 3             # DOS version
    vtoc[6] = 254           # volume number
    vtoc[0x27] = 122        # max track/sector pairs per T/S list
    vtoc[0x30] = CATALOG_TRACK  # last track where sectors allocated
    vtoc[0x31] = 1          # direction (+1)
    vtoc[0x34] = TRACKS
    vtoc[0x35] = SECTORS
    vtoc[0x36] = SECSIZE & 0xFF
    vtoc[0x37] = (SECSIZE >> 8) & 0xFF
    # Free-sector bitmap at $38-$BF: 4 bytes per track (32 tracks fit in table layout).
    # Each track: 2 bytes used (16 sectors). bits 15..0 = sector 15..0; 1=free.
    for t in range(TRACKS):
        off = 0x38 + t * 4
        if t == 0:
            # Track 0: all used (DOS boot)
            vtoc[off] = 0
            vtoc[off+1] = 0
        elif t == CATALOG_TRACK:
            # Track 17: sector 0 (VTOC) and sector 15 (first catalog) marked used; others free
            # Bitmap layout: byte 0 holds bits 15..8 (sectors 15,14,13,12,11,10,9,8),
            #                byte 1 holds bits 7..0  (sectors 7..0)
            vtoc[off] = 0x7F  # bit15 clear (sector 15 used), bits 14..8 free
            vtoc[off+1] = 0xFE  # bit 0 clear (sector 0 used), rest free
        else:
            vtoc[off] = 0xFF
            vtoc[off+1] = 0xFF
        vtoc[off+2] = 0
        vtoc[off+3] = 0
    write_sector(disk, CATALOG_TRACK, VTOC_SECTOR, vtoc)
    # Build catalog chain: sector 15 → 14 → 13 → ... → 1 → 0 (end marker)
    # Each catalog sector: byte 1 = next track (same track), byte 2 = next sector.
    for s in range(SECTORS - 1, 0, -1):
        cat = bytearray(SECSIZE)
        if s > 1:
            cat[1] = CATALOG_TRACK
            cat[2] = s - 1
        else:
            cat[1] = 0
            cat[2] = 0
        write_sector(disk, CATALOG_TRACK, s, cat)


def find_free_sector(disk):
    """Scan VTOC bitmap and return (track, sector) of a free sector; marks it used."""
    vtoc = read_sector(disk, CATALOG_TRACK, VTOC_SECTOR)
    # Scan tracks away from catalog track (17), outward
    track_order = []
    for t in range(CATALOG_TRACK - 1, 0, -1):
        track_order.append(t)
    for t in range(CATALOG_TRACK + 1, TRACKS):
        track_order.append(t)
    for t in track_order:
        off = 0x38 + t * 4
        high = vtoc[off]
        low = vtoc[off+1]
        for s in range(SECTORS):
            if s < 8:
                mask = 1 << s
                if low & mask:
                    vtoc[off+1] = low & ~mask
                    write_sector(disk, CATALOG_TRACK, VTOC_SECTOR, vtoc)
                    return (t, s)
            else:
                mask = 1 << (s - 8)
                if high & mask:
                    vtoc[off] = high & ~mask
                    write_sector(disk, CATALOG_TRACK, VTOC_SECTOR, vtoc)
                    return (t, s)
    raise RuntimeError("Disk full")


def allocate_sectors(disk, n):
    """Allocate n free sectors; return list of (track, sector)."""
    out = []
    for _ in range(n):
        out.append(find_free_sector(disk))
    return out


def write_basic_file(disk, name, program_bytes):
    """Write an Applesoft BASIC file to the disk."""
    # File binary: 2-byte length + program bytes
    file_bytes = struct.pack('<H', len(program_bytes)) + program_bytes

    # Determine data sectors needed
    data_sectors_needed = (len(file_bytes) + SECSIZE - 1) // SECSIZE
    # Each T/S list sector holds up to 122 pairs. For our files one T/S list is enough.
    tsl_sectors_needed = (data_sectors_needed + 121) // 122
    if tsl_sectors_needed < 1:
        tsl_sectors_needed = 1

    # Allocate T/S list sectors first, then data sectors
    tsl_locs = allocate_sectors(disk, tsl_sectors_needed)
    data_locs = allocate_sectors(disk, data_sectors_needed)

    # Write T/S list sectors
    for i, (t, s) in enumerate(tsl_locs):
        sec = bytearray(SECSIZE)
        # Byte 0: unused. Bytes 1-2: next T/S list T/S (0,0 if last)
        if i + 1 < len(tsl_locs):
            sec[1] = tsl_locs[i+1][0]
            sec[2] = tsl_locs[i+1][1]
        # Bytes 5-6: sector offset of first T/S pair in file
        sec[5] = (i * 122) & 0xFF
        sec[6] = (i * 122) >> 8
        # T/S pairs at offset 0x0C, each pair is (track, sector)
        start = i * 122
        end = min(start + 122, data_sectors_needed)
        for pi, di in enumerate(range(start, end)):
            sec[0x0C + pi * 2]     = data_locs[di][0]
            sec[0x0C + pi * 2 + 1] = data_locs[di][1]
        write_sector(disk, t, s, sec)

    # Write data sectors
    for i, (t, s) in enumerate(data_locs):
        chunk = file_bytes[i*SECSIZE:(i+1)*SECSIZE]
        sec = bytearray(SECSIZE)
        sec[:len(chunk)] = chunk
        write_sector(disk, t, s, sec)

    # Add catalog entry
    total_sectors = len(tsl_locs) + len(data_locs)
    add_catalog_entry(disk, name, tsl_locs[0], 0x02, total_sectors)


def add_catalog_entry(disk, name, first_tsl_loc, file_type, length_sectors):
    """Insert a file into first available catalog slot."""
    # Start at track 17, sector 15 and chain backward
    track = CATALOG_TRACK
    sector = SECTORS - 1  # 15
    while True:
        cat = read_sector(disk, track, sector)
        # 7 file entries per sector, each 35 bytes, starting at offset 0x0B
        for i in range(7):
            off = 0x0B + i * 35
            track_byte = cat[off]
            if track_byte == 0 or track_byte == 0xFF:
                # Free slot (0=never used, 0xFF=deleted)
                cat[off]     = first_tsl_loc[0]
                cat[off + 1] = first_tsl_loc[1]
                cat[off + 2] = file_type
                # Filename: 30 bytes padded with spaces, high-bit set
                padded = (name.upper() + ' ' * 30)[:30]
                fnbytes = bytes([ord(c) | 0x80 for c in padded])
                cat[off + 3:off + 33] = fnbytes
                cat[off + 33] = length_sectors & 0xFF
                cat[off + 34] = (length_sectors >> 8) & 0xFF
                write_sector(disk, track, sector, cat)
                return
        # Follow catalog chain
        next_t = cat[1]
        next_s = cat[2]
        if next_t == 0 and next_s == 0:
            raise RuntimeError("Catalog full")
        track = next_t
        sector = next_s


def build_disk(outpath, files):
    disk = bytearray(DISKSIZE)
    init_vtoc(disk)
    # Write DOS 3.3 boot sector marker so Virtual ][ recognizes DOS 3.3 (not booted, but formatted)
    # The disk won't boot without actual DOS 3.3 image, but we can PR#6 and CATALOG works.
    # For an un-bootable but readable disk, this is enough.
    for name, source_path in files:
        with open(source_path) as f:
            src = f.read()
        print(f"Tokenizing {source_path} → {name}")
        prog = tokenize_program(src, verbose=True)
        write_basic_file(disk, name, prog)
    # Simple HELLO handling: if "HELLO" is already in files, nothing extra; otherwise skip.
    with open(outpath, 'wb') as f:
        f.write(disk)
    print(f"\nWrote {outpath} ({len(disk)} bytes)")


if __name__ == "__main__":
    files = [
        ("HELLO",    "/home/claude/HELLO.BAS"),
        ("TITLE",    "/home/claude/TITLE.BAS"),
        ("WARGAMES", "/home/claude/WARGAMES.BAS"),
        ("MAP",      "/home/claude/MAP.BAS"),
        ("CHESS",    "/home/claude/CHESS.BAS"),
        ("POKER",    "/home/claude/POKER.BAS"),
        ("HEARTS",   "/home/claude/HEARTS.BAS"),
        ("BRIDGE",   "/home/claude/BRIDGE.BAS"),
    ]
    build_disk("/home/claude/WARGAMES_v2.dsk", files)
