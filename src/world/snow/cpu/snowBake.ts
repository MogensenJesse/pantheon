// src/world/snow/cpu/snowBake.ts — the static snow, baked once at load: hull height, snow depth and hull slope per texel
//
// Where snow lies (`VISUAL.snow.line`): a height line jittered by triangle noise, less on slopes facing the reference sun,
// none on steep faces (`1 - slopeRock`). This is the only implementation of the snow line (the terrain has no snow of its
// own); the weather's snowfall starts at the same `heightStart`.
// The hull is the chisel (walkable Y, AGENTS height rule) smoothed over about 4 m, plus `thicknessM x weight`:
// soft drifts in hollows, bare chisel poking through on sharp convex ridges (depth 0 there, the shell drops out).
// Pure: samplers come in as functions, so the node checks can bake a synthetic mountain.
import { clamp01, smoothstepEdges } from '../../../core/math/scalar.ts';
import { triNoise3D } from './snowNoise.ts';

/** Pixels of the shell where the snow is thinner than this (m) are dropped (the terrain shows); also the presence cut. */
export const SHELL_MIN_DEPTH_M = 0.03;
/** `mountainWeight` pulls the line's start and end down by these shares of itself (a wider snow line). */
const MOUNTAIN_START_PAD = 0.12;
const MOUNTAIN_END_PAD = 0.08;

/** The snow line tuning (`VISUAL.snow.line`); only the fields the bake reads. */
export interface SnowBakeTune {
  heightStart: number;
  heightEnd: number;
  mountainWeight: number;
  noise: { amplitude: number; scale: number };
  aspect: { strength: number; shadeBoost: number };
}

export interface SnowBakeSource {
  /** Texels per side and metres per texel; texel (i, j) is centred at `(i + 0.5) * texelM - size * texelM / 2`. */
  size: number;
  texelM: number;
  /** Walkable chisel Y (m) at a world XZ. */
  chiselY: (x: number, z: number) => number;
  /** 0-1 steep-face weight from a face normal's Y (`slopeRockDerivedFromNormalY`). */
  slopeRock: (ny: number) => number;
  /** Metres per unit of normalised height. */
  heightScale: number;
  tune: SnowBakeTune;
  /** Unit vector towards the aspect reference sun. */
  sunDir: readonly [number, number, number];
  /** Snow depth (m) where the weight is 1. */
  thicknessM: number;
}

export interface SnowBake {
  size: number;
  texelM: number;
  /** Hull Y (m); equals the chisel where there is no snow, can sit below it on sharp ridges. */
  hull: Float32Array;
  /** Snow above the chisel (m), 0 where bare. */
  depth: Float32Array;
  /** dY/dx, dY/dz of the hull, two floats per texel (0 where bare). */
  slope: Float32Array;
}

/** Normalised height below which there is no snow at all, before the noise. */
const lineStart = (tune: SnowBakeTune): number =>
  tune.heightStart - tune.mountainWeight * MOUNTAIN_START_PAD;

/** dY/dx and dY/dz of `field` at texel (i, j) by central differences (one-sided at the edges). */
function centralSlope(
  field: Float32Array,
  size: number,
  texelM: number,
  i: number,
  j: number,
): [number, number] {
  const il = Math.max(0, i - 1);
  const ir = Math.min(size - 1, i + 1);
  const jl = Math.max(0, j - 1);
  const jr = Math.min(size - 1, j + 1);
  return [
    (field[j * size + ir] - field[j * size + il]) / ((ir - il) * texelM),
    (field[jr * size + i] - field[jl * size + i]) / ((jr - jl) * texelM),
  ];
}

/** The snow weight before the steep-face cancel: height line with noise, then the sun-aspect factor. */
export function snowWeight(
  tune: SnowBakeTune,
  heightNorm: number,
  wx: number,
  wz: number,
  normal: readonly [number, number, number],
  sunDir: readonly [number, number, number],
): number {
  const { heightEnd, mountainWeight, noise, aspect } = tune;
  const start = lineStart(tune);
  if (heightNorm + noise.amplitude < start) return 0;
  const n = triNoise3D(wx * noise.scale, 0, wz * noise.scale);
  const heightEff = heightNorm + (n - 0.5) * 2 * noise.amplitude;
  const line = smoothstepEdges(start, heightEnd - mountainWeight * MOUNTAIN_END_PAD, heightEff);
  const exposure = clamp01(normal[0] * sunDir[0] + normal[1] * sunDir[1] + normal[2] * sunDir[2]);
  const aspectMul = (1 + aspect.shadeBoost) * (1 - exposure) + (1 - aspect.strength) * exposure;
  return clamp01(line * aspectMul);
}

