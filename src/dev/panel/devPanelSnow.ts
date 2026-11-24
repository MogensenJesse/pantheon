// src/dev/panel/devPanelSnow.ts — live knobs for the deep snow: the shell, its thickness and the orb's furrow (DEV)
// Writes into `VISUAL.snow`, which `world/snow/snowSystem.ts` reads every frame. The thickness is baked into the hull map,
// so its slider re-bakes when let go (about a second). The clipmap, the bake grid and the field window are built once: edit
// them in config/visual/snow.ts and reload.

import { VISUAL } from '../../config/visualTuning';
import { type ConfigGroup, mountConfigSection } from '../bindConfig';
import { bindCheckbox } from '../bindRange';

const S = VISUAL.snow;

/** The probe `main.ts` installs in DEV (`__pantheonSnow`). */
const snowProbe = () =>
  (window as unknown as { __pantheonSnow?: { rebake: () => number } }).__pantheonSnow;

const GROUPS: ConfigGroup[] = [
  {
    title: 'Look',
    open: true,
    colors: [['albedo', 'Snow colour']],
  },
  {
    title: 'Surface texture',
    hint: 'Keeps the snow from looking like smooth clay. The swell is a soft wind-made undulation (wavelength in m), the grain fine powder; the slopes say how steep they get (0.1 = gentle). Hollows of the swell are a little darker. Light wrap softens where the sun stops reaching (0 = plain diffuse). The furrow stays smooth; everything fades out with distance.',
    open: true,
    root: S.texture,
    rows: [
      ['driftM', 'Swell wavelength (m)', 0.3, 8, 0.1, 1],
      ['driftSlope', 'Swell slope', 0, 0.6, 0.01, 2],
      ['grainM', 'Grain wavelength (m)', 0.04, 0.8, 0.01, 2],
      ['grainSlope', 'Grain slope', 0, 1, 0.01, 2],
      ['hollowShade', 'Hollows darker by', 0, 0.5, 0.01, 2],
      ['wrap', 'Light wrap', 0, 1, 0.05, 2],
      ['fadeNearM', 'Fade starts at (m)', 5, 100, 1, 0],
      ['fadeFarM', 'Gone by (m)', 10, 200, 1, 0],
    ],
  },
  {
    title: 'Glints',
    hint: 'Sparkles where the sun glances off ice crystals into the eye: they flash as the view moves. A speck flashes when its crystal faces halfway between the sun and the eye: about 1 minus Tightness of the specks at a time (closer to 1 = fewer). Crystal spread 1 = they face any way; lower = they lean with the surface and flash only at glancing angles. Strength 0 turns them off.',
    root: S.glints,
    rows: [
      ['strength', 'Strength (sun brightness)', 0, 200, 1, 0],
      ['cellM', 'Cell size (m)', 0.01, 0.3, 0.005, 3],
      ['spread', 'Crystal spread', 0, 1, 0.05, 2],
      ['tightness', 'Tightness', 0.95, 0.9999, 0.0001, 4],
      ['fadeNearM', 'Fade starts at (m)', 1, 60, 1, 0],
      ['fadeFarM', 'Gone by (m)', 2, 120, 1, 0],
    ],
  },
  {
    title: 'Far snow',
    hint: 'The far rings of the shell lie flat between points 8 to 32 m apart, so they dip under the faceted terrain, which then hides the snow: it pops in as you come closer and swims as you move. The lift raises every ring by this many metres per metre of its cell size (0 = off).',
    open: true,
    rows: [['shellLift', 'Lift per metre of cell', 0, 0.4, 0.01, 2]],
  },
  {
    title: 'Thickness',
    hint: 'Baked into the hull: let go of the slider to re-bake.',
    open: true,
    rows: [['thicknessM', 'Thickness where the snow is full (m)', 0.1, 2, 0.05]],
    commit: 'release',
    onChange: () => {
      snowProbe()?.rebake();
    },
  },
  {
    title: 'Snow line',
    hint: 'Where snow lies, in shares of the terrain height: it starts at the first and is full by the second; spread pulls it lower. Baked: let go of a slider to re-bake. The weather turns rain to snow from the start height.',
    root: S.line,
    rows: [
      ['heightStart', 'Starts at (height share)', 0.1, 0.9, 0.01, 2],
      ['heightEnd', 'Full at (height share)', 0.1, 1, 0.01, 2],
      ['mountainWeight', 'Spread', 0, 1, 0.05, 2],
    ],
    commit: 'release',
    onChange: () => {
      snowProbe()?.rebake();
    },
  },
  {
    title: 'Snow line noise',
    hint: 'Jitters the snow line: amplitude in height shares, scale per metre.',
    root: S.line.noise,
    rows: [
      ['amplitude', 'Amplitude', 0, 0.2, 0.005, 3],
      ['scale', 'Scale (per m)', 0.002, 0.05, 0.001, 3],
    ],
    commit: 'release',
    onChange: () => {
      snowProbe()?.rebake();
    },
  },
  {
    title: 'Sunny and shaded slopes',
    hint: 'Slopes facing the reference sun hold less snow, shaded ones more. The reference sun is fixed, not the live day.',
    root: S.line.aspect,
    rows: [
      ['strength', 'Sun melt', 0, 1, 0.05, 2],
      ['shadeBoost', 'Shade boost', 0, 0.5, 0.01, 2],
      ['referenceAzimuthDeg', 'Reference sun azimuth (°)', 0, 360, 1, 0],
      ['referenceElevationDeg', 'Reference sun elevation (°)', 5, 85, 1, 0],
    ],
    commit: 'release',
    onChange: () => {
      snowProbe()?.rebake();
    },
  },
  {
    title: 'Grass under snow',
    hint: 'Grass thins out between these snow depths and is gone beyond. Baked into the grass density map: let go of the slider to re-fill it.',
    root: S.grassKill,
    rows: [
      ['startM', 'Starts to thin at (m of snow)', 0, 1, 0.01],
      ['endM', 'Gone at (m of snow)', 0.05, 1.5, 0.01],
    ],
    commit: 'release',
    onChange: () => {
      snowProbe()?.rebake();
    },
  },
  {
    title: 'Orb furrow',
    hint: 'What the orb leaves behind while the shell is on. Depth is capped by the snow there.',
    root: S.orb,
    rows: [
      ['halfA', 'Half length (m)', 0.1, 1, 0.01],
      ['halfB', 'Half width (m)', 0.1, 1, 0.01],
      ['depthM', 'Depth (m)', 0.05, 0.8, 0.01],
      ['bermM', 'Berm height (m)', 0, 0.3, 0.01],
    ],
  },
  {
    title: 'Orb wading',
    hint: 'In deep snow the orb slows down and rides lower, and the camera sinks with it. Speed falls to the first value once the snow is as deep as the second; the orb sits the share of the depth lower, up to the cap.',
    root: S.orb,
    rows: [
      ['slowMul', 'Speed in full-depth snow (×)', 0.1, 1, 0.01],
      ['slowDepthM', 'Snow depth that slows fully (m)', 0.1, 2, 0.05],
      ['sinkShare', 'Sinks this share of the depth', 0, 1, 0.01],
      ['sinkCapM', 'Sinks at most this deep (m)', 0.1, 2, 0.05],
    ],
  },
  {
    title: 'Villager tracks',
    hint: 'One print per stride, the feet this far apart. Half-extents and depth in metres; the snow there caps the depth.',
    root: S.brushes.villager,
    rows: [
      ['halfA', 'Half length (m)', 0.05, 0.5, 0.01],
      ['halfB', 'Half width (m)', 0.05, 0.5, 0.01],
      ['depthM', 'Depth (m)', 0.02, 0.6, 0.01],
      ['bermM', 'Berm height (m)', 0, 0.2, 0.01],
      ['strideM', 'Stride (m)', 0.2, 1.5, 0.01],
      ['trackM', 'Feet apart (m)', 0, 0.6, 0.01],
    ],
  },
  {
    title: 'Sheep tracks',
    root: S.brushes.sheep,
    rows: [
      ['halfA', 'Half length (m)', 0.05, 0.5, 0.01],
      ['halfB', 'Half width (m)', 0.05, 0.5, 0.01],
      ['depthM', 'Depth (m)', 0.02, 0.6, 0.01],
      ['bermM', 'Berm height (m)', 0, 0.2, 0.01],
      ['strideM', 'Stride (m)', 0.2, 1.5, 0.01],
      ['trackM', 'Hooves apart (m)', 0, 0.6, 0.01],
    ],
  },
  {
    title: 'Tracks reach',
    hint: 'Tracks shape the snow up to the first distance and fade out by the second (m from the orb). The tracks window is 64 m wide and re-centres 8 m off the orb, so keep the second under 24.',
    rows: [
      ['fieldNearM', 'Full up to (m)', 2, 24, 0.5, 1],
      ['fieldFarM', 'Gone by (m)', 4, 24, 0.5, 1],
    ],
  },
  {
    title: 'Refill',
    hint: 'How fast the snow fills the prints back in: the time constant (s) of the fade, about two thirds gone after one. Applied about once a second. While snow falls the fade runs faster (the last row).',
    root: S.refill,
    rows: [
      ['depressionTauS', 'Furrow (s)', 2, 3600, 1, 0],
      ['bermTauS', 'Berm (s)', 2, 3600, 1, 0],
      ['snowfallMul', 'Faster in full snowfall (+×)', 0, 20, 0.5, 1],
    ],
  },
];

