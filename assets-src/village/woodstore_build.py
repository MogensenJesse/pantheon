# assets-src/village/woodstore_build.py — the woodstore (three stages), where the village keeps its wood: a closed log
# storehouse on stone feet, its walls laid of logs crossing at the corners (Norse laft), both gables left open over stacked
# log ends so the wood dries, split firewood stacked along its right side under the eave, a hoist beam over the door in the
# front gable and a plank ramp up to that door. (The lumber camp is where wood is cut; this is where it is kept.)
# Built from the kit's parts (gable_roof, door_leaf, log_rows). exec() it into `hb` after tower_build.py and before
# age_build.py (which builds its other ages from the parts here):
#   exec(open(root + '/woodstore_build.py').read(), hb)
#   hb['make'](out_dir, at, atlas_png, kinds=('woodstore',))                           # every stage and LOD
# Same conventions: metres, Blender +Z up, the door faces -Y (glTF +Z), origin at the footprint centre.
import math

WSD_X, WSD_Y = 1.6, 1.8  # footprint 3.2 x 3.6 m (the outer faces of the log walls), about the granary's
WSD_FEET, WSD_R, WSD_COURSE, WSD_N = 0.6, 0.12, 0.22, 9  # stone feet height; wall logs: radius, course height, courses
WSD_EXT = 0.3  # log ends past the corners
WSD_DOOR = (0.46, 1, 8)  # door half width; the front wall's courses 1 to 7 are cut for it, course 8 is its lintel
WSD_EAVE, WSD_PITCH = 2.8, 1.25
WSD_STACK = (WSD_X + 0.04, WSD_X + 0.56, WSD_Y - 0.32, 1.45)  # split firewood on the right: x from, x to, half length, top


def log_on(b, p0, p1, r, n, region='beam', bow=0.012, section=None):
    """A log from p0 to p1 (radius r, n sides), or with `section` = [(u, v)] round its axis a split piece; its cut ends are
    the lighter 'trim'. In the full detail it bows by up to `bow` of its length."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    u = d.cross(UP).normalized()  # ponytail: horizontal pieces only (all of this kind's are)
    v = u.cross(d)
    length = (p1 - p0).length
    if section is None:
        a0 = b.rng.random() * math.tau
        section = [(r * math.cos(a0 + math.tau * i / n), r * math.sin(a0 + math.tau * i / n)) for i in range(n)]
    seg = max(2, round(length / 0.9)) if b.organic and bow else 1
    amp = [(b.rng.random() - 0.5) * 2 * bow * length if seg > 1 else 0.0 for _ in range(2)]
    rings = []
    for k in range(seg + 1):
        t = k / seg
        c = p0.lerp(p1, t) + (u * amp[0] + v * amp[1]) * (4 * t * (1 - t))
        rings.append([c + u * a + v * w for a, w in section])
    m = len(section)
    for k in range(seg):
        for i in range(m):
            j = (i + 1) % m
            b.face([rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][j]], region)
    b.face(list(reversed(rings[0])), 'trim')
    b.face(rings[-1], 'trim')


def stone_foot(b, x, y, h, bot=0.32, top=0.25, rough=0.015):
    """A tapering stone the walls rest on."""
    j = b.jitter(0.06)
    c = [(x - bot, y - bot, 0), (x + bot, y - bot, 0), (x + bot, y + bot, 0), (x - bot, y + bot, 0),
         (x - top * j, y - top, h), (x + top, y - top * j, h), (x + top * j, y + top, h), (x - top, y + top * j, h)]
    b.hexa([b.rough(q, rough) for q in c] if b.organic else c, 'stone_fit', tone=b.jitter(0.1))


def log_walls(b, hx, hy, z0, r, course, n, ext, door=None, clip=None, rough=0.0, bow=0.012):
    """Log walls crossing at the corners round the rectangle +-hx, +-hy (outer faces): `n` courses `course` m apart, the
    side walls' first log on z0, the gable walls' half a course higher. The ends reach `ext` past the corners, the gable
    walls' ones no further than the roof `clip` = (its height over the side walls' faces, pitch) lets them. `door` =
    (half width, k0, k1) cuts the front wall's courses k0 to k1 - 1. `rough` varies girths and ends. The far detail is a
    block per wall. Returns the heights of the gable walls' log centres."""
    zs = [z0 + r + (k + 0.5) * course for k in range(n)]
    if DETAIL == 2:
        hz = (n - 1) * course + 2 * r
        for s in (-1, 1):
            b.box(s * (hx - r), 0.0, z0, 2 * r, 2 * hy + ext, hz, 'beam')
            b.box(0.0, s * (hy - r), z0 + course / 2, 2 * hx + ext, 2 * r, hz, 'beam')
        return zs
    sides = 8 if DETAIL == 0 else 6
    for k in range(n):
        for s in (-1, 1):
            e = [ext * (b.jitter(rough) if rough else 1.0) for _ in range(4)]
            rr = [r * (b.jitter(rough * 0.5) if rough else 1.0) for _ in range(2)]
            x = s * (hx - r)
            log_on(b, (x, -hy - e[0], z0 + r + k * course), (x, hy + e[1], z0 + r + k * course), rr[0], sides, bow=bow)
            z = zs[k]
            if clip:
                e[2:] = [min(v, max(0.0, (clip[0] - z - r - 0.12) / clip[1] - r)) for v in e[2:]]
            spans = [(-hx - e[2], hx + e[3])]
            if door and s < 0 and door[1] <= k < door[2]:
                spans = [(-hx - e[2], -door[0] - 0.07), (door[0] + 0.07, hx + e[3])]
            for xa, xb in spans:
                log_on(b, (xa, s * (hy - r), z), (xb, s * (hy - r), z), rr[1], sides, bow=bow)
    return zs


