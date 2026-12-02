# assets-src/village/age_build.py — the village in its other ages, Norse myth throughout. Today's kit is age 2 (the
# Town age), except its temple: the Town age gets a plainer hof here (temple_a2), and Pantheon's great stave temple, which
# stays the game's own, rises in the Golden age. Age 1 (the Founding age): sunken pit houses under thatch that reaches
# nearly to the ground, wattle gables, a small timber hof in a ship setting of rune stones. Age 3 (the Golden age): each
# age-2 model grown richer (shingles under gilded ridges, gilded dragons, pale dressed stone, shields, runes of the faith),
# the great temple gilded, with ravens at its door and the well of Urd at its back.
# exec() it into the namespace of house_build.py (`hb`) after the other builders. It registers '<type>_a1' and
# '<type>_a3' in BUILDERS / KIND_META, so rebuild() and make() export them as <type>_a<age>_s<stage>[_lod1|_lod2]:
#   exec(open(root + '/age_build.py').read(), hb)
#   hb['make'](out, at, atlas, kinds=[k + a for k in hb['AGE_KINDS'] for a in ('_a1', '_a3')])  # every stage and LOD
#   hb['make_temples'](out, at, atlas)  # temple_a1, temple_a2 and temple_a3, three LODs and the glow each
# Footprints, doors and work slots are the age-2 type's, so the sim's plans fit every age.
# Same conventions: metres, Blender +Z up, the door faces -Y (glTF +Z), origin at the footprint centre.
import math

from mathutils import Vector

Z = Vector((0, 0, 1))


def seg(full, mid, far):
    """A count by detail level (segments round a round thing)."""
    return (full, mid, far)[DETAIL]


def oface(b, pts, region, want, uvs=None, tone=None, shift=0.0):
    """A face wound to face `want`, kept out of the normal recalculation; `uvs` as face_uv's (metres along the strip, 0..1
    up it)."""
    p = [Vector(q) for q in pts]
    if (p[1] - p[0]).cross(p[2] - p[1]).dot(Vector(want)) < 0:
        p.reverse()
        uvs = list(reversed(uvs)) if uvs else uvs
    f = b.face_uv(p, region, uvs, tone, shift) if uvs else b.face(p, region, tone)
    f[b.fixed] = 1
    return f


def ring_pts(rx, ry, angles, z=0.0, cy=0.0):
    return [Vector((rx * math.cos(a), cy + ry * math.sin(a), z)) for a in angles]


def disc(b, rx, ry, z, n, region, cy=0.0, band=2.0, vspan=(0.0, 1.0)):
    """A flat elliptical top laid in rings `band` m wide, the strip running round each; `vspan` = the part of the strip
    across a ring."""
    angs = [-math.pi + 2 * math.pi * i / n for i in range(n)]
    va, vb = vspan
    if DETAIL == 2:
        pts = ring_pts(rx, ry, angs, z, cy)
        oface(b, pts, region, Z, [(p.x, (va + vb) / 2) for p in pts])
        return
    k = max(1, math.ceil(max(rx, ry) / band))
    centre = Vector((0, cy, z))
    for q in range(k):
        f0, f1 = q / k, (q + 1) / k
        inner, outer = ring_pts(rx * f0, ry * f0, angs, z, cy), ring_pts(rx * f1, ry * f1, angs, z, cy)
        u0, u1 = (rx + ry) / 2 * f0 * 2 * math.pi / n, (rx + ry) / 2 * f1 * 2 * math.pi / n
        shift = b.rng.random()
        for i in range(n):
            j = i + 1
            if q == 0:
                oface(b, [centre, outer[i], outer[j % n]], region, Z, [(0.0, vb), (i * u1, va), (j * u1, va)], shift=shift)
            else:
                oface(b, [inner[i], outer[i], outer[j % n], inner[j % n]], region, Z, [(i * u0, vb), (i * u1, va), (j * u1, va), (j * u0, vb)], shift=shift)


def footing(b, rx, ry, z1, n, cy=0.0, depth=0.3):
    """A ring of rough stones round an elliptical plan."""
    pts = [(p.x, p.y) for p in ring_pts(rx, ry, [-math.pi + 2 * math.pi * i / n for i in range(n)], 0, cy)]
    if DETAIL == 0:
        b.block_ring(pts, 0.0, z1, depth, 'stone_fit')
    else:
        b.prism(pts, 0.0, z1, 'stone_fit')


def plinth(b, x0, y0, x1, y1, z1, region='stone', depth=0.3):
    """Stones under the walls of a rectangle."""
    plan = [(x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    if DETAIL == 0:
        b.block_ring(plan, 0.0, z1, depth, region)
    else:
        b.prism(plan, 0.0, z1, region + '_fit' if region in ('stone', 'ashlar') else region)


def flat_wall(b, a, c, z0, z1, region, openings=(), band=None, tone=None):
    """The outer face of a straight wall from a to c (outward = to the right walking a -> c) with rectangular holes
    (u0, u1, zb, zt; u in metres from a). `band` lays the texture in courses that high, else the strip spans the wall."""
    A, C = Vector((a[0], a[1], 0)), Vector((c[0], c[1], 0))
    length = (C - A).length
    d = (C - A) / length
    n = Vector((d.y, -d.x, 0))
    us = sorted({0.0, length, *[min(length, max(0.0, u)) for o in openings for u in o[:2]]})
    zs = {z0, z1, *[min(z1, max(z0, z)) for o in openings for z in o[2:]]}
    if band:
        z = z0 + band
        while z < z1 - 1e-6:
            zs.add(z)
            z += band
    zs = sorted(zs)
    for u0, u1 in zip(us, us[1:]):
        for r0, r1 in zip(zs, zs[1:]):
            um, zm = (u0 + u1) / 2, (r0 + r1) / 2
            if u1 - u0 < 1e-4 or r1 - r0 < 1e-4 or any(o[0] < um < o[1] and o[2] < zm < o[3] for o in openings):
                continue
            base = z0 + math.floor((zm - z0) / band) * band if band else z0
            span = band if band else z1 - z0
            v0, v1 = (r0 - base) / span, (r1 - base) / span
            P = lambda u, z: A + d * u + Z * z  # noqa: E731
            oface(b, [P(u0, r0), P(u1, r0), P(u1, r1), P(u0, r1)], region, n, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], tone)
    return d, n


def walls_of(x0, y0, x1, y1):
    """The four walls of a rectangle, counterclockwise from the front left corner: (a, c) pairs."""
    return (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))


def gable_wall(b, axis, at, cen, half, z0, ridge, pitch, holes, region, want, band=None, cap=None):
    """A gable end in the plane `axis` = at ('y': the plane y = at, running along x), from cen - half to cen + half and
    from z0 up to the roof line ridge - |t - cen| * pitch (and no higher than `cap`), with rectangular holes
    (t0, t1, zb, zt). `band` lays the texture in courses that high, else the strip spans the gable."""
    P = (lambda t, z: (t, at, z)) if axis == 'y' else (lambda t, z: (at, t, z))  # noqa: E731
    top = lambda t: min(cap if cap else ridge, ridge - abs(t - cen) * pitch)  # noqa: E731
    levels = {z0} | {z for o in holes for z in o[2:]}
    if cap:
        levels.add(cap)
    if band:
        z = z0 + band
        while z < ridge:
            levels.add(z)
            z += band
    ts = {cen - half, cen + half, cen} | {t for o in holes for t in o[:2]}
    for z in levels:
        d = (ridge - z) / pitch
        ts |= {cen - d, cen + d}
    ts = sorted(t for t in ts if cen - half - 1e-6 <= t <= cen + half + 1e-6)
    span = band or ((cap or ridge) - z0)
    for ta, tb_ in zip(ts, ts[1:]):
        if tb_ - ta < 1e-4:
            continue
        ha, hb_ = top(ta), top(tb_)
        hmax = max(ha, hb_)
        tm = (ta + tb_) / 2
        cuts = sorted(z for z in levels if z0 - 1e-6 <= z < hmax - 1e-4) + [hmax]
        for r0, r1 in zip(cuts, cuts[1:]):
            if any(o[0] < tm < o[1] and o[2] - 1e-6 <= r0 and r1 <= o[3] + 1e-6 for o in holes):
                continue
            qa, qb = min(r1, ha), min(r1, hb_)
            base = z0 + math.floor((r0 - z0) / band + 1e-6) * band if band else z0
            pts, uvs = [P(ta, r0), P(tb_, r0)], [(ta, (r0 - base) / span), (tb_, (r0 - base) / span)]
            if qb > r0 + 1e-4:
                pts.append(P(tb_, qb))
                uvs.append((tb_, (qb - base) / span))
            if qa > r0 + 1e-4:
                pts.append(P(ta, qa))
                uvs.append((ta, (qa - base) / span))
            if len(pts) >= 3:
                oface(b, pts, region, want, uvs)