export function initDevPanelSnow(panel: HTMLDivElement): () => void {
  return mountConfigSection(panel, {
    hostId: 'dev-section-snow',
    title: 'Snow',
    hint: 'Deep snow you wade through: a soft shell over the whole map where the terrain snows, with the orb ploughing a furrow. On by default (the first checkbox below). The prints fill back in over minutes (Refill).',
    idPrefix: 'dev-snow',
    root: S,
    groups: GROUPS,
    extraHtml: `
      <label class="dev-row dev-row-check"><span>Deep snow on</span><input type="checkbox" id="dev-snow-on" /></label>
      <label class="dev-row dev-row-check"><span>Orb leaves a furrow</span><input type="checkbox" id="dev-snow-trail" /></label>
      <label class="dev-row dev-row-check"><span>Villagers and sheep leave tracks</span><input type="checkbox" id="dev-snow-walkers" /></label>
      <div class="dev-actions"><button type="button" id="dev-snow-rebake">Re-bake snow now</button></div>`,
    bindExtra: (body) => {
      const rebake = body.querySelector('#dev-snow-rebake') as HTMLButtonElement | null;
      const onRebake = () => {
        snowProbe()?.rebake();
      };
      rebake?.addEventListener('click', onRebake);
      const off = [
        bindCheckbox(
          panel,
          'dev-snow-on',
          () => S.enabled,
          (v) => {
            (S as { enabled: boolean }).enabled = v;
          },
        ),
        bindCheckbox(
          panel,
          'dev-snow-trail',
          () => S.autoTrail,
          (v) => {
            (S as { autoTrail: boolean }).autoTrail = v;
          },
        ),
        bindCheckbox(
          panel,
          'dev-snow-walkers',
          () => S.walkerTracks,
          (v) => {
            (S as { walkerTracks: boolean }).walkerTracks = v;
          },
        ),
      ];
      return () => {
        rebake?.removeEventListener('click', onRebake);
        for (const fn of off) fn();
      };
    },
  });
}
