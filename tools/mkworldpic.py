"""Pre-render the MAP world coastlines into HGR page images so the big board appears at disk speed.
Runs a build whose MAP draws WORLD.BIN with HPLOT (the exact Applesoft line rasterizer), stops when the
coastlines are done, and dumps $2000-$3FF7.  Usage: python3 tools/mkworldpic.py DRAWDISK OUTDIR"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play, storyboard as sb
dsk, out = sys.argv[1], sys.argv[2]
for mode, disp, fn in (('color', '1', 'WORLDC.BIN'), ('mono', '2', 'WORLDM.BIN')):
    s = play.Session(dsk, seed=3, skip_title=True); s.options(display=disp)
    s.expect('LOGON:'); s._human(); s.m.key('BADHAM\r')
    assert sb.stop_in(s, 'MAP', 155)
    pic = bytes(s.m.peek(a) for a in range(0x2000, 0x3FF8))
    open(os.path.join(out, fn), 'wb').write(pic)
    print(fn, len(pic), 'bytes, lit bytes', sum(1 for b in pic if b & 0x7F))
