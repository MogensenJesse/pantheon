// src/world/snow/snowSystem.ts — deep snow: the baked hull, the clipmap shell, the tracks field and the orb's furrow, once a frame
import { type DirectionalLight, type Scene, Vector3 } from 'three';
import type { WebGPURenderer } from 'three/webgpu';
import { VISUAL } from '../../config/visualTuning';
import { WORLD } from '../../config/world';
import { sunDirectionFromSpherical } from '../../rendering/sunSpherical';
import { weatherLook } from '../../rendering/weather/weatherLook';
import type { MapTerrainContext } from '../MapTerrainBuilder';
import { slopeRockDerivedFromNormalY } from '../terrain/config/terrainBiomeTuning';
import { bakeSnow } from './cpu/snowBake';
import { clipmapCoarsestCellM } from './cpu/snowClipmap';
import { setActiveSnowDepth, snowDepthAt } from './cpu/snowDepth';
import { bankDecayTime, decayFactor, recentreAxis } from './cpu/snowFieldMath';
import { type Sweep, sweepStep } from './cpu/snowStride';
import { createSnowShellMaterial } from './shell/snowShellMaterial';
import { createSnowShellMesh } from './shell/snowShellMesh';
import { createSnowEmitters, type SnowEmitterSources } from './snowEmitters';
import { createSnowField } from './snowField';
import { createSnowMaps } from './snowMaps';

export interface SnowSystem {
  /**
   * Once a frame with the point the shell follows (the player; the camera target in the editor): moves the shell and, in
   * the game, keeps the tracks field, stamps the orb's furrow along its path and the walkers' prints.
   */
  update: (frameDelta: number, orb: Vector3) => void;
  /** Queue one orb-sized brush (heading defaults to the orb's last). */
  stamp: (x: number, z: number, dirX?: number, dirZ?: number) => void;
  /** Bake the static snow again from the live terrain and tuning (runs at creation when on, else the first frame it is); ms. */
  rebake: () => number;
  /** What the shell costs (triangles per draw, the last bake in ms, 0 = not baked yet) and where the tracks window sits. */
  stats: () => {
    triangles: number;
    bakeMs: number;
    fieldCentre: { x: number; z: number };
    bankS: number;
    /** Brushes stamped since the page loaded (the orb's and the walkers'). */
    brushesDrawn: number;
  };
  dispose: () => void;
}

const NO_WALKERS: SnowEmitterSources = { villagers: () => null, sheepWithin: null };
/** The orb's trail is drawn once it has moved this far (m), and a move over `JUMP_M` (a teleport) is one print, not a path. */
const MIN_SWEEP_M = 0.002;
const JUMP_M = 8;

