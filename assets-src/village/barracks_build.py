# assets-src/village/barracks_build.py — the barracks (three stages): a palisaded yard with a gate, a weapon rack of spears
# and a straw training dummy, in front of a long turf-roofed timber hall with shields on its wall. The hall is a house plan
# (SPECS['barracks'], built by house_build.build_house); the yard is built from the kit's parts (beams, cyl, log_rows).
# exec() it into `hb` after lumber_camp_build.py (it reuses log_rows):
#   exec(open(root + '/barracks_build.py').read(), hb)
#   hb['make'](out_dir, at, atlas_png, kinds=('barracks',))                            # every stage and LOD
# Same conventions: metres, Blender +Z up, the gate faces -Y (glTF +Z), origin at the footprint centre.
import math

BK_HX, BK_HY = 4.0, 5.0  # footprint 8 x 10 m: the yard and the hall behind it
BK_PX, BK_PY = 3.85, 4.85  # palisade lines (stake centres): the sides and the front
BK_GATE = 1.1  # gate posts at x = +-BK_GATE
BK_STAKE = 1.7  # stake height to the foot of the point: low enough to see the yard over it
BK_RACK = (-3.35, -3.3, -1.5)  # weapon rack against the left palisade: x of its posts, y of its two ends
BK_DUMMY = (1.7, -2.3)
SPECS['barracks'] = dict(  # the hall: 7 x 3.9 m, its long side to the yard, no windows (so no glow file)
    hx=3.5, y_front=0.6, y_back=4.5, eave=2.5, porch=None, door_x=0.0, door_open=0.0, windows={}, bay=False, dormer=None,
    chimney=(-2.0, 3.3, 3.1, 2.2, 0.65), roof='turf', tips='dragon', walls='v', seeds=(101, 11))


def stake(b, x, y, h, r, n, point=0.24):
    """A sharpened palisade log standing on the ground; the point shows the lighter cut wood like the log ends."""
    a0 = b.rng.random() * math.tau if b.organic else math.pi / n
    lean = ((b.rng.random() - 0.5) * 0.04, (b.rng.random() - 0.5) * 0.04) if b.organic else (0.0, 0.0)
    bot = [(x + r * math.cos(a0 + math.tau * i / n), y + r * math.sin(a0 + math.tau * i / n), 0.0) for i in range(n)]
    top = [(px + lean[0], py + lean[1], h) for px, py, _ in bot]
    tip = (x + lean[0] * 1.1, y + lean[1] * 1.1, h + point)
    for i in range(n):
        j = (i + 1) % n
        b.face([bot[i], bot[j], top[j], top[i]], 'plank')
        b.face([top[i], top[j], tip], 'trim')
    b.face(list(reversed(bot)), 'plank')


def palisade_run(b, p0, p1, inward, height=None, rails=True):
    """Stakes side by side from p0 to p1 (both ends included), bound by two rails on the yard side. `height(y)` gives the
    stake height at y (default BK_STAKE); the far LOD is one board wall."""
    p0, p1, inward = Vector((*p0, 0)), Vector((*p1, 0)), Vector((*inward, 0))
    height = height or (lambda y: BK_STAKE)
    if DETAIL == 2:
        h = height(p0.y)
        b.beam(p0 + UP * h / 2, p1 + UP * h / 2, 0.2, h, 'plank', bow=0.0)
        return
    r, n = (0.11, 6) if DETAIL == 0 else (0.14, 4)
    count = max(1, round((p1 - p0).length / (2 * r)))
    for k in range(count + 1):
        p = p0.lerp(p1, k / count)
        stake(b, p.x, p.y, height(p.y) * (b.jitter(0.05) if b.organic else 1.0), r, n)
    if rails:
        for z in (0.5, height(p0.y) - 0.45):
            b.beam(p0 + inward * (r + 0.05) + UP * z, p1 + inward * (r + 0.05) + UP * z, 0.1, 0.12, 'beam')


def under_eave(y):
    """The side stakes reaching in under the hall's front eave stay low."""
    return 1.2 if y > -0.1 else BK_STAKE