def door_posts(b, hy, half, r, z0, z1):
    """Posts at the cut log ends either side of the front door."""
    for sx in (-1, 1):
        b.beam((sx * (half + 0.07), -hy + r, z0), (sx * (half + 0.07), -hy + r, z1), 2 * r + 0.04, 0.14, 'beam')


def gable_logs(b, y, out, z0, under, hw, r, skip=None):
    """An open gable at y (`out` = -1 the front, 1 the back) stacked with log ends from z0 up under the roof (`under(x)` =
    the height of its underside over x), clear of what `skip(x, z)` asks; a dark backing shows between them. The far
    detail is a lighter triangle."""
    top = under(0.0)
    if DETAIL == 2:
        b.tri_prism((-hw, y, z0), (hw, y, z0), (0.0, y, top), (0.0, -out * 0.2, 0.0), 'trim')
        return
    back = y - out * 0.3
    b.quad([(-hw, back, z0), (hw, back, z0), (0.0, back, top)], 'dark', (0, out, 0), 0.5)
    rr = r if DETAIL == 0 else r * 2.0
    sides = 7 if DETAIL == 0 else 5
    k, z = 0, z0 + rr
    while z + rr <= top:
        x = -hw + rr * (1 + k % 2)
        while x <= hw - rr + 1e-6:
            if z + rr * 1.05 <= min(under(x - rr), under(x + rr)) and not (skip and skip(x, z, rr)):
                log_on(b, (x, back, z), (x, y + out * (0.06 + 0.08 * b.rng.random()), z), rr * b.jitter(0.12), sides,
                       region='plank', bow=0.0)
            x += 2 * rr
        k += 1
        z += rr * 1.75


