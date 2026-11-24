// src/world/terrain/tsl/terrainStylizeColorTsl.ts — painterly albedo ramp (scene fog owns aerial)
import { clamp, dot, Fn, mix, vec3 } from 'three/tsl';

type TslNode = any;

export type StylizePaletteStopMap = {
  shore: TslNode;
  forest: TslNode;
  hills: TslNode;
  mountain: TslNode;
  rock: TslNode;
  path: TslNode;
  meadow: TslNode;
  water: TslNode;
};

const LUMA = vec3(0.2126, 0.7152, 0.0722);

/**
 * Land (shore/forest/hills/mountain) plus slope-rock / path / meadow / water overlays, in the albedo
 * splat's overlay order. (Snow is the deep-snow shell, world/snow/, drawn over the terrain.)
 */
const splatWeightedBiomeColor = Fn(
  ([
    shore,
    forest,
    hills,
    mountain,
    rock,
    path,
    meadow,
    water,
    hwUsed,
    slopeRockW,
    pathW,
    meadowW,
    waterW,
  ]: TslNode[]) => {
    const land = shore
      .mul(hwUsed.x)
      .add(forest.mul(hwUsed.y))
      .add(hills.mul(hwUsed.z))
      .add(mountain.mul(hwUsed.w));
    return mix(mix(mix(mix(land, rock, slopeRockW), path, pathW), meadow, meadowW), water, waterW);
  },
);

function splatStylizePaletteStop(
  map: StylizePaletteStopMap,
  hwUsed: TslNode,
  slopeRockW: TslNode,
  pathW: TslNode,
  meadowW: TslNode,
  waterW: TslNode,
): TslNode {
  return splatWeightedBiomeColor(
    map.shore,
    map.forest,
    map.hills,
    map.mountain,
    map.rock,
    map.path,
    map.meadow,
    map.water,
    hwUsed,
    slopeRockW,
    pathW,
    meadowW,
    waterW,
  );
}

/**
 * Luma-only palette ramps. Lighting owns the N·L hue split.
 * Noon vs golden-hour is already lerped into the palette uniforms on the CPU.
 */
export function stylizePaletteRamps(opts: {
  sampledAlbedo: TslNode;
  paletteSun: StylizePaletteStopMap;
  paletteGround: StylizePaletteStopMap;
  paletteShadow: StylizePaletteStopMap;
  hwUsed: TslNode;
  slopeRockW: TslNode;
  pathW: TslNode;
  meadowW: TslNode;
  waterW: TslNode;
}): { unlit: TslNode; lit: TslNode; paletteAlbedo: TslNode } {
  const sun = splatStylizePaletteStop(
    opts.paletteSun,
    opts.hwUsed,
    opts.slopeRockW,
    opts.pathW,
    opts.meadowW,
    opts.waterW,
  );
  const ground = splatStylizePaletteStop(
    opts.paletteGround,
    opts.hwUsed,
    opts.slopeRockW,
    opts.pathW,
    opts.meadowW,
    opts.waterW,
  );
  const shadow = splatStylizePaletteStop(
    opts.paletteShadow,
    opts.hwUsed,
    opts.slopeRockW,
    opts.pathW,
    opts.meadowW,
    opts.waterW,
  );
  const luma = clamp(dot(opts.sampledAlbedo, LUMA), 0, 1);
  const unlit = mix(shadow, ground, luma);
  const lit = mix(ground, sun, luma);
  const paletteAlbedo = mix(unlit, lit, luma);
  return { unlit, lit, paletteAlbedo };
}
