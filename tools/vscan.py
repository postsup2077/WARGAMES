"""Scan Apple II disk images for the WARGAMES-boot DOS virus.
Signatures (all from disassembly of the infected boot tracks):
  HOOK    : RWTS pre/post hook  AD 00 9C C9 AD D0 03 20 E9 9C / 20 52 9C
  INSTALL : self-locating installer 20 4A FF A6 49 9A 38 68 E9 09 85 FE
  RWTSJMP : RWTS entry patched to JMP $BCDF (4C DF BC) at the $BD00 sector
  MARKER  : VTOC byte $FF == 2  (disk already written by the virus)
"""
import sys, os
SIG_HOOK = bytes.fromhex('AD009CC9ADD0032052 9C'.replace(' ',''))
SIG_HOOK2 = bytes.fromhex('AD009CC9ADD00320E99C')
SIG_INST = bytes.fromhex('204AFFA6499A3868E90985FE')
def scan(path):
    d = open(path, 'rb').read()
    ext = os.path.splitext(path)[1].lower()
    res = {'file': path, 'size': len(d)}
    if len(d) != 143360 and ext not in ('.dsk', '.do', '.po'):
        res['status'] = 'NOT SCANNED (nibble/woz format)'; return res
    body = d[:3 * 4096]
    res['hook'] = SIG_HOOK in d or SIG_HOOK2 in d
    res['install'] = SIG_INST in d
    res['rwtsjmp'] = d[7*256:7*256+3] == bytes([0x4C, 0xDF, 0xBC])
    res['rwts_clean'] = d[7*256:7*256+4] == bytes([0x84, 0x48, 0x85, 0x49])
    res['marker'] = len(d) == 143360 and d[17*4096 + 0xFF] == 2
    inf = res['hook'] or res['install'] or res['rwtsjmp']
    res['status'] = 'INFECTED' if inf else ('MARKED ONLY (VTOC $FF=2)' if res['marker'] else 'clean')
    return res
if __name__ == '__main__':
    for p in sys.argv[1:]:
        r = scan(p); print(f"{r['status']:32s} {os.path.basename(p)}  " + ' '.join(k for k in ('hook','install','rwtsjmp','marker','rwts_clean') if r.get(k)))
