// src/config/visual/snow.ts — deep snow: the baked hull, the camera-following shell and the tracks the orb ploughs into it

export const snow = {
  /**
   * Master switch. Off = no snow anywhere (the terrain has no snow of its own); no shell is drawn and no field pass runs. On
   * at load, the snow is baked and its shader compiled behind the loading screen; switched on later (DEV) it does both on the
   * next frame.
   */
  enabled: true as boolean,
  /**
   * Where snow lies, baked (DEV: re-bake on release). Heights are shares of the terrain height scale: the snow weight rises
   * from `heightStart` to `heightEnd`, pulled lower by `mountainWeight` (a wider snow line), the height jittered by triangle
   * noise (`amplitude` in height shares, `scale` per m). `aspect`: slopes facing the reference sun (elevation, azimuth in
   * degrees) hold less snow (`strength`), shaded ones more (`shadeBoost`). The weather's snowfall starts at `heightStart` too.
   */
  line: {
    heightStart: 0.4,
    heightEnd: 0.6,
    mountainWeight: 0.1,
    noise: { amplitude: 0.135, scale: 0.025 },
    aspect: {
      strength: 0.75,
      shadeBoost: 0.45,
      referenceElevationDeg: 15,
      referenceAzimuthDeg: 200,
    },
  },
  /** Snow thickness (m) where the snow weight is 1. Baked: change it and rebake (DEV panel). */
  thicknessM: 1.2,
  /** Snow albedo (linear-ish white with a cold tint); the lighting is the terrain's own. */
  albedo: '#EEF3FA',
  /**
   * Glints: ice crystals that throw the sun at the eye. The ground is a lattice of `cellM` cells (m), each with one speck at a
   * random spot and a crystal facing a random way on the outward side of the surface (`spread` 1; lower leans the crystals
   * towards the surface normal, which makes them flash only at glancing angles). A speck flashes when its crystal faces
   * halfway between the sun and the eye, i.e. when `dot(crystal, half) > tightness`: that is about `1 - tightness` of the
   * cells at any moment (e.g. 0.9975 = 1 in 400), and which ones changes as the view moves. Specks are never smaller than
   * about two pixels (the painterly pass would erase smaller ones; they dim as they shrink) and fade out between `fadeNearM`
   * and `fadeFarM` from the camera. `strength` is in sun brightness: the snow is already near white, so a speck needs far
   * more than 1 (tens) to stand out, and the high end just makes it a whiter, bigger dot. 0 strength turns them off.
   */
  glints: {
    strength: 80,
    cellM: 0.025,
    spread: 0.25,
    tightness: 0.97,
    fadeNearM: 20,
    fadeFarM: 120,
  },
  /**
   * Surface texture, so the snow is not smooth white clay. Two layers of noise bend the shading normal: `driftM` (wavelength,
   * m) is the soft wind-made swell, `grainM` the fine powder; `driftSlope` / `grainSlope` are how steep they get (rise over
   * run, about 0.1 = gentle). The swell also darkens its hollows by `hollowShade` (0..1). `wrap` (0..1) softens the light's
   * edge, as light scatters in snow (0 = plain diffuse). Compressed snow (the furrow) smooths out. A layer fades once its
   * wavelength nears a pixel, and everything fades between `fadeNearM` and `fadeFarM` from the camera.
   */
  texture: {
    driftM: 1.8,
    driftSlope: 0.04,
    grainM: 0.16,
    grainSlope: 0.1,
    hollowShade: 0.1,
    wrap: 0.3,
    fadeNearM: 100,
    fadeFarM: 200,
  },
  /** Static snow bake over the whole map: metres per texel (2 m = 1024 x 1024 on the 2048 m world). Built once. */
  bake: { texelM: 2 },
  /**
   * Shell clipmap: `levels` rings of `cells` x `cells` cells, the finest `cellM` metres wide, each level twice the last
   * (10 levels from 0.125 m reach 2048 m out: the whole map from anywhere on it). Built once (reload to change).
   */
  shell: { levels: 10, cells: 64, cellM: 0.125 },
  /**
   * Raises each clipmap level's surface by this many metres per metre of its cell size (live). The coarse levels (cells of 8 to
   * 32 m) lie flat between their lattice points while the terrain they cover is faceted, so they dip under it and the terrain
   * hides the snow there; which levels draw where changes as the orb moves, so the snow pops and swims. A lift keeps them above.
   */
  shellLift: 0.15,
  /**
   * Tracks field: a toroidal window of `windowM` metres at `res` texels per side (6 cm texels). Built once. The window
   * centre stays put while the orb is within `hysteresisM` of it and then snaps to the `snapM` lattice, clearing the strip
   * that entered; `fieldFarM` must stay under `windowM / 2 - hysteresisM` or the clear shows.
   */
  field: { windowM: 64, res: 1024, snapM: 2, hysteresisM: 8 },
  /** Tracks shape the shell up to `fieldNearM`, fading out by `fieldFarM` (distance from the orb, m). */
  fieldNearM: 10,
  fieldFarM: 22,
  /**
   * Prints fill back in: depressions and berms fade with these time constants (s). Frame time is banked and applied in one
   * pass every `passS` seconds, because a half-float cannot hold a per-frame fade. Snowfall (`weatherLook.snow01`, 0..1)
   * speeds the fade up: at full snowfall time counts `1 + snowfallMul` times as fast.
   */
  refill: { depressionTauS: 300, bermTauS: 120, passS: 1, snowfallMul: 6 },
  /**
   * The orb in snow. Furrow: half-extents (m) of the brush swept along the orb's path every frame (a continuous trench), depth
   * and berm height (m). Wading: speed falls to `slowMul` once the snow is `slowDepthM` deep, and the orb rides `sinkShare` of the depth (up to
   * `sinkCapM`) below the snow surface, so the camera sinks with it. Read live by the player controller.
   */
  orb: {
    halfA: 0.45,
    halfB: 0.4,
    depthM: 0.3,
    bermM: 0.1,
    slowMul: 0.45,
    slowDepthM: 0.8,
    sinkShare: 0.5,
    sinkCapM: 1,
  },
  /**
   * Grass under the snow: its density fades out between these snow depths (m) and is gone beyond, so blades only poke
   * through thin snow. Baked into the grass density map (changing it needs a re-bake: DEV panel).
   */
  grassKill: { startM: 0.02, endM: 0.2 },
  /** Stamp a furrow behind the orb while it moves. */
  autoTrail: true as boolean,
  /**
   * What the village's walkers leave: one print per `strideM` of walking, the feet `trackM` apart (alternating sides).
   * Half-extents and depth in metres; the snow there caps the depth. Only walkers within `field.windowM / 2 - field.hysteresisM`
   * of the orb print (farther, a print would wrap round the window), and none where the snow is thinner than 5 cm.
   */
  walkerTracks: true as boolean,
  brushes: {
    villager: { halfA: 0.2, halfB: 0.12, depthM: 0.22, bermM: 0.04, strideM: 0.6, trackM: 0.18 },
    sheep: { halfA: 0.1, halfB: 0.08, depthM: 0.15, bermM: 0.025, strideM: 0.4, trackM: 0.2 },
  },
} as const;