def palisade(b, stage):
    """Stage 1 sets the left side and the front left; stage 2 closes the yard."""
    y_end = 0.45  # the sides run on under the hall's eave to its front wall
    palisade_run(b, (-BK_PX, -BK_PY), (-BK_GATE - 0.26, -BK_PY), (0, 1))
    palisade_run(b, (-BK_PX, -BK_PY + 0.25), (-BK_PX, y_end), (1, 0), under_eave)
    if stage == 2:
        palisade_run(b, (BK_GATE + 0.26, -BK_PY), (BK_PX, -BK_PY), (0, 1))
        palisade_run(b, (BK_PX, -BK_PY + 0.25), (BK_PX, y_end), (-1, 0), under_eave)
    for sx in (-1, 1):  # gate posts, and once finished the lintel and the two leaves swung in
        b.beam((sx * BK_GATE, -BK_PY, 0.0), (sx * BK_GATE, -BK_PY, 2.75), 0.28, 0.28, 'beam')
    if stage < 2:
        return
    b.beam((-BK_GATE - 0.35, -BK_PY, 2.5), (BK_GATE + 0.35, -BK_PY, 2.5), 0.24, 0.26, 'beam')
    if DETAIL == 2:
        return
    for sx in (-1, 1):
        th = math.radians(78)
        hinge = Vector((sx * (BK_GATE - 0.16), -BK_PY + 0.1, 0.0))
        ldir, nrm = Vector((-sx * math.cos(th), math.sin(th), 0)), Vector((math.sin(th), sx * math.cos(th), 0))
        for i in range(4):
            t = 0.12 + 0.235 * i
            b.beam(hinge + ldir * t + UP * 0.08, hinge + ldir * t + UP * 1.85, 0.22, 0.08, 'plank', up=nrm)
        for z in (0.45, 1.45):
            b.beam(hinge + ldir * 0.04 + nrm * 0.07 + UP * z, hinge + ldir * 0.92 + nrm * 0.07 + UP * z, 0.14, 0.06, 'beam', up=nrm)


def shield(b, c, facing, r, region, n=10, thick=0.04):
    """A round shield: a disc of boards (`region` painted on the face), an iron rim and boss. `facing` = where its face looks."""
    c, nrm = Vector(c), Vector(facing).normalized()
    a = nrm.cross(UP if abs(nrm.z) < 0.9 else Vector((1, 0, 0))).normalized()
    up = a.cross(nrm)
    ring = [c + (a * math.cos(math.tau * i / n) + up * math.sin(math.tau * i / n)) * r for i in range(n)]
    front = [p + nrm * thick for p in ring]
    b.face(front, region)
    b.face(list(reversed(ring)), 'plank')
    for i in range(n):
        j = (i + 1) % n
        b.face([ring[i], ring[j], front[j], front[i]], 'dark')
    if DETAIL == 0:
        o = c + nrm * thick
        boss = [o + (a * math.cos(math.tau * i / 6) + up * math.sin(math.tau * i / 6)) * 0.08 for i in range(6)]
        tip = o + nrm * 0.07
        for i in range(6):
            b.face([boss[i], boss[(i + 1) % 6], tip], 'dark')
        b.face(list(reversed(boss)), 'dark')


def spear(b, foot, lean_to, length=2.1):
    """A spear standing on its butt and leaning on `lean_to`: a light shaft and a leaf-shaped iron head (full detail)."""
    f = Vector(foot)
    d = (Vector(lean_to) - f).normalized()
    end = f + d * (length - 0.26)
    b.beam(f, end, 0.045, 0.045, 'trim', bow=0.0)
    if DETAIL > 0:
        return
    side = d.cross(UP).normalized()
    flat = side.cross(d)
    mid = end + d * 0.08
    ring = [mid + side * 0.045, mid + flat * 0.014, mid - side * 0.045, mid - flat * 0.014]
    tip = end + d * 0.26
    for i in range(4):
        j = (i + 1) % 4
        b.face([end, ring[j], ring[i]], 'dark')
        b.face([ring[i], ring[j], tip], 'dark')