def courses(b, lo0, lo1, hi0, hi1, want, region, band=None, lip=0.05, thick=0.2, edge='beam'):
    """A roof face from its eave (lo0 -> lo1) up to hi0 -> hi1 (one point for a pyramid's apex), laid in courses `band` m
    deep, each lying a lip proud of the one above (one face without `band`), with its eave edge and underside."""
    lo0, lo1, hi0, hi1, want = Vector(lo0), Vector(lo1), Vector(hi0), Vector(hi1), Vector(want).normalized()
    deep = ((hi0 + hi1) / 2 - (lo0 + lo1) / 2).length
    nb = max(1, round(deep / band)) if band else 1
    width = (lo1 - lo0).length
    for k in range(nb):
        t0, t1 = k / nb, (k + 1) / nb
        push = want * lip if (k and band) else Vector()
        a0, a1 = lo0.lerp(hi0, t0) + push, lo1.lerp(hi1, t0) + push
        c0, c1 = lo0.lerp(hi0, t1), lo1.lerp(hi1, t1)
        shift = b.rng.random() if band else 0.0
        if (c1 - c0).length < 1e-4:
            oface(b, [a0, a1, c0], region, want, [(0, 0), (width, 0), (width / 2, 1)], shift=shift)
        else:
            oface(b, [a0, a1, c1, c0], region, want, [(0, 0), (width, 0), (width, 1), (0, 1)], shift=shift)
    if thick:
        down = -Z * thick
        out = Vector(((lo0 - hi0).x, (lo0 - hi0).y, 0)).normalized()
        oface(b, [lo0 + down, lo1 + down, lo1, lo0], edge, out)
        under = [lo0 + down, lo1 + down, hi1 + down, hi0 + down]
        oface(b, under[:3] if (hi1 - hi0).length < 1e-4 else under, edge, -want, tone=0.6)


def pitched_roof(b, axis, c, half, a0, a1, z_eave, pitch, region, far=None, band=None, thick=0.2, edge='beam', cap=None):
    """Two slopes meeting at a ridge along `axis` ('x' or 'y') over c = (x, y): eaves `half` m out either side at z_eave,
    running from a0 to a1 along the ridge, in courses `band` m deep (`far` = the stretched region past the mid detail),
    edges `thick`, the underside closed; `cap` = (region, width, height) of a ridge roll. Returns the ridge height and
    the point function P(across, along, z)."""
    ridge = z_eave + half * pitch
    cx, cy = c

    def P(ac, al, z):
        return Vector((cx + ac, cy + al, z)) if axis == 'y' else Vector((cx + al, cy + ac, z))

    A = Vector((1, 0, 0)) if axis == 'y' else Vector((0, 1, 0))
    L = Vector((0, 1, 0)) if axis == 'y' else Vector((1, 0, 0))
    full = DETAIL < 2
    for s in (-1, 1):
        lo0, lo1, hi0, hi1 = P(s * half, a0, z_eave), P(s * half, a1, z_eave), P(0, a0, ridge), P(0, a1, ridge)
        courses(b, lo0, lo1, hi0, hi1, A * s * pitch + Z, region if full else (far or region), band if full else None,
                thick=thick, edge=edge)
        for a, sg in ((a0, -1), (a1, 1)):
            p, q = P(s * half, a, z_eave), P(0, a, ridge)
            oface(b, [p - Z * thick, q - Z * thick, q, p], edge, L * sg)
    if cap:
        region_c, w, h = cap
        b.beam(P(0, a0 - 0.06, ridge + h * 0.2), P(0, a1 + 0.06, ridge + h * 0.2), w, h, region_c)
    return ridge, P


def gold_dragon(b, at, outward, scale):
    """A gilded dragon head (the temple's finial profile) rising from `at` and looking outward."""
    pts = [(u * scale * 0.85, v * scale * 0.85) for u, v in tb['DRAGON']]
    o = Vector(outward).normalized()
    b.extrude_profile(pts, Vector(at) - o * 0.12 * scale, o, o.cross(Z), 0.2 * scale, 'gold')


def crossed_boards(b, P, a, sg, ridge, pitch, length=1.5, ext=0.7, region='beam', tip=None, scale=0.6):
    """Bargeboards along both rakes of the gable at `a` along the ridge (sg = which way is out), crossing over the apex;
    `tip` = 'horn' (upturned horns), 'wood' (carved dragon heads) or 'dragon' (gilded ones)."""
    al = a + sg * 0.05
    for s in (-1, 1):
        p = P(s * length, al, ridge - length * pitch + 0.06)
        q = P(-s * ext, al, ridge + ext * pitch + 0.06)
        b.beam(p, q, 0.07, 0.26, region)
        if DETAIL == 2 or not tip:
            continue
        out = q - p
        out.z = 0
        out.normalize()
        if tip == 'horn':
            b.beam(q, q + out * 0.22 + Z * 0.38, 0.07, 0.12, 'horn')
        elif tip == 'wood':
            tb['dragon'](b, q - Z * 0.1, out, scale)
        else:
            gold_dragon(b, q - Z * 0.1, out, scale)


def lit_opening(b, g, a, c, u0, u1, zb, zt, depth=0.14, warm=True):
    """A wall opening's dark alcove and its light: the warm house light, or the cyan faith light (lit by day too)."""
    opening_fill(b, g, a, c, u0, u1, zb, zt, depth, glow=warm)
    if not warm:
        A, C = Vector((a[0], a[1], 0)), Vector((c[0], c[1], 0))
        d = (C - A).normalized()
        n = Vector((d.y, -d.x, 0))
        P = lambda u, z: A - n * 0.03 + d * u + Z * z  # noqa: E731
        g.quad([P(u0 + 0.06, zb + 0.02), P(u1 - 0.06, zb + 0.02), P(u1 - 0.06, zt - 0.06), P(u0 + 0.06, zt - 0.06)], 'trim', n, 1.0)


