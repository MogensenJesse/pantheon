// @ts-nocheck — TSL node typings are incomplete (same as world/terrain/material/biomeSplatDisplacement.ts)
// src/world/snow/shell/snowShellLookTsl.ts — fragment helpers of the shell: the surface texture's relief and the glints
import {
  dot,
  float,
  floor,
  max,
  min,
  mix,
  normalize,
  smoothstep,
  triNoise3D,
  vec2,
  vec3,
} from 'three/tsl';
import { hashLatticeCell } from '../../grass/compute/shared/vegetationVisibilityTsl';

type TslNode = any;

/** Forward differences over this share of a noise wavelength. */
const NOISE_STEP = 0.08;
/** A noise layer's slope fades out while a pixel grows from this share of its wavelength to the second (it would shimmer). */
const NOISE_RESOLVED = [0.12, 0.45] as const;

/**
 * Slope (x = dh/dx, y = dh/dz) and height (z, 0..1) of one layer of triangle noise with wavelength `lambda` (m) and slope
 * scale `slope`; `seed` offsets the pattern, `pixelM` is the pixel footprint (m).
 */
export function noiseRelief(
  xz: TslNode,
  lambda: TslNode,
  slope: TslNode,
  seed: number,
  pixelM: TslNode,
): TslNode {
  const at = (dx: number, dz: number) =>
    triNoise3D(
      vec3(
        xz.x.div(lambda).add(seed + dx * NOISE_STEP),
        float(0),
        xz.y.div(lambda).add(seed * 1.7 + dz * NOISE_STEP),
      ),
      float(0.2),
      float(0),
    );
  const h = at(0, 0);
  const resolved = float(1).sub(
    smoothstep(lambda.mul(NOISE_RESOLVED[0]), lambda.mul(NOISE_RESOLVED[1]), pixelM),
  );
  const k = slope.mul(resolved).div(NOISE_STEP);
  return vec3(at(1, 0).sub(h).mul(k), at(0, 1).sub(h).mul(k), h);
}

/** A glint's radius is at least this many pixels (the painterly pass and the depth of field wipe out a single one). */
const PIXELS_PER_SPECK_RADIUS = 2;
/** A speck's radius as a share of its cell, and the largest it may grow to (it would bleed into the next cell). */
const SPECK_SHARE = 0.07;
const SPECK_MAX_SHARE = 0.45;
/** A speck sits somewhere in the middle of its cell, this far from the edges (share). */
const SPECK_MARGIN = 0.2;

/**
 * Glints: one speck per world-XZ lattice cell (`uGlint.y` m), lit while its random crystal faces halfway between the sun and
 * the eye (`half`): about `1 - tightness` of the cells at a time, a different set as the view moves. The crystal faces a
 * random way on the outward side of the surface; `spread` < 1 pulls it towards `normal`. A speck is never smaller than about
 * two pixels: the smaller it would be, the dimmer (its light is spread, not lost). Returns sun brightness (x `uGlint.x`),
 * faded out between `uGlintFade.x` and `.y` metres from the eye.
 *
 * `uGlint` = (strength, cell m, spread, tightness).
 */
export function snowGlint(opts: {
  worldXZ: TslNode;
  normal: TslNode;
  half: TslNode;
  pixelM: TslNode;
  eyeDist: TslNode;
  uGlint: TslNode;
  uGlintFade: TslNode;
}): TslNode {
  const { worldXZ, normal, half, pixelM, eyeDist, uGlint, uGlintFade } = opts;
  const grid = worldXZ.div(uGlint.y);
  const cell = floor(grid);
  const salt = (k: number) => hashLatticeCell(cell.x, cell.y, float(k));
  const speckAt = vec2(salt(1), salt(2))
    .mul(1 - 2 * SPECK_MARGIN)
    .add(SPECK_MARGIN);
  const up = salt(3).mul(2).sub(1);
  const around = salt(4).mul(6.2831853);
  const ring = float(1).sub(up.mul(up)).max(0).sqrt();
  const random = vec3(ring.mul(around.cos()), up, ring.mul(around.sin()));
  const crystal = normalize(mix(normal, random.mul(dot(random, normal).sign()), uGlint.z));
  const flash = smoothstep(
    uGlint.w,
    float(1).sub(float(1).sub(uGlint.w).mul(0.15)),
    dot(crystal, half),
  );
  const speckM = uGlint.y.mul(SPECK_SHARE);
  const radiusM = min(
    max(speckM, pixelM.mul(PIXELS_PER_SPECK_RADIUS)),
    uGlint.y.mul(SPECK_MAX_SHARE),
  );
  const away = grid.sub(cell).sub(speckAt).length().mul(uGlint.y);
  const speck = float(1)
    .sub(smoothstep(radiusM.mul(0.35), radiusM, away))
    .mul(min(float(1), speckM.div(radiusM)));
  const near = float(1).sub(smoothstep(uGlintFade.x, uGlintFade.y, eyeDist));
  return flash.mul(speck).mul(near).mul(uGlint.x);
}
