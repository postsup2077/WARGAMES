"""Build WORLD.BIN: world coastlines for the MAP big board, from Natural Earth 1:110m land (public domain).
Projection: Miller cylindrical, longitude -180..180 mapped to 0..255 (drawn at HGR x+12), Antarctica dropped.
Format: a ring starts with 255,254; then x,y byte pairs (x 0..254, y 0..159); 255,255 ends the data.
Usage: python3 tools/mkworld.py ne_110m_land.geojson src14/WORLD.BIN [preview.png]"""
import json, math, sys

W = 256                 # map width in HGR pixels (x 0..255, drawn at +12)
LAT_TOP, LAT_BOT = 83.7, -56.5
TOL = 0.55              # Douglas-Peucker tolerance in pixels
PIX_ASPECT = (4 / 280) / (3 / 192)   # width/height of one HGR pixel on a 4:3 screen

def miller(lat): return 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))
Y0, Y1 = miller(LAT_TOP), miller(LAT_BOT)
# stretched vertically like the film's board: 138 of the 160 rows above the status strip
H = 138
TOP = 6

def proj(lon, lat):
    lat = max(min(lat, LAT_TOP), LAT_BOT)
    x = (lon + 180) / 360 * (W - 1)
    y = TOP + (Y0 - miller(lat)) / (Y0 - Y1) * (H - 1)
    return x, y

def dp(pts, tol):
    if len(pts) < 3: return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-9
    best, idx = -1, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dy * px - dx * py + bx * ay - by * ax) / L if (dx or dy) else math.hypot(px - ax, py - ay)
        if d > best: best, idx = d, i
    if best <= tol: return [pts[0], pts[-1]]
    return dp(pts[:idx + 1], tol)[:-1] + dp(pts[idx:], tol)

def rings(geo):
    for f in geo['features']:
        g = f['geometry']
        polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for poly in polys:
            yield poly[0]

def build(geo):
    out = []
    for ring in rings(geo):
        if max(lat for lon, lat in ring) < -58: continue          # Antarctica
        lons = [lon for lon, lat in ring]; lats = [lat for lon, lat in ring]
        w_px = (max(lons) - min(lons)) / 360 * W; h_px = (max(lats) - min(lats)) / 140 * H
        if max(w_px, h_px) < 1.2: continue                        # specks
        if min(lats) > 60 and max(w_px, h_px) < 5: continue        # small Arctic islands blur into a blob
        pts = [proj(lon, lat) for lon, lat in ring]
        # split a closed ring in two so DP keeps its shape
        half = len(pts) // 2
        s = dp(pts[:half + 1], TOL)[:-1] + dp(pts[half:], TOL)
        q = []
        for x, y in s:
            p = (min(254, max(0, round(x))), min(159, max(0, round(y))))
            if not q or q[-1] != p: q.append(p)
        if len(set(q)) < 2: continue
        xs = [p[0] for p in q]; ys = [p[1] for p in q]
        if max(xs) - min(xs) < 2 and max(ys) - min(ys) < 2 and len(set(q)) < 3:
            q = [q[0], q[0]]                                      # tiny island: a dot
        out.append(q)
    return out

def encode(rs):
    b = bytearray()
    for q in rs:
        b += bytes([255, 254])
        for x, y in q: b += bytes([x, y])
    b += bytes([255, 255])
    return bytes(b)

def preview(rs, path, color):
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (280, 192), (4, 14, 6) if not color else (8, 9, 8)); d = ImageDraw.Draw(img)
    ink = (95, 255, 120) if not color else (60, 220, 60)
    for q in rs:
        pts = [(x + 12, y) for x, y in q]
        if len(pts) == 1 or len(set(pts)) == 1: d.point(pts[0], fill=ink)
        else: d.line(pts, fill=ink)
    img.resize((840, 576), Image.NEAREST).save(path)

if __name__ == '__main__':
    geo = json.load(open(sys.argv[1]))
    rs = build(geo); data = encode(rs)
    open(sys.argv[2], 'wb').write(data)
    print(f'map {W}x{H} at rows {TOP}..{TOP + H - 1}: {len(rs)} rings, {sum(len(q) for q in rs)} points, {len(data)} bytes')
    if len(sys.argv) > 3: preview(rs, sys.argv[3], False)