def weapon_rack(b):
    """Two A-frame ends against the palisade, a top rail the spears lean on and a foot rail; five spears."""
    x, y0, y1 = BK_RACK
    for y in (y0, y1):
        b.beam((x, y, 0.0), (x, y, 1.5), 0.1, 0.1, 'beam')
        b.beam((x + 0.6, y, 0.0), (x + 0.05, y, 1.42), 0.08, 0.08, 'beam')
        b.beam((x - 0.05, y, 0.14), (x + 0.62, y, 0.14), 0.08, 0.08, 'beam')
    b.beam((x + 0.08, y0 - 0.1, 1.4), (x + 0.08, y1 + 0.1, 1.4), 0.08, 0.1, 'beam')
    b.beam((x + 0.5, y0, 0.2), (x + 0.5, y1, 0.2), 0.06, 0.08, 'beam')
    for k in range(5):
        y = y0 + 0.3 + k * (y1 - y0 - 0.6) / 4
        spear(b, (x + 0.42, y + (b.rng.random() - 0.5) * 0.06, 0.0), (x + 0.14, y, 1.4))
    if DETAIL == 0:  # a shield leaning on the foot of the rack
        shield(b, (x + 0.85, (y0 + y1) / 2, 0.36), (1, 0, 0.3), 0.36, 'carve')


def dummy(b):
    """A straw man on a post: a crossbar for arms, a bound straw body and head."""
    x, y = BK_DUMMY
    b.beam((x, y, 0.0), (x, y, 1.95), 0.14, 0.14, 'beam')
    b.beam((x - 0.55, y, 1.35), (x + 0.55, y, 1.35), 0.08, 0.08, 'beam')
    cyl(b, x, y, 0.75, 0.24, 0.75, 8, 'thatch', taper=0.85)
    cyl(b, x, y, 1.55, 0.15, 0.32, 8, 'thatch', taper=0.7)
    if DETAIL == 0:  # straw bundles on the arm ends, rope bands
        for sx in (-1, 1):
            cyl(b, x + sx * 0.5, y, 1.2, 0.09, 0.28, 6, 'thatch')
        for z in (0.95, 1.3):
            cyl(b, x, y, z, 0.235 - (z - 0.75) * 0.08, 0.05, 8, 'rope')
        cyl(b, x, y, 1.52, 0.13, 0.05, 8, 'rope')


def yard_props(b):
    """Rack, dummy, a bench and a water barrel by the hall, shields on its front wall."""
    weapon_rack(b)
    dummy(b)
    for k, x in enumerate((-2.62, -1.18, 1.18, 2.62)):
        shield(b, (x, 0.64, 1.35), (0, -1, 0), 0.34, ('carve', 'horn')[k % 2], 10 if DETAIL == 0 else 8)
    bx = -2.0
    b.box(bx, 0.28, 0.4, 1.5, 0.3, 0.06, 'plank')
    for sx in (-0.6, 0.6):
        b.box(bx + sx, 0.28, 0.0, 0.08, 0.24, 0.4, 'plank')
    cyl(b, 3.15, -0.3, 0.0, 0.3, 0.8, 8 if DETAIL == 0 else 6, 'plank')
    if DETAIL == 0:
        for z in (0.15, 0.55):
            cyl(b, 3.15, -0.3, z, 0.315, 0.07, 8, 'dark')


def build_barracks(detail=0, stage=2):
    b, g, ridge = build_house(detail, stage)  # the hall (rebuild() configured SPECS['barracks']); sets DETAIL
    if stage == 0:  # the hall's sills on its plinth, the yard's corners staked, logs for the palisade
        for sx in (-1, 1):
            b.beam((sx * BK_PX, -BK_PY, 0.0), (sx * BK_PX, -BK_PY, 0.6), 0.07, 0.07, 'beam')
            b.beam((sx * BK_GATE, -BK_PY, 0.0), (sx * BK_GATE, -BK_PY, 0.6), 0.07, 0.07, 'beam')
        log_rows(b, -0.6, -2.4, 2.4, 0.12, (4, 3, 2), 0.02)
        return b, g, ridge
    palisade(b, stage)
    if stage == 1:  # stakes waiting to be set
        log_rows(b, 2.2, -2.2, 2.0, 0.11, (4, 3), 0.02)
        return b, g, ridge
    if DETAIL < 2:
        yard_props(b)
    return b, g, ridge


def _barracks_meta():
    cx, cy, cbase, ch, _cw = SPECS['barracks']['chimney']
    return {'footprint': [2 * BK_HX, 2 * BK_HY], 'door': [0.0, BK_HY], 'chimney': [cx, cbase + ch + 0.25, -cy],
            'workSlots': [[-2.2, BK_HY + 0.9], [2.2, BK_HY + 0.9], [-BK_HX - 1.0, 1.0], [BK_HX + 1.0, 1.0]]}


BUILDERS.update({'barracks': build_barracks})
KIND_META.update({'barracks': _barracks_meta})
