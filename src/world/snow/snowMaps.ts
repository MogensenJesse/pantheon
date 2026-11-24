// src/world/snow/snowMaps.ts — the baked snow as textures over the whole map
//
//   hull      R32F    hull Y (m); read with integer loads in the vertex stage (float32 is not filterable)
//   snow      RGBA16F hull slope x, hull slope z, snow depth (m), 0; filtered, read by the vertex and the fragment stage
//   presence  R8      1 where a block (as wide as the shell's coarsest cell) has snow in or next to it (`snowPresenceBlocks`);
//                     integer loads, vertex stage
//
// Texel (i, j) is centred at `(i + 0.5) * texelM - size * texelM / 2` (see cpu/snowBake.ts), so u = (x + half) / worldM.
import {
  DataTexture,
  DataUtils,
  FloatType,
  HalfFloatType,
  LinearFilter,
  NearestFilter,
  RedFormat,
  RGBAFormat,
  UnsignedByteType,
} from 'three';
import { SHELL_MIN_DEPTH_M, type SnowBake, snowPresenceBlocks } from './cpu/snowBake';

export interface SnowMaps {
  readonly hull: DataTexture;
  readonly snow: DataTexture;
  readonly presence: DataTexture;
  /** Blocks per side of `presence`, and a block's width (m). */
  readonly presenceBlocks: number;
  readonly presenceBlockM: number;
  readonly size: number;
  readonly texelM: number;
  /** Overwrite every texture with a (re)bake of the same size. */
  update: (bake: SnowBake) => void;
  dispose: () => void;
}

/** `presenceBlockM` must be at least the shell's coarsest cell (its vertices check 2 x 2 blocks). */
export function createSnowMaps(size: number, texelM: number, presenceBlockM: number): SnowMaps {
  const n = size * size;
  const blockTexels = Math.max(1, Math.round(presenceBlockM / texelM));
  const hull = new DataTexture(new Float32Array(n), size, size, RedFormat, FloatType);
  hull.name = 'SnowHull';
  hull.minFilter = NearestFilter;
  hull.magFilter = NearestFilter;
  hull.generateMipmaps = false;
  hull.flipY = false;
  const snowData = new Uint16Array(4 * n);
  const snow = new DataTexture(snowData, size, size, RGBAFormat, HalfFloatType);
  snow.name = 'SnowMap';
  snow.minFilter = LinearFilter;
  snow.magFilter = LinearFilter;
  snow.generateMipmaps = false;
  snow.flipY = false;
  const presenceBlocks = Math.ceil(size / blockTexels);
  const presenceData = new Uint8Array(presenceBlocks * presenceBlocks);
  const presence = new DataTexture(
    presenceData,
    presenceBlocks,
    presenceBlocks,
    RedFormat,
    UnsignedByteType,
  );
  presence.name = 'SnowPresence';
  presence.minFilter = NearestFilter;
  presence.magFilter = NearestFilter;
  presence.generateMipmaps = false;
  presence.flipY = false;
  return {
    hull,
    snow,
    presence,
    presenceBlocks,
    presenceBlockM: blockTexels * texelM,
    size,
    texelM,
    update: (bake) => {
      (hull.image.data as Float32Array).set(bake.hull);
      for (let k = 0; k < n; k++) {
        const d = bake.depth[k];
        snowData[4 * k] = d > 0 ? DataUtils.toHalfFloat(bake.slope[2 * k]) : 0;
        snowData[4 * k + 1] = d > 0 ? DataUtils.toHalfFloat(bake.slope[2 * k + 1]) : 0;
        snowData[4 * k + 2] = d > 0 ? DataUtils.toHalfFloat(d) : 0;
      }
      // a little under the cut, so half-float rounding of the depth can never show snow in a block marked empty
      const blocks = snowPresenceBlocks(bake.depth, size, blockTexels, SHELL_MIN_DEPTH_M * 0.9);
      for (let k = 0; k < blocks.length; k++) presenceData[k] = blocks[k] * 255;
      hull.needsUpdate = true;
      snow.needsUpdate = true;
      presence.needsUpdate = true;
    },
    dispose: () => {
      hull.dispose();
      snow.dispose();
      presence.dispose();
    },
  };
}