def split_stack(b, x0, x1, y0, y1, top, size=0.26, drop=0.35):
    """Split firewood stacked from y0 to y1 on two sleepers, each piece a quartered log from x0 to x1 (its cut ends show at
    both), pointing up and down in turn, in rows up to `top`, the top row ragged; stakes hold its ends. The mid detail lays
    bigger pieces, the far one a block."""
    if DETAIL == 2:
        b.box((x0 + x1) / 2, (y0 + y1) / 2, 0.0, x1 - x0, y1 - y0, top, 'plank')
        b.quad([(x1 + 0.01, y0, 0.02), (x1 + 0.01, y1, 0.02), (x1 + 0.01, y1, top - 0.02), (x1 + 0.01, y0, top - 0.02)],
               'trim', (1, 0, 0))
        return
    size *= 1.0 if DETAIL == 0 else 2.0
    for x in (x0 + 0.1, x1 - 0.1):
        b.beam((x, y0 - 0.05, 0.05), (x, y1 + 0.05, 0.05), 0.1, 0.1, 'beam', bow=0.0)
    if DETAIL == 0:
        for y in (y0 - 0.06, y1 + 0.06):
            for x in (x0 + 0.08, x1 - 0.08):
                b.beam((x, y, 0.0), (x, y, top + 0.06), 0.07, 0.07, 'beam')
    rho = size * 0.75
    count = max(1, round((y1 - y0) / (size * 0.62)))
    z, k = 0.1 + rho * 0.45, 0
    while z + rho * 0.45 <= top:
        last = z + rho * 1.2 > top
        for i in range(count):
            if last and b.rng.random() < drop:
                continue
            a = (-math.pi / 2 if (i + k) % 2 else math.pi / 2) + (b.rng.random() - 0.5) * 0.4  # the bark side up or down
            pts = [(0.0, 0.0)] + [(rho * math.cos(a + s * 0.82), rho * math.sin(a + s * 0.82)) for s in (-1, 0, 1)]
            cu, cv = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
            y = y0 + (i + 0.5) * (y1 - y0) / count
            j = (b.rng.random() - 0.5) * 0.06
            log_on(b, (x0 + j, y, z), (x1 + j, y, z), 0, 0, region='plank', bow=0.0,
                   section=[(p[0] - cu, p[1] - cv) for p in pts])
        z += rho * 0.78
        k += 1


def ramp(b, y0, z0, run, w=0.95):
    """A plank ramp from the door sill (y0, height z0) down to the ground `run` m toward -y: two stringers, boards across."""
    if DETAIL == 2:
        b.beam((0.0, y0, z0 - 0.05), (0.0, y0 - run, 0.0), w, 0.08, 'plank', bow=0.0)
        return
    for sx in (-1, 1):
        b.beam((sx * (w / 2 - 0.08), y0, z0 - 0.12), (sx * (w / 2 - 0.08), y0 - run, 0.0), 0.1, 0.14, 'beam', bow=0.0)
    slope = Vector((0.0, -run, -(z0 - 0.07))).normalized()
    nrm = Vector((1, 0, 0)).cross(slope)
    n = max(3, round(math.hypot(run, z0) / 0.23))
    for k in range(n):
        t = (k + 0.5) / n
        c = Vector((0.0, y0 - run * t, (z0 - 0.05) * (1 - t) + 0.07 * t + 0.02))
        b.beam(c - Vector((w / 2, 0, 0)), c + Vector((w / 2, 0, 0)), 0.2, 0.05, 'plank', up=nrm)


def hoist(b, hy, z, reach):
    """A hoist beam out of the front gable over the door, braced from the wall, a block on its end with the rope and hook."""
    y_out = -hy - reach
    b.beam((0.0, -hy + 0.4, z), (0.0, y_out, z), 0.18, 0.2, 'beam', bow=0.0)
    if DETAIL == 2:
        return
    b.beam((0.0, -hy - 0.04, z - 0.85), (0.0, -hy - 0.62, z - 0.06), 0.12, 0.12, 'beam')
    yb = y_out + 0.16
    b.box(0.0, yb, z - 0.34, 0.12, 0.2, 0.24, 'beam')
    b.beam((0.0, yb, z - 0.34), (0.0, yb, 1.9), 0.035, 0.035, 'rope')
    if DETAIL == 0:  # the hook
        b.beam((0.0, yb, 1.92), (0.0, yb, 1.74), 0.05, 0.05, 'dark')
        b.beam((0.0, yb + 0.02, 1.75), (0.0, yb - 0.12, 1.82), 0.045, 0.045, 'dark')


