// @ts-nocheck — TSL node typings are incomplete (same as world/terrain/material/biomeSplatDisplacement.ts)
// src/world/snow/shell/snowShellSurfaceTsl.ts — the shell's height (vertex stage): hull, tracks, lift, geomorph, sink
//
// Each clipmap vertex goes to its level's snapped lattice around `uCam` and reads the hull height from the baked R32F map
// (four integer loads, bilinear by hand) and, on the fine levels near the orb, the tracks field. Towards its level's outer
// edge it slides onto the next level's surface (geomorph), and where no snow is near it sinks under the terrain.
import {
  abs,
  attribute,
  clamp,
  Fn,
  float,
  floor,
  fract,
  ivec2,
  max,
  min,
  mix,
  positionLocal,
  smoothstep,
  step,
  textureLoad,
  vec2,
  vec3,
} from 'three/tsl';
import { SHELL_MIN_DEPTH_M } from '../cpu/snowBake';
import {
  type ClipmapSpec,
  clipmapCoarsestCellM,
  MORPH_END_CELLS,
  MORPH_START_CELLS,
} from '../cpu/snowClipmap';
import type { SnowMaps } from '../snowMaps';

type TslNode = any;

/** Only levels with cells up to this (m) take the tracks as geometry; coarser ones get them as shading only. */
const FIELD_GEOMETRY_CELL_M = 0.51;
/** The berm stands at full height once the snow is this deep (m); it fades in from `SHELL_MIN_DEPTH_M`. */
const BERM_FULL_DEPTH_M = 0.2;
/** Shell with no snow near it sinks this far (m) plus one cell under its height: under the terrain, so never shaded. */
const SINK_M = 4;

/** What the vertex and fragment stages of the shell share. */
export interface ShellContext {
  maps: SnowMaps;
  /** The tracks field (x furrow m, y berm m) and the baked snow map, as TSL texture nodes. */
  fieldTex: TslNode;
  snowTex: TslNode;
  /** World XZ to the baked maps' UV and to the toroidal field's UV. */
  mapUv: (xz: TslNode) => TslNode;
  toFieldUv: (xz: TslNode) => TslNode;
  /** World XZ the clipmap follows (the orb). */
  uCam: TslNode;
  /** Metres of lift per metre of a level's cell size. */
  uLift: TslNode;
  /** 1 near the orb, fading to 0 where the tracks end (`fieldNearM`..`fieldFarM`). */
  trackReach: (xz: TslNode) => TslNode;
}

/**
 * The tracks' change to the snow height at a point: the berm (only where there is snow to pile up) minus the furrow (never
 * deeper than the snow, so it never cuts into the terrain), times `reach`. The vertex height and the fragment normal both
 * use it, so the shading matches the shape.
 */
export function trackRelief(field: TslNode, depth: TslNode, reach: TslNode): TslNode {
  return field.y
    .mul(smoothstep(SHELL_MIN_DEPTH_M, BERM_FULL_DEPTH_M, depth))
    .sub(min(field.x, depth))
    .mul(reach);
}

/** The shell's world position node for the clipmap built from `spec`. */
export function createShellPosition(ctx: ShellContext, spec: ClipmapSpec): TslNode {
  const { maps, fieldTex, snowTex, mapUv, toFieldUv, uCam, uLift, trackReach } = ctx;
  const worldM = maps.size * maps.texelM;
  const aCell = attribute('aCell', 'float');
  const coarsestCell = clipmapCoarsestCellM(spec);

  // Hull Y at a world XZ: bilinear over the four nearest texel centres (integer loads: R32F is not filterable).
  const hullAt = Fn(([xz]) => {
    const limit = float(maps.size - 1 - 1e-3);
    const p = xz
      .add(worldM / 2)
      .div(maps.texelM)
      .sub(0.5)
      .clamp(vec2(0, 0), vec2(limit, limit));
    const cell = p.floor();
    const t = p.sub(cell);
    const at = (dx, dz) => textureLoad(maps.hull, ivec2(cell.x.add(dx), cell.y.add(dz))).r;
    return mix(mix(at(0, 0), at(1, 0), t.x), mix(at(0, 1), at(1, 1), t.x), t.y);
  });

  // The shell's height at a world XZ as a level with cells of `cell` m draws it: the hull, the tracks (fine levels only)
  // and the lift.
  const surfaceAt = (xz, cell) => {
    const reach = trackReach(xz).mul(step(cell, float(FIELD_GEOMETRY_CELL_M)));
    const relief = trackRelief(fieldTex.sample(toFieldUv(xz)), snowTex.sample(mapUv(xz)).b, reach);
    return hullAt(xz).add(relief).add(cell.mul(uLift));
  };

  // 1 where one of the presence blocks the cells around `xz` touch has snow. A level's cell is never wider than a block,
  // so those cells touch at most 2 x 2 blocks.
  const snowNear = (xz) => {
    const toBlock = (v) =>
      floor(v.add(worldM / 2).div(maps.presenceBlockM)).clamp(0, maps.presenceBlocks - 1);
    const lo = toBlock(xz.sub(aCell));
    const hi = toBlock(xz.add(aCell).sub(1e-3));
    const has = (bx, bz) => textureLoad(maps.presence, ivec2(bx, bz)).r;
    return step(
      0.5,
      max(max(has(lo.x, lo.y), has(hi.x, lo.y)), max(has(lo.x, hi.y), has(hi.x, hi.y))),
    );
  };

  return Fn(() => {
    const snapped = floor(uCam.div(aCell).add(0.5)).mul(aCell);
    const xz = vec2(positionLocal.x, positionLocal.z).add(snapped);
    // Geomorph: towards its level's outer edge a vertex slides onto the next level's surface (the coarse triangle it lies
    // on: the mean of the two coarse vertices of its edge or diagonal), by the orb's exact distance, so when the levels
    // re-snap as the orb moves nothing jumps. Odd lattice lines are the ones the coarse level skips. The coarsest level
    // has nothing to slide onto.
    const odd = fract(floor(xz.div(aCell).add(0.5)).mul(0.5)).mul(2);
    const toA = vec2(odd.x, odd.y.negate()).mul(aCell);
    const coarseCell = aCell.mul(2);
    const coarse = surfaceAt(xz.add(toA), coarseCell)
      .add(surfaceAt(xz.sub(toA), coarseCell))
      .mul(0.5);
    const away = max(abs(xz.x.sub(uCam.x)), abs(xz.y.sub(uCam.y))).div(aCell);
    const morph = clamp(
      away.sub(MORPH_START_CELLS).div(MORPH_END_CELLS - MORPH_START_CELLS),
      0,
      1,
    ).mul(step(aCell, float(coarsestCell * 0.75)));
    // No snow near: sink under the terrain. The colour pass draws after the terrain, so the GPU drops those pixels before
    // shading them; every triangle that touches a sunk vertex lies in the cells checked, so it has no snow to lose.
    const sink = float(1).sub(snowNear(xz)).mul(aCell.add(SINK_M));
    return vec3(xz.x, mix(surfaceAt(xz, aCell), coarse, morph).sub(sink), xz.y);
  })();
}
