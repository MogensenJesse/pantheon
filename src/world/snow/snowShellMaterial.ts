// @ts-nocheck — TSL node typings are incomplete (same as world/terrain/material/biomeSplatDisplacement.ts)
// src/world/snow/snowShellMaterial.ts — the shell: baked hull - furrow + berm (vertex), baked + field normal, cavity AO and the terrain's own lighting (fragment)
//
// Vertex: each clipmap vertex goes to its level's snapped lattice around `uCam`, reads the hull height from the baked R32F map
// (four integer loads, bilinear by hand) and, on the fine levels near the orb, the tracks field. Fragment: the snow depth map
// is the alpha (below `MIN_DEPTH_M` the pixel is dropped and the bare terrain shows), its slope plus the field's gradient is
// the normal, and the lighting is the terrain's (`terrainUniforms`, receiver sun shadow).
import { Color, type DirectionalLight, Vector2, Vector4 } from 'three';
import {
  abs,
  attribute,
  cameraPosition,
  clamp,
  dot,
  Fn,
  float,
  floor,
  fract,
  fwidth,
  If,
  ivec2,
  max,
  min,
  mix,
  normalize,
  positionLocal,
  positionWorld,
  smoothstep,
  step,
  texture,
  textureLoad,
  triNoise3D,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import { MeshBasicNodeMaterial } from 'three/webgpu';
import { VISUAL } from '../../config/visualTuning';
import { computeTerrainSunVisFloor, createReceiverSunShadowNode } from '../../rendering/sunShadow';
import { hashLatticeCell } from '../grass/compute/shared/vegetationVisibilityTsl';
import type { TerrainSplatMaterial } from '../terrain/material/createTerrainSplatMaterial';
import { MORPH_END_CELLS, MORPH_START_CELLS } from './cpu/snowClipmap';
import type { SnowField } from './snowField';
import type { SnowMaps } from './snowMaps';

export type SnowShellMaterial = MeshBasicNodeMaterial & {
  /** World XZ the clipmap follows (the orb); each level snaps it to its own cell size. */
  uCam: { value: Vector2 };
  /** Once a frame: copies the live `VISUAL.snow` look numbers (albedo, track reach, glints) into the shader's uniforms. */
  sync: () => void;
};

/** Pixels where the snow is thinner than this (m) are dropped: the terrain shows. */
const MIN_DEPTH_M = 0.03;
/** A glint's radius is at least this many pixels. */
const PIXELS_PER_SPECK_RADIUS = 2;
/** Only levels with cells up to this (m) take the tracks as geometry; coarser ones get them as shading only. */
const FIELD_GEOMETRY_CELL_M = 0.51;

export function createSnowShellMaterial(opts: {
  terrain: TerrainSplatMaterial;
  sun: DirectionalLight;
  field: SnowField;
  maps: SnowMaps;
}): SnowShellMaterial {
  const { terrain, field, maps } = opts;
  const { terrainUniforms: U } = terrain;
  const cfg = VISUAL.snow;
  const fieldTex = texture(field.texture);
  const snowTex = texture(maps.snow);
  const worldM = maps.size * maps.texelM;
  const mapUv = (xz) => xz.add(worldM / 2).div(worldM);
  const toFieldUv = (xz) => fract(xz.div(field.windowM));

  const uCam = uniform(new Vector2());
  const uAlbedo = uniform(new Color(cfg.albedo));
  const uReach = uniform(new Vector2(cfg.fieldNearM, cfg.fieldFarM)); // tracks reach: full up to x, gone by y (m)
  const uGlint = uniform(new Vector4()); // strength, cell (m), spread, tightness
  const uGlintFade = uniform(new Vector2()); // fade near, far (m)
  const uTexA = uniform(new Vector4()); // surface texture: swell wavelength (m), swell slope, grain wavelength (m), grain slope
  const uTexB = uniform(new Vector4()); // hollow shade, light wrap, fade near, fade far (m)
  const uLift = uniform(cfg.shellLift); // m of lift per m of the level's cell size
  const aCell = attribute('aCell', 'float');
  const trackReach = (xz) => float(1).sub(smoothstep(uReach.x, uReach.y, xz.sub(uCam).length()));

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

  // The shell's height at a world XZ as a level with cells of `cell` m draws it: the hull, the tracks (fine levels only; the
  // furrow never cuts below the terrain, the berm only stands where there is snow) and the lift.
  const surfaceAt = (xz, cell) => {
    const depth = snowTex.sample(mapUv(xz)).b;
    const reach = trackReach(xz).mul(step(cell, float(FIELD_GEOMETRY_CELL_M)));
    const f = fieldTex.sample(toFieldUv(xz));
    return hullAt(xz)
      .sub(min(f.x, depth).mul(reach))
      .add(f.y.mul(smoothstep(MIN_DEPTH_M, 0.2, depth)).mul(reach))
      .add(cell.mul(uLift));
  };
  const coarsestCell = cfg.shell.cellM * 2 ** (cfg.shell.levels - 1);

  const position = Fn(() => {
    const snapped = floor(uCam.div(aCell).add(0.5)).mul(aCell);
    const xz = vec2(positionLocal.x, positionLocal.z).add(snapped);
    // Geomorph: towards its level's outer edge a vertex slides onto the next level's surface (the coarse triangle it lies
    // on: the mean of the two coarse vertices of its edge or diagonal), by the orb's exact distance, so when the levels
    // re-snap as the orb moves nothing jumps. Odd lattice lines are the ones the coarse level skips.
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
    return vec3(xz.x, mix(surfaceAt(xz, aCell), coarse, morph), xz.y);
  });

  const sunShadow = createReceiverSunShadowNode(opts.sun);
  const texelM = field.windowM / field.res;
  const worldXZ = vec2(positionWorld.x, positionWorld.z);
  const mapSample = snowTex.sample(mapUv(worldXZ));
  const trackHeight = (xz) => {
    const s = fieldTex.sample(toFieldUv(xz)).level(0);
    return s.y.sub(s.x);
  };

  // Slope (dx, dz) and height (0..1) of one layer of triangle noise with the given wavelength (m): forward differences over
  // 8 % of a wavelength. The slope fades out as the wavelength nears a pixel, where it would only shimmer.
  const NOISE_STEP = 0.08;
  const noiseLayer = (xz, lambda, slope, seed, pixelM) => {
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
    const resolved = float(1).sub(smoothstep(lambda.mul(0.12), lambda.mul(0.45), pixelM));
    const k = slope.mul(resolved).div(NOISE_STEP);
    return vec3(at(1, 0).sub(h).mul(k), at(0, 1).sub(h).mul(k), h);
  };

  const color = Fn(() => {
    const reach = trackReach(worldXZ);
    const gx = float(0).toVar();
    const gz = float(0).toVar();
    const furrow = float(0).toVar();
    If(reach.greaterThan(0.001), () => {
      // slope of (berm - furrow) over a two-texel baseline: the print's relief, added to the hull's slope
      const e = float(2 * texelM);
      gx.assign(
        trackHeight(worldXZ.add(vec2(e, 0)))
          .sub(trackHeight(worldXZ.sub(vec2(e, 0))))
          .div(e.mul(2))
          .mul(reach),
      );
      gz.assign(
        trackHeight(worldXZ.add(vec2(0, e)))
          .sub(trackHeight(worldXZ.sub(vec2(0, e))))
          .div(e.mul(2))
          .mul(reach),
      );
      furrow.assign(fieldTex.sample(toFieldUv(worldXZ)).level(0).x.mul(reach));
    });
    const toEye = cameraPosition.sub(positionWorld);
    const eyeDist = toEye.length();
    const pixelM = max(fwidth(worldXZ.x), fwidth(worldXZ.y));

    // surface texture: a soft swell and fine powder bend the normal, and the swell's hollows are a little darker; compressed
    // snow (the furrow) is smooth, and the texture fades with distance
    const texFade = float(1)
      .sub(smoothstep(uTexB.z, uTexB.w, eyeDist))
      .mul(float(1).sub(smoothstep(0, 0.2, furrow).mul(0.8)));
    const swell = noiseLayer(worldXZ, uTexA.x, uTexA.y, 0, pixelM);
    const powder = noiseLayer(worldXZ, uTexA.z, uTexA.w, 5.7, pixelM);
    const n = normalize(
      vec3(
        mapSample.r.add(gx).add(swell.x.add(powder.x).mul(texFade)).negate(),
        1,
        mapSample.g.add(gz).add(swell.y.add(powder.y).mul(texFade)).negate(),
      ),
    );
    const hollow = float(1).sub(smoothstep(0.3, 0.65, swell.z));
    const cavity = mix(float(1), float(0.62), smoothstep(0, 0.3, furrow)).mul(
      float(1).sub(uTexB.x.mul(hollow).mul(texFade)),
    );
    const sunVis = computeTerrainSunVisFloor(sunShadow, U.uShadowFloor);
    const facing = dot(n, U.uSunDirection);
    const ndl = max(facing, 0);
    // light wraps round the terminator (it scatters inside snow); `wrap` 0 is plain diffuse
    const lit = max(facing.add(uTexB.y), 0).div(float(1).add(uTexB.y));
    const sunLight = U.uSunColor.mul(U.uSunIntensity);
    const light = U.uAmbientColor.mul(U.uAmbientIntensity).add(sunLight.mul(lit).mul(sunVis));

    // glints: one speck per lattice cell, lit while its random crystal faces halfway between the sun and the eye
    const half = normalize(U.uSunDirection.add(toEye.div(eyeDist)));
    const grid = worldXZ.div(uGlint.y);
    const cell = floor(grid);
    const salt = (k) => hashLatticeCell(cell.x, cell.y, float(k));
    const speckAt = vec2(salt(1), salt(2)).mul(0.6).add(0.2);
    // a crystal faces a random way on the outward side of the surface; `spread` < 1 pulls it towards the surface normal
    const up = salt(3).mul(2).sub(1);
    const around = salt(4).mul(6.2831853);
    const ring = float(1).sub(up.mul(up)).max(0).sqrt();
    const random = vec3(ring.mul(around.cos()), up, ring.mul(around.sin()));
    const crystal = normalize(mix(n, random.mul(dot(random, n).sign()), uGlint.z));
    const flash = smoothstep(
      uGlint.w,
      float(1).sub(float(1).sub(uGlint.w).mul(0.15)),
      dot(crystal, half),
    );
    // a speck is never smaller than about two pixels (the painterly pass and the depth of field wipe out a single one); the
    // smaller it would be, the dimmer (its light is spread, not lost)
    const speckM = uGlint.y.mul(0.07);
    const radiusM = min(max(speckM, pixelM.mul(PIXELS_PER_SPECK_RADIUS)), uGlint.y.mul(0.45));
    const away = grid.sub(cell).sub(speckAt).length().mul(uGlint.y);
    const speck = float(1)
      .sub(smoothstep(radiusM.mul(0.35), radiusM, away))
      .mul(min(float(1), speckM.div(radiusM)));
    const near = float(1).sub(smoothstep(uGlintFade.x, uGlintFade.y, eyeDist));
    const glint = flash
      .mul(speck)
      .mul(near)
      .mul(sunVis)
      .mul(smoothstep(0, 0.15, ndl))
      .mul(uGlint.x);
    return uAlbedo.mul(cavity).mul(light).add(sunLight.mul(glint));
  });

  const material = new MeshBasicNodeMaterial() as SnowShellMaterial;
  material.name = 'snow-shell';
  material.lights = false;
  material.positionNode = position();
  material.colorNode = color();
  material.opacityNode = mapSample.b;
  material.alphaTest = MIN_DEPTH_M;
  // pull the shell towards the camera a hair so it wins the depth test against the terrain it hides
  material.polygonOffset = true;
  material.polygonOffsetFactor = -2;
  material.polygonOffsetUnits = -2;
  material.uCam = uCam;
  let albedo: string = cfg.albedo;
  material.sync = () => {
    if (cfg.albedo !== albedo) {
      albedo = cfg.albedo;
      uAlbedo.value.set(albedo);
    }
    uReach.value.set(cfg.fieldNearM, cfg.fieldFarM);
    const g = cfg.glints;
    uGlint.value.set(g.strength, Math.max(g.cellM, 1e-3), g.spread, g.tightness);
    uGlintFade.value.set(g.fadeNearM, g.fadeFarM);
    const t = cfg.texture;
    uTexA.value.set(Math.max(t.driftM, 1e-3), t.driftSlope, Math.max(t.grainM, 1e-3), t.grainSlope);
    uTexB.value.set(t.hollowShade, t.wrap, t.fadeNearM, t.fadeFarM);
    uLift.value = cfg.shellLift;
  };
  material.sync();
  return material;
}