def roof_under(b, y, ridge):
    """The height of the gable roof's underside over x at y (the sagging roof's in the full detail, its flat plane else)."""
    thick = ROOFS[STYLE.get('roof', 'turf')]['thick'] * math.hypot(1, PITCH) + 0.05

    def under(x):
        top = b.roofs[0](x, y) if b.roofs else None
        return (ridge - abs(x) * PITCH if top is None else top) - thick
    return under


def build_woodstore(detail=0, stage=2):
    global DETAIL, PITCH, FLOOR
    saved = (PITCH, FLOOR)
    PITCH = WSD_PITCH
    try:
        DETAIL = detail
        hx, hy, r, z0 = WSD_X, WSD_Y, WSD_R, WSD_FEET
        b, g = HB(75), HB(5)
        for sx in (-1, 1):
            for y in (-hy + r, 0.0, hy - r):
                stone_foot(b, sx * (hx - r), y, z0)
        if stage == 0:  # the feet set, the sill logs laid, logs for the walls waiting in front
            log_walls(b, hx, hy, z0, r, WSD_COURSE, 1, WSD_EXT)
            log_rows(b, -0.2, -hy - 0.9, 2.8, 0.12, (4, 3, 2), 0.02)
            return b, g, z0 + 2 * r + WSD_COURSE / 2
        half, k0, k1 = WSD_DOOR
        zs = log_walls(b, hx, hy, z0, r, WSD_COURSE, 6 if stage == 1 else WSD_N, WSD_EXT, door=WSD_DOOR, clip=(WSD_EAVE, PITCH))
        FLOOR = zs[0] + r * 0.9  # the top of the sill log under the door
        lintel = zs[k1] - r if k1 < len(zs) else zs[-1] + r
        door_posts(b, hy, half, r, FLOOR - 0.02, lintel + 0.02)
        if DETAIL < 2:  # the floor deck, seen between the feet
            b.box(0.0, 0.0, z0 + 0.1, 2 * (hx - r), 2 * (hy - r), 0.12, 'plank')
        if stage == 1:  # the walls half up, more logs waiting
            log_rows(b, -0.2, -hy - 1.0, 3.0, 0.12, (3, 2), 0.02)
            return b, g, zs[-1] + r
        ridge = gable_roof(b, (0, 0), (0, 1), hx, WSD_EAVE, -hy, hy, ov_end=(0.45, 0.4), ov=0.75, fill=(None, None),
                           rake_w=0.3, rake_ext=0.55, roof='turf', tips='x')
        zh = ridge - 0.75  # the hoist beam, under the apex
        gable_logs(b, -hy, -1, zs[-1] + r - 0.02, roof_under(b, -hy, ridge), hx, 0.1,
                   skip=lambda x, z, rr: abs(x) < rr + 0.1 and abs(z - zh) < rr + 0.12)
        gable_logs(b, hy, 1, zs[-1] + r - 0.02, roof_under(b, hy, ridge), hx, 0.1)
        hoist(b, hy, zh, 1.3)
        if DETAIL == 2:
            b.box(0.0, -hy - 0.03, FLOOR, 2 * half + 0.04, 0.07, lintel - FLOOR, 'plank')
        else:
            door_leaf(b, (half + 0.02, -hy - 0.03), 0.0, height=lintel - FLOOR - 0.02)
        ramp(b, -hy - 0.02, FLOOR, 1.7)
        x0, x1, ly, top = WSD_STACK
        split_stack(b, x0, x1, -ly, ly, top)
        return b, g, ridge
    finally:
        PITCH, FLOOR = saved


BUILDERS.update({'woodstore': build_woodstore})
KIND_META.update({'woodstore': lambda: {
    'footprint': [2 * WSD_X, 2 * WSD_Y], 'door': [0.0, WSD_Y],
    'workSlots': [[-1.2, WSD_Y + 1.0], [1.2, WSD_Y + 1.0], [-WSD_X - 1.0, 0.0], [0.0, -WSD_Y - 1.0]]}})