/** Separable [1 2 3 2 1] / 9 blur with clamped edges (about 4 m at 2 m texels). */
function blurTriangle(src: Float32Array, size: number): Float32Array {
  const tmp = new Float32Array(src.length);
  const out = new Float32Array(src.length);
  const k = [1, 2, 3, 2, 1];
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      let s = 0;
      for (let d = -2; d <= 2; d++) {
        s += src[j * size + Math.min(size - 1, Math.max(0, i + d))] * k[d + 2];
      }
      tmp[j * size + i] = s / 9;
    }
  }
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      let s = 0;
      for (let d = -2; d <= 2; d++) {
        s += tmp[Math.min(size - 1, Math.max(0, j + d)) * size + i] * k[d + 2];
      }
      out[j * size + i] = s / 9;
    }
  }
  return out;
}

export function bakeSnow(src: SnowBakeSource): SnowBake {
  const { size, texelM, tune } = src;
  const n = size * size;
  const half = (size * texelM) / 2;
  const chisel = new Float32Array(n);
  for (let j = 0; j < size; j++) {
    const z = (j + 0.5) * texelM - half;
    for (let i = 0; i < size; i++) chisel[j * size + i] = src.chiselY((i + 0.5) * texelM - half, z);
  }
  const smooth = blurTriangle(chisel, size);

  const hull = new Float32Array(n);
  const depth = new Float32Array(n);
  const start = lineStart(tune);
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      const k = j * size + i;
      const y = chisel[k];
      hull[k] = y;
      if (y / src.heightScale + tune.noise.amplitude < start) continue;
      const [sx, sz] = centralSlope(chisel, size, texelM, i, j);
      const len = Math.hypot(sx, 1, sz);
      const w =
        snowWeight(
          tune,
          y / src.heightScale,
          (i + 0.5) * texelM - half,
          (j + 0.5) * texelM - half,
          [-sx / len, 1 / len, -sz / len],
          src.sunDir,
        ) *
        (1 - src.slopeRock(1 / len));
      if (w <= 0) continue;
      // follow the smoothed ground only as far as there is snow: a continuous edge at the snow line
      const rise = smoothstepEdges(0, 0.25, w) * (smooth[k] - y) + src.thicknessM * w;
      hull[k] = y + rise;
      depth[k] = rise > 0 ? rise : 0;
    }
  }

  const slope = new Float32Array(2 * n);
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      const k = j * size + i;
      if (depth[k] <= 0) continue;
      [slope[2 * k], slope[2 * k + 1]] = centralSlope(hull, size, texelM, i, j);
    }
  }
  return { size, texelM, hull, depth, slope };
}

/**
 * Which blocks of `blockTexels` x `blockTexels` texels hold snow at least `minDepthM` deep, counting a texel one texel into
 * its neighbours (the shell reads the depth bilinearly, so a deep texel shows up to one texel away): 1 or 0 per block,
 * row-major, `ceil(size / blockTexels)` blocks a side. The shell sinks what has no snow near it under the terrain.
 */
export function snowPresenceBlocks(
  depth: Float32Array,
  size: number,
  blockTexels: number,
  minDepthM: number,
): Uint8Array {
  const blocks = Math.ceil(size / blockTexels);
  const out = new Uint8Array(blocks * blocks);
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      if (depth[j * size + i] < minDepthM) continue;
      for (let dj = -1; dj <= 1; dj++) {
        for (let di = -1; di <= 1; di++) {
          const bi = Math.floor((i + di) / blockTexels);
          const bj = Math.floor((j + dj) / blockTexels);
          if (bi >= 0 && bj >= 0 && bi < blocks && bj < blocks) out[bj * blocks + bi] = 1;
        }
      }
    }
  }
  return out;
}