export function createSnowSystem(opts: {
  scene: Scene;
  renderer: WebGPURenderer;
  sun: DirectionalLight;
  terrain: Pick<MapTerrainContext, 'splatMaterial' | 'getWorldY'>;
  /** Called when the snow depth gameplay sees changes (shell on or off, re-bake): the grass map must be filled again. */
  onDepthChange?: () => void;
  /** Whose footprints besides the orb's (villagers, sheep); omitted = the orb only. */
  walkers?: SnowEmitterSources;
  /**
   * Just the snow to look at (the map editor): no tracks, no prints, no depth for gameplay, and no sun shadow on it (the
   * editor's terrain has none).
   */
  basic?: boolean;
}): SnowSystem {
  const cfg = VISUAL.snow;
  const basic = opts.basic === true;
  const { splatMaterial, getWorldY } = opts.terrain;
  const field = createSnowField(cfg.field.windowM, cfg.field.res);
  const maps = createSnowMaps(
    Math.round(WORLD.SIZE / cfg.bake.texelM),
    cfg.bake.texelM,
    clipmapCoarsestCellM(cfg.shell),
  );
  const material = createSnowShellMaterial({
    terrain: splatMaterial,
    sun: opts.sun,
    field,
    maps,
    spec: cfg.shell,
    shadows: !basic,
  });
  const surface = createSnowShellMesh(material, material.depth, cfg.shell);
  opts.scene.add(surface.mesh);
  const walkers = createSnowEmitters(field.queue, snowDepthAt, opts.walkers ?? NO_WALKERS);

  let bakeMs = 0;
  let depthMap: Parameters<typeof setActiveSnowDepth>[0] = null;
  /** Whether the depth is published to gameplay and the grass (follows `cfg.enabled`; never in basic mode). */
  let depthActive = false;
  const publishDepth = (on: boolean): void => {
    if (basic || on === depthActive) return;
    depthActive = on;
    setActiveSnowDepth(on ? depthMap : null);
    opts.onDepthChange?.();
  };
  const rebake = (): number => {
    const t0 = performance.now();
    const aspect = cfg.line.aspect;
    const sun = sunDirectionFromSpherical(
      aspect.referenceElevationDeg,
      aspect.referenceAzimuthDeg,
      new Vector3(),
    );
    const bake = bakeSnow({
      size: maps.size,
      texelM: maps.texelM,
      chiselY: getWorldY,
      slopeRock: slopeRockDerivedFromNormalY,
      heightScale: WORLD.HEIGHT_SCALE,
      tune: cfg.line,
      sunDir: [sun.x, sun.y, sun.z],
      thicknessM: cfg.thicknessM,
    });
    maps.update(bake);
    // gameplay and the grass read the same depth the shell draws (only while the shell is on, see `update`)
    depthMap = { size: bake.size, texelM: bake.texelM, depth: bake.depth };
    if (depthActive) {
      setActiveSnowDepth(depthMap);
      opts.onDepthChange?.();
    }
    bakeMs = performance.now() - t0;
    if (import.meta.env.DEV) console.info(`[snow] baked ${maps.size}^2 in ${bakeMs.toFixed(0)} ms`);
    return bakeMs;
  };

  /** The field window's centre (NaN until the shell first runs) and the frame time not yet applied as fade. */
  const centre = { x: Number.NaN, z: Number.NaN };
  let bank = 0;
  /** Where the orb last left a print; NaN until the shell is on. */
  const lastPrint = { x: Number.NaN, z: 0 };
  let headX = 0;
  let headZ = 1;
  let brushesDrawn = 0;
  /** How much faster the prints fill in now: falling snow rebuilds them. */
  const snowfallPace = (): number => 1 + cfg.refill.snowfallMul * weatherLook.snow01;
  const sweep: Sweep = { dirX: 0, dirZ: 1, lenM: 0 };
  const stamp = (x: number, z: number, dirX = headX, dirZ = headZ, lenM = 0) =>
    field.queue({
      x,
      z,
      halfA: cfg.orb.halfA,
      halfB: cfg.orb.halfB,
      dirX,
      dirZ,
      depthM: cfg.orb.depthM,
      bermM: cfg.orb.bermM,
      lenM,
    });

  /** Re-centre the window on the orb (clearing what entered) and fade the prints, in one pass when either is due. */
  const upkeepField = (frameDelta: number, orb: Vector3) => {
    const { snapM, hysteresisM } = cfg.field;
    const next = {
      x: recentreAxis(centre.x, orb.x, snapM, hysteresisM),
      z: recentreAxis(centre.z, orb.z, snapM, hysteresisM),
    };
    const taken = bankDecayTime(bank, frameDelta * snowfallPace(), cfg.refill.passS);
    bank = taken.bank;
    const moved = !Number.isNaN(centre.x) && (next.x !== centre.x || next.z !== centre.z);
    if (moved || taken.apply > 0) {
      const from = Number.isNaN(centre.x) ? next : centre;
      field.maintain(
        opts.renderer,
        from,
        next,
        decayFactor(taken.apply, cfg.refill.depressionTauS),
        decayFactor(taken.apply, cfg.refill.bermTauS),
      );
    }
    centre.x = next.x;
    centre.z = next.z;
  };

  /** The way the orb went since the last frame as ONE swept brush: a trench with no steps in it, at any speed or fps. */
  const printTrail = (orb: Vector3) => {
    if (!cfg.autoTrail) {
      lastPrint.x = Number.NaN;
      return;
    }
    if (sweepStep(lastPrint, orb, MIN_SWEEP_M, JUMP_M, sweep)) {
      headX = sweep.dirX;
      headZ = sweep.dirZ;
      stamp(orb.x, orb.z, sweep.dirX, sweep.dirZ, sweep.lenM);
    }
  };

  /** Villagers' and sheep's prints, only near enough the orb that a print cannot wrap round the window. */
  const printWalkers = (frameDelta: number, orb: Vector3) => {
    if (cfg.walkerTracks)
      walkers.update(frameDelta, orb, cfg.field.windowM / 2 - cfg.field.hysteresisM);
    else walkers.reset();
  };

  // On from the start: bake and publish the depth now (the loading screen hides it) and draw the shell in the shader warm-up,
  // rather than on the first frame played.
  surface.mesh.visible = cfg.enabled;
  if (cfg.enabled) {
    rebake();
    publishDepth(true);
    if (!basic) field.warmUp(opts.renderer);
  }

  return {
    stamp,
    rebake,
    stats: () => ({
      triangles: surface.triangles,
      bakeMs,
      fieldCentre: { ...centre },
      bankS: bank,
      brushesDrawn,
    }),
    update: (frameDelta, orb) => {
      surface.mesh.visible = cfg.enabled;
      if (!cfg.enabled) {
        publishDepth(false);
        lastPrint.x = Number.NaN;
        walkers.reset();
        bank += frameDelta * snowfallPace(); // time passes for the prints while the shell is off
        return;
      }
      if (bakeMs === 0) {
        rebake();
        if (!basic) field.warmUp(opts.renderer);
      }
      publishDepth(true);
      material.sync();
      material.uCam.value.set(orb.x, orb.z);
      if (basic) return;
      upkeepField(frameDelta, orb);
      printTrail(orb);
      printWalkers(frameDelta, orb);
      brushesDrawn += field.flush(opts.renderer);
    },
    dispose: () => {
      walkers.reset();
      if (depthActive) setActiveSnowDepth(null);
      opts.scene.remove(surface.mesh);
      surface.dispose();
      material.depth.dispose();
      material.dispose();
      maps.dispose();
      field.dispose();
    },
  };
}