def standing_stone(b, c, out, h, w=0.95, t=0.55, base=0.0, region='stone_fit'):
    """A rough tapering slab, its broad face toward -out; returns the point on that face to carve a rune at."""
    c, out = Vector(c), Vector(out).normalized()
    side = out.cross(Z)
    lean = out * (0.12 * (b.rng.random() - 0.3))
    bot = [c + side * sx * w / 2 + out * sy * t / 2 + Z * (base - 0.1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    tp = [c + lean + side * sx * w * 0.33 + out * sy * t * 0.35 + Z * (base + h) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if b.organic:
        bot, tp = [b.rough(p, 0.05) for p in bot], [b.rough(p, 0.07) for p in tp]
    b.hexa(bot + tp, region, tone=b.jitter(0.08))
    return c + lean * 0.55 - out * t * 0.42 + Z * (base + h * 0.55)


def cairn(b, x, y, z, layers=((1.0, 7, 0.3), (0.75, 5, 0.28), (0.45, 4, 0.26))):
    """A heap of rough stones (the hörgr); returns the height of its top."""
    for k, (r, count, h) in enumerate(layers):
        for i in range(count):
            a = 2 * math.pi * (i + 0.5 * (k % 2)) / count
            b.box(x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a), z, r * 0.75, r * 0.6, h * b.jitter(0.12), 'stone_fit', tone=b.jitter(0.1))
        z += h * 0.9
    return z


def firewood(b, x, y):
    """Split logs stacked three, two, one, along y."""
    for row, count in enumerate((3, 2, 1)):
        for i in range(count):
            o = -0.17 * (count - 1) / 2 + 0.17 * i
            z = 0.09 + row * 0.15
            b.beam((x + o, y - 0.55, z), (x + o, y + 0.55, z), 0.15, 0.15, 'beam')


# ---------------------------------------------------------------- age 1: the pit houses
PIT = dict(floor=0.3, eave=0.6, slope=1.52, thick=0.3, inset=0.3, door_w=0.8, door_h=1.5)
PIT_TURF = ('house_c',)  # the big hall's roof is sods, the others thatch


def pit_plan():
    """For the configured type: the front edge, the ridge height and the door's x (moved in as far as the roof needs)."""
    T = PIT
    y0 = Y_PORCH if PORCH else Y_FRONT
    ridge = T['eave'] + HX * T['slope']
    room = (ridge - T['thick'] - T['floor'] - T['door_h'] - 0.15) / T['slope'] - T['door_w'] / 2
    return y0, ridge, max(-room, min(room, SPEC['door_x']))


def build_pit(detail=0, stage=2, kind='house_a'):
    """A sunken house: a thatched A-frame from nearly the ground to the ridge, two forked posts carrying the ridge, wattle
    gables, the door in the front one, crossed boards over both."""
    global DETAIL
    DETAIL = detail
    configure(kind)
    T = PIT
    y0, ridge, door_x = pit_plan()
    x0, x1, y1 = -HX, HX, Y_BACK
    cy = (y0 + y1) / 2
    fl, thick = T['floor'], T['thick']
    pitch = T['slope']
    yf, yb = y0 + T['inset'], y1 - T['inset']
    b, g = HB(31 + len(kind)), HB(5)
    plinth(b, x0 + 0.05, y0 + 0.05, x1 - 0.05, y1 - 0.05, fl, depth=0.35)
    oface(b, [(x0 + 0.1, y0 + 0.1, fl - 0.02), (x1 - 0.1, y0 + 0.1, fl - 0.02), (x1 - 0.1, y1 - 0.1, fl - 0.02), (x0 + 0.1, y1 - 0.1, fl - 0.02)],
          'soil', Z, [(x0, 0), (x1, 0), (x1, 0.4), (x0, 0.4)])
    under = ridge - thick
    for y, sg in ((yf, -1), (yb, 1)):  # the forked posts that carry the ridge
        p = Vector((0, y + sg * 0.08, 0))
        b.beam(p, p + Z * (under - 0.05), 0.22, 0.22, 'beam')
        if DETAIL == 0:
            for s in (-1, 1):
                b.beam(p + Z * (under - 0.35), p + Vector((s * 0.22, 0, under + 0.05)), 0.1, 0.1, 'beam')
    if stage == 0:
        for i in range(5):  # roof poles laid out beside
            y = y1 + 0.5 + i * 0.13
            b.beam((-HX * 0.7 + i * 0.1, y, 0.06 + (i % 2) * 0.1), (HX * 0.8 - i * 0.15, y + 0.05, 0.06 + (i % 2) * 0.1), 0.09, 0.09, 'beam')
        return b, g, under
    door = (door_x - T['door_w'] / 2, door_x + T['door_w'] / 2, fl, fl + T['door_h'])
    if stage == 1:
        # The ridge beam on its posts, the rafters, the gables woven knee high.
        b.beam((0, y0 + 0.1, under), (0, y1 - 0.1, under), 0.2, 0.2, 'beam')
        n = max(4, round((y1 - y0) / 0.75))
        for k in range(n):
            y = y0 + 0.2 + (y1 - y0 - 0.4) * k / (n - 1)
            for s in (-1, 1):
                b.beam((s * (HX - 0.1), y, T['eave'] - 0.05), (0, y, under + 0.1), 0.09, 0.09, 'beam')
        gable_wall(b, 'y', yf, 0.0, HX - 0.05, fl, under, pitch, [door], 'wattle', (0, -1, 0), band=0.5, cap=fl + 0.9)
        gable_wall(b, 'y', yb, 0.0, HX - 0.05, fl, under, pitch, [], 'wattle', (0, 1, 0), band=0.5, cap=fl + 0.6)
        return b, g, under
    gable_wall(b, 'y', yf, 0.0, HX - 0.05, fl, under, pitch, [door], 'wattle', (0, -1, 0), band=0.5)
    gable_wall(b, 'y', yb, 0.0, HX - 0.05, fl, under, pitch, [], 'wattle', (0, 1, 0), band=0.5)
    dx0, dx1, _, zt = door
    if DETAIL < 2:
        for x in (dx0, dx1):
            b.beam((x, yf - 0.06, fl), (x, yf - 0.06, zt + 0.12), 0.12, 0.12, 'beam')
        b.beam((dx0 - 0.15, yf - 0.06, zt + 0.08), (dx1 + 0.15, yf - 0.06, zt + 0.08), 0.12, 0.14, 'beam')
    lit_opening(b, g, (dx0, yf), (dx1, yf), 0.0, dx1 - dx0, fl, zt, 0.3)
    if DETAIL == 0:
        # A hide hung half across the doorway, firewood against the side, a chopping stump.
        oface(b, [(dx0 + 0.04, yf - 0.1, fl + 0.3), (dx0 + 0.42, yf - 0.1, fl + 0.25), (dx0 + 0.4, yf - 0.1, zt), (dx0 + 0.04, yf - 0.1, zt)],
              'rope', (0, -1, 0), tone=0.95)
        firewood(b, x1 + 0.25, cy + 0.3)
        cyl(b, HX * 0.5, y0 - 0.5, 0.0, 0.22, 0.42, 8, 'plank')
        if kind == 'house_b':  # a drying rack of hides beside
            for y in (cy - 0.9, cy + 0.9):
                b.beam((x0 - 0.5, y, 0.0), (x0 - 0.5, y, 1.7), 0.09, 0.09, 'beam')
            b.beam((x0 - 0.5, cy - 1.0, 1.62), (x0 - 0.5, cy + 1.0, 1.62), 0.07, 0.07, 'beam')
            for k, y in enumerate((cy - 0.5, cy + 0.15)):
                oface(b, [(x0 - 0.5, y, 0.7), (x0 - 0.5, y + 0.55, 0.75), (x0 - 0.5, y + 0.55, 1.6), (x0 - 0.5, y, 1.6)], 'horn', (-1, 0, 0), tone=0.85)
                oface(b, [(x0 - 0.5, y, 0.7), (x0 - 0.5, y + 0.55, 0.75), (x0 - 0.5, y + 0.55, 1.6), (x0 - 0.5, y, 1.6)], 'horn', (1, 0, 0), tone=0.7)
    turf = kind in PIT_TURF
    ridge_z, P = pitched_roof(b, 'y', (0.0, cy), HX, y0 - 0.05 - cy, y1 + 0.05 - cy, T['eave'], pitch,
                              'turf' if turf else 'thatch', 'turf' if turf else 'thatch', 2.0 if turf else 0.625, thick,
                              'soil' if turf else 'thatch', cap=('turf', 0.6, 0.3))
    for a, sg in ((y0 - 0.05 - cy, -1), (y1 + 0.05 - cy, 1)):
        crossed_boards(b, P, a, sg, ridge_z, pitch, length=1.3, ext=0.55, tip='horn' if kind == 'house_c' else None)
    return b, g, ridge_z


def pit_meta(kind):
    configure(kind)
    y0, ridge, _ = pit_plan()
    return {
        'footprint': [2 * HX, Y_BACK - y0],
        'door': [SPEC['door_x'], -y0],
        'chimney': [0.0, ridge + 0.35, -(Y_BACK - 0.9)],  # the smoke leaves by the ridge
        'workSlots': [[-HX + 0.1, -y0 + 1.1], [HX * 0.34, -y0 + 0.7], [0.0, -Y_BACK - 1.2], [HX + 1.2, 0.0]],
    }


def screen(b, a, c, z0, z1, region='wattle', band=0.5, holes=()):
    """A thin wall seen from both sides (fences, windbreaks, parapets): its face either way."""
    flat_wall(b, a, c, z0, z1, region, holes, band)
    length = math.dist(a, c)
    flat_wall(b, c, a, z0, z1, region, [(length - o[1], length - o[0], o[2], o[3]) for o in holes], band, tone=0.8)


# ---------------------------------------------------------------- age 1: the other kinds
SMITHY_HEARTH = (WS_FORGE[0], WS_FORGE[1] - 0.5)  # off the woven back wall


def build_smithy(detail=0, stage=2):
    """The Founding age's workshop: an open smithy on six forked posts under thatch, a woven windbreak at its back and
    sides, a stone hearth with its fire, a stone anvil, a quenching tub."""
    global DETAIL
    DETAIL = detail
    b, g = HB(53), HB(5)
    hx, hy = WS_HX, WS_HY
    fx, fy = SMITHY_HEARTH
    eave, pitch, thick = 1.9, 1.2, 0.25
    oface(b, [(-hx + 0.1, -hy + 0.1, 0.04), (hx - 0.1, -hy + 0.1, 0.04), (hx - 0.1, hy - 0.1, 0.04), (-hx + 0.1, hy - 0.1, 0.04)],
          'soil', Z, [(-hx, 0), (hx, 0), (hx, 0.4), (-hx, 0.4)])
    posts = [(sx * (hx - 0.3), y) for sx in (-1, 1) for y in (-hy + 0.35, 0.0, hy - 0.35)]
    under = eave + 0.5 * pitch - thick
    hearth = cairn(b, fx, fy, 0.0, ((0.75, 7, 0.32), (0.55, 5, 0.3)))
    if stage == 0:
        for x, y in posts:
            b.beam((x, y, 0.0), (x, y, 0.5), 0.09, 0.09, 'beam')
        log_rows(b, 0.0, -hy - 0.6, 3.2, 0.1, (3, 2), 0.02)
        return b, g, hearth
    for x, y in posts:
        b.beam((x, y, 0.0), (x, y, under), 0.18, 0.18, 'beam')
        if DETAIL == 0:
            for s in (-1, 1):
                b.beam((x, y, under - 0.3), (x + s * 0.18, y, under + 0.08), 0.08, 0.08, 'beam')
    for sx in (-1, 1):
        b.beam((sx * (hx - 0.3), -hy + 0.2, under + 0.05), (sx * (hx - 0.3), hy - 0.2, under + 0.05), 0.16, 0.16, 'beam')
    ridge = eave + (hx + 0.5) * pitch
    if stage == 1:
        b.beam((0, -hy - 0.2, ridge - thick), (0, hy + 0.2, ridge - thick), 0.18, 0.18, 'beam')
        for k in range(5):
            y = -hy + 0.2 + (2 * hy - 0.4) * k / 4
            for s in (-1, 1):
                b.beam((s * (hx + 0.3), y, eave + 0.2 * pitch), (0, y, ridge - thick + 0.05), 0.09, 0.09, 'beam')
        return b, g, ridge
    # Windbreaks: the back gable woven full height, the sides waist high; seen from inside too (the front is open).
    for want in ((0, 1, 0), (0, -1, 0)):
        gable_wall(b, 'y', hy - 0.3, 0.0, hx - 0.3, 0.0, ridge - thick, pitch, [], 'wattle', want, band=0.5)
    for sx in (-1, 1):
        screen(b, (sx * (hx - 0.3), hy - 0.3 if sx > 0 else -0.4), (sx * (hx - 0.3), -0.4 if sx > 0 else hy - 0.3), 0.0, 1.2)
    rz, P = pitched_roof(b, 'y', (0.0, 0.0), hx + 0.5, -hy - 0.4, hy + 0.4, eave, pitch, 'thatch', 'thatch', 0.625, thick, 'thatch',
                         cap=('turf', 0.55, 0.28))
    for a, sg in ((-hy - 0.4, -1), (hy + 0.4, 1)):
        crossed_boards(b, P, a, sg, rz, pitch, length=1.4, ext=0.55)
    # The hearth's fire, the anvil stone, the tub.
    g.quad([(fx - 0.3, fy - 0.3, hearth + 0.02), (fx + 0.3, fy - 0.3, hearth + 0.02), (fx + 0.3, fy + 0.3, hearth + 0.02), (fx - 0.3, fy + 0.3, hearth + 0.02)],
           'trim', Z, WARM + 1.2)
    if DETAIL < 2:
        b.box(-0.2, 0.8, 0.0, 0.7, 0.5, 0.55, 'stone_fit', tone=0.9)
        b.box(-0.2, 0.8, 0.55, 0.36, 0.2, 0.1, 'dark')
        cyl(b, 1.7, 0.3, 0.0, 0.3, 0.45, 8, 'plank', top='dark')
        log_rows(b, -1.0, -1.9, 1.4, 0.1, (3, 2), 0.02)
    return b, g, rz


def smithy_meta():
    meta = KIND_META['workshop']()
    meta['chimney'] = [SMITHY_HEARTH[0], 1.9 + (WS_HX + 0.5 - SMITHY_HEARTH[0]) * 1.2 + 0.2, -SMITHY_HEARTH[1]]
    return meta


def build_crib(detail=0, stage=2):
    """The Founding age's granary: a woven crib on four stilts capped with flat stones against the rats, under a thatch
    roof, a notched log for a ladder."""
    global DETAIL
    DETAIL = detail
    b, g = HB(73), HB(5)
    h = GR_H
    fl = 1.05
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (h - 0.35), sy * (h - 0.35)
            b.beam((x, y, 0.0), (x, y, 0.85), 0.18, 0.18, 'beam')
            cyl(b, x, y, 0.85, 0.3, 0.08, seg(8, 6, 6), 'stone_fit')
    if stage == 0:
        log_rows(b, 0.0, -h - 0.6, 2.4, 0.09, (3, 2), 0.02)
        return b, g, 0.93
    for y in (-h + 0.35, h - 0.35):
        b.beam((-h + 0.1, y, 0.98), (h - 0.1, y, 0.98), 0.16, 0.14, 'beam')
    b.box(0.0, 0.0, fl - 0.04, 2 * h - 0.3, 2 * h - 0.3, 0.06, 'plank')
    door = (-0.35, 0.35, fl, fl + 1.0)
    top = fl + (0.5 if stage == 1 else 1.4)
    c = h - 0.2
    for w, (a, cc) in enumerate(walls_of(-c, -c, c, c)):
        holes = [(c - 0.35, c + 0.35, fl, min(top, fl + 1.0))] if w == 0 and stage == 2 else []
        flat_wall(b, a, cc, fl, top, 'wattle', holes, 0.5)
    if stage == 1:
        return b, g, top
    pitch = 1.3
    rz, P = pitched_roof(b, 'y', (0.0, 0.0), c + 0.45, -c - 0.4, c + 0.4, top + 0.22 - 0.45 * pitch, pitch, 'thatch', 'thatch', 0.625, 0.22,
                         'thatch', cap=('turf', 0.45, 0.24))
    for y, want in ((-c, (0, -1, 0)), (c, (0, 1, 0))):
        gable_wall(b, 'y', y, 0.0, c, top - 0.02, rz - 0.22, pitch, [], 'wattle', want, band=0.5)
    opening_fill(b, g, (-c, -c), (c, -c), c + door[0], c + door[1], door[2], door[3], 0.25, glow=False)
    if DETAIL < 2:  # a notched log up to the door
        b.beam((0.1, -c - 1.0, 0.0), (0.0, -c - 0.12, fl), 0.2, 0.2, 'beam')
        crossed_boards(b, P, -c - 0.4, -1, rz, pitch, length=1.0, ext=0.4)
    return b, g, rz


def build_sweep_well(detail=0, stage=2):
    """The Founding age's well: a ring of rough stones round the dark water and a sweep: a long pole on a forked post,
    the bucket on a rope at one end, a stone lashed to the other."""
    global DETAIL
    DETAIL = detail
    b, g = HB(63), HB(5)
    n = seg(9, 7, 6)
    for i in range(n):
        a = math.tau * i / n
        b.box(0.72 * math.cos(a), 0.72 * math.sin(a), 0.0, 0.42, 0.42, 0.5 * b.jitter(0.12), 'stone_fit', tone=b.jitter(0.1))
    oface(b, [Vector((0.5 * math.cos(math.tau * i / 10), 0.5 * math.sin(math.tau * i / 10), 0.3)) for i in range(10)], 'dark', Z, tone=0.6)
    fork = Vector((0.75, 0.45, 0.0))
    b.beam(fork, fork + Z * 2.1, 0.18, 0.18, 'beam')
    for s in (-1, 1):
        b.beam(fork + Z * 1.8, fork + Vector((s * 0.15, 0, 2.3)), 0.09, 0.09, 'beam')
    pivot = fork + Z * 2.15
    tip = Vector((0.0, 0.0, 2.6))
    d = (tip - pivot).normalized()
    butt = pivot - d * 1.1
    butt.z = 1.3
    b.beam(butt, tip, 0.13, 0.13, 'beam')
    b.box(butt.x, butt.y, butt.z - 0.3, 0.4, 0.35, 0.35, 'stone_fit')
    if DETAIL < 2:
        b.beam(tip, (0.0, 0.0, 0.9), 0.03, 0.03, 'rope')
        cyl(b, 0.0, 0.0, 0.68, 0.16, 0.24, 8, 'plank')
    return b, g, 2.6


def build_log_camp(detail=0, stage=2):
    """The Founding age's lumber camp: logs piled under a lean-to of poles and thatch on forked posts, the chopping block."""
    global DETAIL
    DETAIL = detail
    b, g = HB(93), HB(5)
    chopping_block(b, stage)
    if stage == 0:
        for sx in (-1, 1):
            b.beam((sx * 2.1, LC_YF, 0.0), (sx * 2.1, LC_YF, 0.6), 0.07, 0.07, 'beam')
        log_rows(b, 0.4, 1.4, 1.6, 0.13, (3, 2, 1), 0.02)
        return b, g, 0.8
    front, back = LC_YF, LC_YB + 0.3
    hi, lo = 2.1, 0.35
    for x in (-2.1, 0.0, 2.1):
        b.beam((x, front, 0.0), (x, front, hi), 0.16, 0.16, 'beam')
        if DETAIL == 0:
            for s in (-1, 1):
                b.beam((x, front, hi - 0.3), (x + s * 0.17, front, hi + 0.08), 0.08, 0.08, 'beam')
    b.beam((-2.4, front, hi), (2.4, front, hi), 0.14, 0.14, 'beam')
    for x in (-2.0, -1.0, 0.0, 1.0, 2.0):
        b.beam((x, front - 0.2, hi + 0.05), (x, back + 0.1, lo - 0.05), 0.08, 0.08, 'beam')
    log_rows(b, -1.1, 1.7, 1.8, LC_R, (6, 5) if stage == 1 else (7, 6, 5), 0.02, 0.2)
    if stage == 1:
        return b, g, hi
    log_rows(b, 1.1, 1.7, 1.8, LC_R, (7, 6, 5, 4), 0.02, 0.3)
    courses(b, (-2.5, back + 0.2, lo), (2.5, back + 0.2, lo), (-2.5, front - 0.35, hi + 0.38), (2.5, front - 0.35, hi + 0.38),
            (0, (hi - lo) / (back - front), 1), 'thatch', 0.625 if DETAIL < 2 else None, thick=0.22, edge='thatch')
    return b, g, hi + 0.3


def build_yard(detail=0, stage=2):
    """The Founding age's barracks: a pit hall behind a yard fenced with woven wattle, the gate between two tall posts,
    the training gear in the yard."""
    b, g, ridge = build_pit(detail, stage, 'barracks')
    hall_front = SPECS['barracks']['y_front']
    if stage == 0:
        for sx in (-1, 1):
            for x, y in ((sx * BK_PX, -BK_PY), (sx * BK_GATE, -BK_PY)):
                b.beam((x, y, 0.0), (x, y, 0.6), 0.07, 0.07, 'beam')
        return b, g, ridge
    top = 0.6 if stage == 1 else 1.15
    runs = [((-BK_PX, -BK_PY), (-BK_GATE, -BK_PY)), ((BK_GATE, -BK_PY), (BK_PX, -BK_PY)),
            ((BK_PX, -BK_PY), (BK_PX, hall_front)), ((-BK_PX, hall_front), (-BK_PX, -BK_PY))]
    for a, c in runs:
        length = math.dist(a, c)
        for k in range(int(length / 1.0) + 1):
            p = Vector((*a, 0)).lerp(Vector((*c, 0)), k / max(1, int(length / 1.0)))
            b.beam(p, p + Z * (top + 0.25), 0.1, 0.1, 'beam')
        screen(b, a, c, 0.05, top)
    for sx in (-1, 1):
        b.beam((sx * BK_GATE, -BK_PY, 0.0), (sx * BK_GATE, -BK_PY, 2.2), 0.2, 0.2, 'beam')
        if DETAIL < 2:
            b.beam((sx * BK_GATE, -BK_PY, 2.2), (sx * (BK_GATE + 0.25), -BK_PY, 2.55), 0.07, 0.12, 'horn')
    if stage == 2 and DETAIL < 2:
        yard_props(b)
    return b, g, ridge


def yard_meta():
    meta = KIND_META['barracks']()
    configure('barracks')
    _, ridge, _ = pit_plan()
    meta['chimney'] = [0.0, ridge + 0.35, -(Y_BACK - 0.9)]
    return meta


WT1 = dict(posts=1.55, deck=6.8, rail=1.0, apex=10.6)


def build_watchtower(detail=0, stage=2):
    """The Founding age's wizards' tower: a timber watchtower on four log stilts braced crosswise, a deck with a woven
    parapet under a pointed thatch cap, the pale crystal on a staff above, rune stones at its foot, a ladder."""
    global DETAIL
    DETAIL = detail
    T = WT1
    b, g = HB(85), HB(5)
    r, deck = T['posts'], T['deck']
    footing(b, WT_PLINTH - 0.2, WT_PLINTH - 0.2, 0.25, seg(16, 12, 8))
    disc(b, WT_PLINTH - 0.35, WT_PLINTH - 0.35, 0.25, seg(16, 12, 8), 'soil', vspan=(0.0, 0.4))
    corners = [(sx * r, sy * r) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if stage == 0:
        for x, y in corners:
            b.beam((x, y, 0.2), (x, y, 1.2), 0.24, 0.24, 'beam')
        log_rows(b, 0.0, 0.0, 2.6, 0.12, (4, 3, 2), 0.25)
        return b, g, 1.2
    top = deck if stage == 2 else deck * 0.55
    for x, y in corners:
        lean = Vector((x, y, 0)).normalized() * 0.25
        b.beam(Vector((x, y, 0.2)) + lean, Vector((x, y, top + (1.4 if stage == 2 else 0.0))), 0.24, 0.24, 'beam')
    for k in range(2 if stage == 2 else 1):  # crosswise braces between each pair of stilts
        z0, z1 = 1.0 + 2.8 * k, 3.6 + 2.8 * k
        for i in range(4):
            (ax, ay), (cx, cy) = corners[i], corners[(i + 1) % 4]
            b.beam((ax, ay, z0), (cx, cy, z1), 0.1, 0.1, 'beam')
            b.beam((ax, ay, z1), (cx, cy, z0), 0.1, 0.1, 'beam')
    if stage == 1:
        return b, g, top
    half = r + 0.35
    b.box(0.0, 0.0, deck - 0.2, 2 * half, 2 * half, 0.2, 'plank')
    for a, c in walls_of(-half, -half, half, half):
        screen(b, a, c, deck, deck + T['rail'])
    for x, y in corners:
        b.beam((x, y, deck), (x, y, deck + 1.9), 0.16, 0.16, 'beam')
    rim = [Vector((x, y, deck + 1.8)) for x, y in ((-half - 0.4, -half - 0.4), (half + 0.4, -half - 0.4), (half + 0.4, half + 0.4), (-half - 0.4, half + 0.4))]
    apex = Vector((0, 0, T['apex']))
    for i in range(4):
        lo0, lo1 = rim[i], rim[(i + 1) % 4]
        out = Vector((((lo0 + lo1) / 2).x, ((lo0 + lo1) / 2).y, 0)).normalized()
        courses(b, lo0, lo1, apex, apex, out * (apex.z - lo0.z) + Z * (half + 0.4), 'thatch', 0.625 if DETAIL < 2 else None, thick=0.2, edge='thatch')
    # The staff and its crystal above the cap.
    b.beam(apex - Z * 0.4, apex + Z * 1.0, 0.1, 0.1, 'carve')
    cz = apex.z + 1.35
    pts = [Vector((0.22 * math.cos(math.tau * i / 6), 0.22 * math.sin(math.tau * i / 6), cz)) for i in range(6)]
    for i in range(6):
        j = (i + 1) % 6
        b.face([pts[i], pts[j], Vector((0, 0, cz + 0.55))], 'horn', 1.15)
        b.face([pts[j], pts[i], Vector((0, 0, cz - 0.4))], 'horn', 1.1)
    if DETAIL < 2:  # the ladder up the front, rune stones at the foot
        for sx in (-0.25, 0.25):
            b.beam((sx, -r - 1.3, 0.25), (sx, -half + 0.05, deck), 0.07, 0.07, 'beam')
        for k in range(1, 12):
            f = k / 12
            b.beam((-0.25, -r - 1.3 + (r + 1.3 - half + 0.05) * f, 0.25 + (deck - 0.25) * f),
                   (0.25, -r - 1.3 + (r + 1.3 - half + 0.05) * f, 0.25 + (deck - 0.25) * f), 0.05, 0.05, 'beam')
        for sx in (-1, 1):
            standing_stone(b, (sx * 2.2, -2.0, 0), (sx * 0.5, -1, 0), 1.5, w=0.6, t=0.35, base=0.25)
    return b, g, cz + 0.55


def watchtower_meta():
    meta = KIND_META['wizard_tower']()
    meta['crownY'] = WT1['apex'] + 1.9 + 1.6
    return meta


WS1 = dict(r_out=1.45, r_in=0.7, lift=0.14, stack=2.0, lean=0.03, size=0.3, cap_ov=0.32, apex=3.75, pole=0.55)


def wood_ring(b, z0, top, r_out, r_in, size, lean):
    """Split wood stacked in a round, each piece laid from r_in out to about r_out with its cut end out, pointing up and
    down in turn, each course turned half a piece on the one under it and drawn in by `lean`, the top course ragged. The
    mid detail lays bigger pieces, the far one a drum."""
    if DETAIL == 2:
        cyl(b, 0.0, 0.0, z0, r_out, top - z0, 8, 'plank', top='trim', taper=1.0 - lean * (top - z0) / (size * 0.6) / r_out)
        return
    size *= 1.0 if DETAIL == 0 else 1.5
    rho = size * 0.75
    count = max(8, round(math.tau * r_out / (size * 0.62)))
    z, k = z0 + rho * 0.45, 0
    while z + rho * 0.45 <= top:
        last = z + rho * 1.2 > top
        ro = r_out - lean * k
        for i in range(count):
            if last and b.rng.random() < 0.4:
                continue
            th = math.tau * (i + 0.5 * (k % 2)) / count + (b.rng.random() - 0.5) * 0.04
            d = Vector((math.cos(th), math.sin(th), 0.0))
            a = (-math.pi / 2 if (i + k) % 2 else math.pi / 2) + (b.rng.random() - 0.5) * 0.4  # the bark side up or down
            pts = [(0.0, 0.0)] + [(rho * math.cos(a + s * 0.82), rho * math.sin(a + s * 0.82)) for s in (-1, 0, 1)]
            cu, cv = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
            out = ro + (b.rng.random() - 0.5) * 0.08
            log_on(b, d * r_in + Z * z, d * out + Z * z, 0, 0, region='plank', bow=0.0, section=[(p[0] - cu, p[1] - cv) for p in pts])
        z += rho * 0.78
        k += 1
    if DETAIL < 2:  # the heart: pieces stood on end, their tops seen
        oface(b, [Vector((r_in * math.cos(math.tau * i / 10), r_in * math.sin(math.tau * i / 10), z - rho * 0.3)) for i in range(10)], 'trim', Z, tone=0.8)


def build_woodshed(detail=0, stage=2):
    """The Founding age's woodstore: split wood stacked in a round to drying height on a ring of flat stones, round a pole
    whose forked top carries a cone of thatch against the rain; a basket of kindling and the axe's split pieces beside."""
    global DETAIL
    DETAIL = detail
    T = WS1
    b, g = HB(77), HB(5)
    n = seg(11, 9, 7)
    for i in range(n):  # flat stones under the stack, to keep it off the wet ground
        a = math.tau * (i + 0.3) / n
        rr = (T['r_out'] + T['r_in']) / 2 + 0.1
        cyl(b, rr * math.cos(a), rr * math.sin(a), 0.0, 0.34 * b.jitter(0.15), T['lift'] * b.jitter(0.2), 6, 'stone_fit', taper=0.85)
    pole_top = T['apex'] + T['pole']
    if stage == 0:  # the stones laid, the pole up, logs waiting to be split
        b.beam((0, 0, 0), (0, 0, 1.6), 0.18, 0.18, 'beam')
        log_rows(b, 0.0, -T['r_out'] - 0.9, 2.6, 0.13, (4, 3, 2), 0.02, 0.3)
        return b, g, 1.6
    top = T['stack'] if stage == 2 else T['stack'] * 0.5
    b.beam((0, 0, 0), (0, 0, pole_top if stage == 2 else top + 0.9), 0.18, 0.18, 'beam')
    wood_ring(b, T['lift'], top, T['r_out'], T['r_in'], T['size'], T['lean'])
    if stage == 1:
        log_rows(b, 0.0, -T['r_out'] - 1.0, 2.6, 0.13, (3, 2), 0.02, 0.3)
        return b, g, top + 0.9
    # The cap: thatch in a cone from a little over the stack's rim up the pole, the pole's fork above it.
    rc, ze = T['r_out'] + T['cap_ov'], top + 0.12
    apex = Vector((0, 0, T['apex']))
    rim = [Vector((rc * math.cos(math.tau * i / n), rc * math.sin(math.tau * i / n), ze)) for i in range(n)]
    for i in range(n):
        lo0, lo1 = rim[i], rim[(i + 1) % n]
        out = Vector((((lo0 + lo1) / 2).x, ((lo0 + lo1) / 2).y, 0)).normalized()
        want = out * (apex.z - ze) + Z * rc
        courses(b, lo0, lo1, apex, apex, want, 'thatch', 0.625 if DETAIL < 2 else None, thick=0.2, edge='thatch')
        if DETAIL < 2:  # a plain cone under the courses: each side's lip lifts off its own slope, so the seams would gape
            oface(b, [lo0 - Z * 0.03, lo1 - Z * 0.03, apex - Z * 0.03], 'thatch', want)
    cyl(b, 0.0, 0.0, apex.z - 0.32, 0.2, 0.34, 6, 'rope', top='thatch')  # the thatch bound round the pole
    if DETAIL == 0:
        for s in (-1, 1):
            b.beam((0, 0, pole_top - 0.3), (s * 0.2, 0, pole_top + 0.08), 0.09, 0.09, 'beam')
    if DETAIL < 2:  # the kindling basket, split pieces left lying
        cyl(b, -T['r_out'] - 0.45, -0.9, 0.0, 0.3, 0.46, 8, 'wattle', top='plank')
        for dx, dy, a in ((0.5, -T['r_out'] - 0.45, 0.4), (0.85, -T['r_out'] - 0.3, 1.3), (1.05, -T['r_out'] - 0.65, 2.5)):
            c, s = 0.2 * math.cos(a), 0.2 * math.sin(a)
            b.beam((dx - c, dy - s, 0.05), (dx + c, dy + s, 0.05), 0.1, 0.08, 'plank')
    return b, g, pole_top


# ---------------------------------------------------------------- age 3: today's buildings, risen to the Golden age
# Each kind's age-2 builder itself, run under GILD (turf and thatch turned to shingles under a gilded ridge, gilded
# bargeboards and horns, the plain board ends now dragon heads; see STYLE in house_build.py), its stone then dressed
# pale, and at stage 2 hung with shields, braziers and gilded vanes.
GILD = dict(roof='shingle', rake='gold', horns='gold', tips={'x': 'dragon'})


def regions_swap(b, swap):
    """Repaint every face of one region as another ({'stone': 'ashlar'})."""
    idx = tb['REGION_INDEX']
    table = {idx[a]: idx[c] for a, c in swap.items()}
    for f in b.bm.faces:
        if f.material_index in table:
            f.material_index = table[f.material_index]


def free_spots(length, holes, r=0.4, margin=0.55):
    """Places along a wall (u) for round shields, clear of its holes (u0, u1, ...) and of each other."""
    spots = []
    u = margin
    while u <= length - margin:
        if not any(o[0] - r - 0.08 < u < o[1] + r + 0.08 for o in holes) and (not spots or u - spots[-1] > 3 * r):
            spots.append(u)
        u += 0.05
    return spots


def shields_on(b, a, c, out, gaps=(), z=1.5, r=0.34, start=0, lift=0.12):
    """Round shields, white and gilded in turn, hung on the wall from a to c (facing `out`), clear of the stretches in
    `gaps` (u ranges along the wall)."""
    A, C = Vector((a[0], a[1], 0)), Vector((c[0], c[1], 0))
    d, n = (C - A).normalized(), Vector((out[0], out[1], 0)).normalized()
    for k, u in enumerate(free_spots((C - A).length, gaps, r)):
        round_shield(b, A + d * u + n * lift + Z * z, n + Z * 0.08, r, ('horn', 'gold')[(k + start) % 2])


def brazier(b, g, x, y, z=0.0):
    """A gilded fire bowl on an iron stand, its fire lit at dusk."""
    cyl(b, x, y, z, 0.06, 0.72, 6, 'dark')
    cyl(b, x, y, z + 0.7, 0.16, 0.16, 8, 'gold', taper=1.45)
    for a in (0.0, math.pi / 2):  # two crossed flames, each lit from both sides
        d = Vector((math.cos(a), math.sin(a), 0)) * 0.15
        flame = [Vector((x, y, z + 0.84)) - d, Vector((x, y, z + 0.84)) + d, Vector((x, y, z + 1.2))]
        for n in (Z.cross(d), -Z.cross(d)):
            oface(g, flame, 'trim', n, tone=WARM + 1.2)


def vane(b, foot, height=1.0):
    """A gilded weathervane: a pole and a quarter-round flag."""
    foot = Vector(foot)
    cyl(b, foot.x, foot.y, foot.z, 0.035, height, 6, 'gold')
    top = foot + Z * (height - 0.05)
    pts = [top + Vector((u, 0, v)) for u, v in ((0.0, 0.0), (0.0, -0.42), (0.24, -0.4), (0.46, -0.3), (0.6, -0.13), (0.64, 0.0))]
    oface(b, pts, 'gold', (0, -1, 0))
    oface(b, [q + Vector((0, 0.01, 0)) for q in pts], 'gold', (0, 1, 0))


def gilded(kind, extras=None, always=None):
    """The Golden age's builder of `kind`: its age-2 builder under GILD, the stone dressed pale, then `always(b)` and, at
    stage 2 above the far detail, `extras(b, g, ridge)`."""
    def build(detail=0, stage=2):
        STYLE.update(GILD)
        try:
            b, g, ridge = BUILDERS.get(kind, build_house)(detail, stage)
        finally:
            STYLE.clear()
        regions_swap(b, {'stone': 'ashlar', 'stone_fit': 'ashlar_fit'})
        if always:
            always(b)
        if extras and stage == 2 and DETAIL < 2:
            extras(b, g, ridge)
        return b, g, ridge
    return build


def house_extras(b, g, ridge):
    """Shields along the front and back walls (clear of windows, door, porch and skirt), braziers at the step, a vane."""
    S = SPEC
    door_x, win = S['door_x'], S['windows']
    closed = bool(PORCH) and PORCH['kind'] == 'closed'
    front = [(w[0] - w[1] / 2 + HX, w[0] + w[1] / 2 + HX) for w in win.get('front', [])]
    if PORCH:
        front.append((PX0 - 0.15 + HX, PX1 + 0.15 + HX))
    if not closed:
        front.append((door_x - 0.55 + HX, door_x + 0.55 + HX))
    if S.get('skirt'):
        front.append((S['skirt']['x0'] + HX, S['skirt']['x1'] + HX))
    shields_on(b, (-HX, Y_FRONT), (HX, Y_FRONT), (0, -1), front)
    shields_on(b, (HX, Y_BACK), (-HX, Y_BACK), (0, 1), [(HX - w[0] - w[1] / 2, HX - w[0] + w[1] / 2) for w in win.get('back', [])], start=1)
    for sx in (-1, 1):
        brazier(b, g, door_x + sx * 1.2, (Y_PORCH if PORCH else Y_FRONT) - 0.7)
    vane(b, (HX + OV_END - 0.35, YC, ridge + 0.12))


def barracks_extras(b, g, ridge):
    """The hall's, and a wall of shields along the palisade's front either side of the gate."""
    house_extras(b, g, ridge)
    shields_on(b, (-BK_PX, -BK_PY), (BK_PX, -BK_PY), (0, -1), [(BK_PX - BK_GATE - 0.3, BK_PX + BK_GATE + 0.3)], z=1.0, r=0.36, lift=0.16)


def workshop_extras(b, g, ridge):
    """Shields along both side walls, braziers at the open front, a vane on the ridge."""
    shields_on(b, (WS_HX, -WS_HY), (WS_HX, WS_HY), (1, 0), [(WS_FORGE[1] + WS_HY - 0.8, WS_FORGE[1] + WS_HY + 0.8)])
    shields_on(b, (-WS_HX, WS_HY), (-WS_HX, -WS_HY), (-1, 0), start=1)
    for sx in (-1, 1):
        brazier(b, g, sx * (WS_HX + 0.35), -WS_HY - 0.45)
    vane(b, (0.0, WS_HY + 0.15, ridge + 0.12))


def granary_extras(b, g, ridge):
    vane(b, (0.0, GR_H + 0.25, ridge + 0.12), 0.8)


def woodstore_extras(b, g, ridge):
    """Shields either side of the door and along the left wall (the wood is stacked along the right), braziers at the foot
    of the ramp, a vane."""
    door = (WSD_X - WSD_DOOR[0] - 0.14, WSD_X + WSD_DOOR[0] + 0.14)
    shields_on(b, (-WSD_X, -WSD_Y), (WSD_X, -WSD_Y), (0, -1), [door], z=WSD_FEET + 1.2, r=0.3)
    shields_on(b, (-WSD_X, WSD_Y), (-WSD_X, -WSD_Y), (-1, 0), z=WSD_FEET + 0.95, start=1)  # under the low eave
    for sx in (-1, 1):
        brazier(b, g, sx * 0.95, -WSD_Y - 1.6)
    vane(b, (0.0, -0.3, ridge), 0.95)  # mid-ridge: at either end the gilded dragons would hide it


def gild_spire(b):
    """The tower's spire gilded."""
    idx = tb['REGION_INDEX']
    roofing = {idx['shingle'], idx['shingle_far']}
    for f in b.bm.faces:
        if f.material_index in roofing and f.calc_center_median().z > WT_EAVE_Z - 0.4:
            f.material_index = idx['gold']


# ---------------------------------------------------------------- the temples
TERR = tb['TERR']


def temple_crown(z):
    tb['CROWN'] = z + 1.7  # the orb the game hovers above the top


def build_temple_a1(detail=0):
    """The Founding age's temple: a small timber hof under steep thatch on a grassy mound, inside a ship setting of
    standing stones carved with glowing runes (the stem opens to the front), a stone cairn with an offering fire before
    its door, a carved pole on its ridge."""
    global DETAIL
    DETAIL = detail
    b, g = HB(13), HB(5)
    mound = 0.35
    footing(b, TERR - 0.15, TERR - 0.15, mound, seg(20, 14, 10), depth=0.5)
    disc(b, TERR - 0.3, TERR - 0.3, mound, seg(32, 20, 12), 'turf')
    # The stone ship, pointing to the front; tallest at the stems, the two beside the open front stem taller still.
    L, B, count = TERR - 0.75, TERR - 2.7, 16
    for i in range(count):
        if i in (0, 1, count - 1):
            continue
        t = 2 * math.pi * i / count
        st = math.sin(t)
        x, y = B * st * abs(st) ** 0.6, -L * math.cos(t)
        h = 1.4 + 2.0 * abs(math.cos(t)) ** 2 + (0.7 if i in (2, count - 2) else 0.0)
        mark = standing_stone(b, (x, y, 0), (x, y * 0.6, 0), h, base=mound)
        tb['rune'](g, mark, -Vector((x, y * 0.6, 0)).normalized(), 0.5, glyph=i)
    # The hof.
    hx, y0, y1, fl = 2.2, -2.4, 2.6, mound + 0.05
    eave, ridge_top, thick, ov = 1.6, 6.2, 0.25, 0.5
    pitch = (ridge_top - eave) / (hx + ov)
    under = ridge_top - thick
    wall_top = under - hx * pitch
    for (a, c) in walls_of(-hx, y0, hx, y1)[1::2]:
        flat_wall(b, a, c, fl, wall_top + 0.05, 'wall')
    door = (-0.6, 0.6, fl, fl + 2.2)
    gable_wall(b, 'y', y0, 0.0, hx, fl, under, pitch, [door], 'wall', (0, -1, 0))
    gable_wall(b, 'y', y1, 0.0, hx, fl, under, pitch, [], 'wall', (0, 1, 0))
    if DETAIL < 2:
        for sx in (-1, 1):
            for y in (y0, y1):
                b.beam((sx * (hx - 0.05), y, fl), (sx * (hx - 0.05), y, wall_top), 0.3, 0.3, 'beam')
        for x in (-0.72, 0.72):
            b.beam((x, y0 - 0.06, fl), (x, y0 - 0.06, fl + 2.45), 0.26, 0.12, 'carve', up=(0, -1, 0))
        b.beam((-0.95, y0 - 0.06, fl + 2.35), (0.95, y0 - 0.06, fl + 2.35), 0.22, 0.12, 'carve', up=(0, -1, 0))
    lit_opening(b, g, (-0.6, y0), (0.6, y0), 0.0, 1.2, fl, fl + 2.2, 0.45)
    ridge, P = pitched_roof(b, 'y', (0.0, 0.0), hx + ov, y0 - 0.45, y1 + 0.45, eave, pitch, 'thatch', 'thatch', 0.625, thick, 'thatch',
                            cap=('turf', 0.6, 0.3))
    for a, sg in ((y0 - 0.45, -1), (y1 + 0.45, 1)):
        crossed_boards(b, P, a, sg, ridge, pitch, length=1.6, ext=0.7, tip='horn')
    # A carved pole on the ridge, a rune on it.
    tip = ridge + 1.8
    b.beam((0, 0.3, ridge - 0.3), (0, 0.3, tip - 0.5), 0.2, 0.2, 'carve')
    if DETAIL < 2:
        for sx in (-1, 1):  # the forked top, its arms curling up (no crossbar: it would read as a cross)
            b.beam((0, 0.3, tip - 0.55), (sx * 0.38, 0.3, tip - 0.05), 0.12, 0.12, 'carve')
            b.beam((sx * 0.38, 0.3, tip - 0.08), (sx * 0.42, 0.3, tip + 0.28), 0.1, 0.1, 'carve')
        tb['rune'](g, Vector((0, 0.18, tip - 1.0)), (0, -1, 0), 0.35, glyph=3)
    # The cairn and its offering fire, the stepping stones in from the open stem.
    ay = y0 - 2.0
    top = cairn(b, 0.0, ay, mound)
    b.box(0.0, ay, top, 1.0, 0.7, 0.12, 'stone_fit')
    g.quad([(-0.3, ay - 0.2, top + 0.14), (0.3, ay - 0.2, top + 0.14), (0.3, ay + 0.2, top + 0.14), (-0.3, ay + 0.2, top + 0.14)], 'trim', Z, WARM + 1.2)
    if DETAIL == 0:
        for i, y in enumerate((-TERR + 0.6, -TERR + 1.2, -TERR + 1.8)):
            b.box(0.15 * (i % 2) - 0.07, y, mound - 0.04, 0.6, 0.4, 0.08, 'stone_fit', tone=b.jitter(0.1))
    temple_crown(tip)
    return b, g


def build_temple_a2(detail=0):
    """The Town age's temple, plainer than the great stave temple of Pantheon's own kit: one hall of dark staves on a
    stone terrace, a porch over its door, crossed boards ending in carved dragon heads, a small belfry with lights of the
    faith, runes beside the door, two lanterns at the step."""
    global DETAIL
    DETAIL = detail
    b, g = HB(19), HB(5)
    square = tb['square']
    terr, tz = TERR - 0.4, 0.45
    if DETAIL == 0:
        b.block_ring(square(terr), 0.0, tz, 0.6, 'stone')
        b.paving(square(terr - 0.6), tz - 0.01, 1.4, 'stone_fit')
    else:
        b.prism(square(terr), 0.0, tz, 'stone_fit')
        oface(b, [(x, y, tz) for x, y in square(terr)], 'stone_fit', Z)
    b.box(0.0, -terr - 0.25, 0.0, 3.2, 0.5, 0.22, 'stone_fit')
    # The hall.
    hx, y0, y1 = 2.8, -3.4, 4.2
    p, ov, thick, wt = 1.35, 0.5, 0.2, 4.0
    half = hx + ov
    z_eave = wt + thick - ov * p
    win = [(u - 0.3, u + 0.3, 1.8, 2.9) for u in (1.9, 3.8, 5.7)]
    for w, (a, c) in enumerate(walls_of(-hx, y0, hx, y1)):
        if w % 2:
            flat_wall(b, a, c, tz, wt, 'wall', win)
            for o in win:
                window(b, g, a, c, *o)
    door = (-0.75, 0.75, tz, 3.0)
    ridge_top = z_eave + half * p
    gable_wall(b, 'y', y0, 0.0, hx, tz, ridge_top - thick, p, [door], 'wall', (0, -1, 0))
    gable_wall(b, 'y', y1, 0.0, hx, tz, ridge_top - thick, p, [], 'wall', (0, 1, 0))
    lit_opening(b, g, (-0.75, y0), (0.75, y0), 0.0, 1.5, tz, 3.0, 0.4)
    if DETAIL < 2:
        for sx in (-1, 1):
            for y in (y0, y1):
                b.beam((sx * (hx - 0.05), y, tz), (sx * (hx - 0.05), y, wt), 0.32, 0.32, 'beam')
            b.beam((sx * 0.9, y0 - 0.06, tz), (sx * 0.9, y0 - 0.06, 3.25), 0.26, 0.12, 'carve', up=(0, -1, 0))
            tb['rune'](g, Vector((sx * 1.5, y0 - 0.02, 2.0)), (0, -1, 0), 0.5, glyph=2 + sx)
        b.beam((-1.1, y0 - 0.06, 3.15), (1.1, y0 - 0.06, 3.15), 0.22, 0.12, 'carve', up=(0, -1, 0))
    ridge, P = pitched_roof(b, 'y', (0.0, 0.0), half, y0 - 0.5, y1 + 0.5, z_eave, p, 'shingle', 'shingle_far', 0.4, thick, 'beam',
                            cap=('beam', 0.24, 0.2))
    for a, sg in ((y0 - 0.5, -1), (y1 + 0.5, 1)):
        crossed_boards(b, P, a, sg, ridge, p, length=1.8, ext=0.75, tip='wood', scale=0.7)
    # The porch over the door.
    py0, py1, pe, pp = y0 - 1.55, y0 + 0.1, 2.75, 1.0
    for sx in (-1, 1):
        b.beam((sx * 1.05, py0 + 0.3, tz), (sx * 1.05, py0 + 0.3, pe + 0.05), 0.22, 0.22, 'beam')
    b.beam((-1.25, py0 + 0.3, pe), (1.25, py0 + 0.3, pe), 0.18, 0.2, 'beam')
    pridge, PP = pitched_roof(b, 'y', (0.0, 0.0), 1.45, py0, py1, pe, pp, 'shingle', 'shingle_far', 0.4, 0.15, 'beam')
    gable_wall(b, 'y', py0 + 0.15, 0.0, 1.25, pe + 0.1, pridge - 0.15, pp, [], 'wall', (0, -1, 0))
    crossed_boards(b, PP, py0, -1, pridge, pp, length=0.9, ext=0.4)
    # The belfry: lights of the faith under a shingle cap.
    th, bz0, bz1 = 0.75, ridge - 0.9, ridge + 1.3
    for a, c in walls_of(-th, -th, th, th):
        louvre = (th - 0.28, th + 0.28, bz1 - 1.0, bz1 - 0.25)
        flat_wall(b, a, c, bz0, bz1, 'wall', [louvre])
        lit_opening(b, g, a, c, *louvre, 0.2, warm=False)
    apex = Vector((0, 0, bz1 + 2.0))
    base = th + 0.25
    corners = [Vector((x, y, bz1 - 0.05)) for x, y in ((-base, -base), (base, -base), (base, base), (-base, base))]
    for i in range(4):
        lo0, lo1 = corners[i], corners[(i + 1) % 4]
        out = Vector((((lo0 + lo1) / 2).x, ((lo0 + lo1) / 2).y, 0)).normalized()
        courses(b, lo0, lo1, apex, apex, out * 2.0 + Z * base, 'shingle' if DETAIL < 2 else 'shingle_far', 0.4 if DETAIL < 2 else None,
                thick=0.12, edge='beam')
    b.beam(apex - Z * 0.2, apex + Z * 0.6, 0.1, 0.1, 'carve')
    if DETAIL < 2:
        # Two lanterns at the step.
        for sx in (-1, 1):
            x, y = sx * 1.7, -terr + 0.35
            b.box(x, y, tz, 0.16, 0.16, 1.5, 'beam')
            b.box(x, y, tz + 1.5, 0.34, 0.34, 0.34, 'dark')
            b.box(x, y, tz + 1.84, 0.42, 0.42, 0.06, 'beam')
            for n in ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)):
                nv = Vector(n)
                side = nv.cross(Z)
                cc = Vector((x, y, tz + 1.67)) + nv * 0.175
                g.quad([cc - side * 0.11 - Z * 0.12, cc + side * 0.11 - Z * 0.12, cc + side * 0.11 + Z * 0.12, cc - side * 0.11 + Z * 0.12],
                       'trim', nv, WARM + 1.0)
    temple_crown(apex.z + 0.6)
    return b, g


def round_shield(b, c, nrm, r, region='gold', rim=True, boss='dark'):
    """A round shield facing nrm: the disc, its rim (full detail) and a boss."""
    c, n = Vector(c), Vector(nrm).normalized()
    u = n.cross(Z) if abs(n.z) < 0.95 else Vector((1, 0, 0))
    u.normalize()
    v = n.cross(u)
    k = seg(10, 8, 6)
    ring = [c + (u * math.cos(math.tau * i / k) + v * math.sin(math.tau * i / k)) * r for i in range(k)]
    oface(b, ring, region, n, tone=b.jitter(0.1))
    if rim and DETAIL == 0:
        back = [q - n * 0.05 for q in ring]
        for i in range(k):
            j = (i + 1) % k
            oface(b, [ring[i], ring[j], back[j], back[i]], 'beam', (ring[i] + ring[j]) / 2 - c)
    if boss and DETAIL < 2:
        top = c + n * r * 0.3
        sq = [c + (u * math.cos(math.tau * i / 4) + v * math.sin(math.tau * i / 4)) * r * 0.25 + n * 0.01 for i in range(4)]
        for i in range(4):
            j = (i + 1) % 4
            oface(b, [sq[i], sq[j], top], boss, (sq[i] + sq[j]) / 2 - c + n * 0.05)


def raven(b, at, facing, s=1.0):
    """A raven perched at `at`, black, looking toward `facing`."""
    at, f = Vector(at), Vector(facing).normalized()
    side = f.cross(Z).normalized()

    def block(c, length, width, height, taper=1.0):
        pts = []
        for zz, k in ((0.0, 1.0), (height, taper)):
            for sl, sw_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                pts.append(c + f * sl * length / 2 * k + side * sw_ * width / 2 * k + Z * zz)
        b.hexa(pts, 'dark', tone=b.jitter(0.05))

    block(at, 0.5 * s, 0.26 * s, 0.3 * s, 0.85)
    block(at + f * 0.26 * s + Z * 0.24 * s, 0.2 * s, 0.17 * s, 0.17 * s)
    block(at - f * 0.36 * s + Z * 0.08 * s, 0.32 * s, 0.18 * s, 0.05 * s)
    beak, root = at + f * 0.52 * s + Z * 0.31 * s, at + f * 0.36 * s + Z * 0.32 * s
    for a2, c2 in ((side, Z), (Z, -side), (-side, -Z), (-Z, side)):
        oface(b, [root + a2 * 0.05 * s, root + c2 * 0.05 * s, beak], 'dark', a2 + c2)


def build_temple_a3(detail=0):
    """The Golden age's temple: Pantheon's great stave temple risen once more. Its dragons gilded and its belfry spire gold,
    its stone dressed pale, golden shields along the walls of its arms, ravens on carved pillars at the front corners,
    the well of Urd in a back corner."""
    global DETAIL
    plain = tb['dragon']
    tb['dragon'] = gold_dragon
    try:
        b, g = tb['build_temple'](detail)
    finally:
        tb['dragon'] = plain
    DETAIL = detail
    regions_swap(b, {'stone': 'ashlar', 'stone_fit': 'ashlar_fit'})
    idx = tb['REGION_INDEX']
    roofing = {idx['shingle'], idx['shingle_far']}
    above = tb['CORE_TOP'] + tb['CORE'] * tb['MAIN_PITCH'] + 0.4  # over the main ridge: the belfry's roof
    for f in b.bm.faces:
        if f.material_index in roofing and f.calc_center_median().z > above:
            f.material_index = idx['gold']
    tz, arm_point = tb['TERR_Z'], tb['arm_point']
    if DETAIL < 2:
        for k, arm in enumerate(tb['ARMS']):  # golden shields along both walls of every arm
            for s in (-1, 1):
                side = arm_point(arm, 0, s, 0)
                for u in (tb['CORE'] + 0.7, tb['REACH'] - 0.6):
                    round_shield(b, arm_point(arm, u, s * (tb['ARM_HALF'] + 0.12), 2.45), side + Z * 0.08, 0.36, 'gold')
        for sx in (-1, 1):  # ravens on carved pillars at the front corners
            px, py = sx * 4.7, -4.7
            b.box(px, py, tz, 0.5, 0.5, 3.6, 'carve')
            b.box(px, py, tz + 3.6, 0.66, 0.66, 0.16, 'gold')
            raven(b, (px, py, tz + 3.76), (sx * 0.4, -1, 0), 1.2)
            tb['rune'](g, Vector((px, py - 0.26, tz + 1.9)), (0, -1, 0), 0.5, glyph=5 + sx)
    if DETAIL < 2:  # the well of Urd in the back right corner
        wx, wy = 4.9, 4.9
        cyl(b, wx, wy, tz, 0.85, 0.55, 12, 'stone_fit', top='dark')
        oface(g, [Vector((wx + 0.7 * math.cos(math.tau * i / 12), wy + 0.7 * math.sin(math.tau * i / 12), tz + 0.56)) for i in range(12)],
              'trim', Z, tone=1.0)
    return b, g


def make_temples(out_dir, atlas_ns, atlas_png, ages=(1, 2, 3)):
    """Build and export temple_a<age>[_lod1|_lod2].gltf and temple_a<age>_glow.gltf for each age."""
    counts = {}
    for age in ages:
        build = {1: build_temple_a1, 2: build_temple_a2, 3: build_temple_a3}[age]
        counts.update(tb['make'](out_dir, atlas_ns, atlas_png, name=f'temple_a{age}', build=build))
    return counts


# ---------------------------------------------------------------- registration
AGE1 = {  # kind: (builder, metadata)
    'house_a': (lambda detail=0, stage=2: build_pit(detail, stage, 'house_a'), lambda: pit_meta('house_a')),
    'house_b': (lambda detail=0, stage=2: build_pit(detail, stage, 'house_b'), lambda: pit_meta('house_b')),
    'house_c': (lambda detail=0, stage=2: build_pit(detail, stage, 'house_c'), lambda: pit_meta('house_c')),
    'workshop': (build_smithy, smithy_meta),
    'granary': (build_crib, KIND_META['granary']),
    'well': (build_sweep_well, KIND_META['well']),
    'lumber_camp': (build_log_camp, KIND_META['lumber_camp']),
    'barracks': (build_yard, yard_meta),
    'wizard_tower': (build_watchtower, watchtower_meta),
    'woodstore': (build_woodshed, KIND_META['woodstore']),
}
AGE3 = {  # kind: (stage-2 extras, a step for every build)
    'house_a': (house_extras, None), 'house_b': (house_extras, None), 'house_c': (house_extras, None),
    'workshop': (workshop_extras, None), 'granary': (granary_extras, None), 'well': (None, None), 'lumber_camp': (None, None),
    'barracks': (barracks_extras, None), 'wizard_tower': (None, gild_spire), 'woodstore': (woodstore_extras, None),
}
AGE_KINDS = tuple(AGE1)
for _kind, (_build, _meta) in AGE1.items():
    BUILDERS[_kind + '_a1'] = _build
    KIND_META[_kind + '_a1'] = _meta
for _kind, (_extras, _always) in AGE3.items():
    BUILDERS[_kind + '_a3'] = gilded(_kind, _extras, _always)
    if _kind in SPECS:  # rebuild() configures the type, and reads its metadata as the age-2 type's
        SPECS[_kind + '_a3'] = SPECS[_kind]
    if _kind in KIND_META:
        KIND_META[_kind + '_a3'] = KIND_META[_kind]
    if _kind in KIND_STAGES:
        KIND_STAGES[_kind + '_a1'] = KIND_STAGES[_kind + '_a3'] = KIND_STAGES[_kind]
