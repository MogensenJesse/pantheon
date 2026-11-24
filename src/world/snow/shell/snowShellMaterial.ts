// @ts-nocheck — TSL node typings are incomplete (same as world/terrain/material/biomeSplatDisplacement.ts)
// src/world/snow/shell/snowShellMaterial.ts — the shell's two materials: a depth pass and the lit snow (fragment colour)
//
// Vertex: `snowShellSurfaceTsl.ts`. Fragment: the snow depth map is the alpha (below `SHELL_MIN_DEPTH_M` the pixel is
// dropped and the bare terrain shows); its slope, the tracks' relief and the surface texture make the normal; the lighting
// is the terrain's (`terrainUniforms`, receiver sun shadow) with a soft wrap, cavity in the furrow and hollows, and glints
// (`snowShellLookTsl.ts`). The same surface is drawn twice: a cheap depth-only pass before the terrain, and the colour pass
// after it, with the shell sunk under the terrain wherever no snow is near, so the full shading only runs on snow that is
// actually seen.
import { Color, type DirectionalLight, Vector2, Vector4 } from 'three';
import {
  cameraPosition,
  dot,
  Fn,
  float,
  fract,
  fwidth,
  If,
  max,
  min,
  mix,
  normalize,
  positionWorld,
  smoothstep,
  texture,
  uniform,
  vec2,
  vec3,
} from 'three/tsl';
import { MeshBasicNodeMaterial } from 'three/webgpu';
import { VISUAL } from '../../../config/visualTuning';
import {
  computeTerrainSunVisFloor,
  createReceiverSunShadowNode,
} from '../../../rendering/sunShadow';
import type { TerrainSplatMaterial } from '../../terrain/material/createTerrainSplatMaterial';
import { SHELL_MIN_DEPTH_M } from '../cpu/snowBake';
import type { ClipmapSpec } from '../cpu/snowClipmap';
import type { SnowField } from '../snowField';
import type { SnowMaps } from '../snowMaps';
import { noiseRelief, snowGlint } from './snowShellLookTsl';
import { createShellPosition, type ShellContext, trackRelief } from './snowShellSurfaceTsl';

export type SnowShellMaterial = MeshBasicNodeMaterial & {
  /** The depth-only pass drawn before the terrain (same surface); dispose it with this one. */
  depth: MeshBasicNodeMaterial;
  /** World XZ the clipmap follows (the orb); each level snaps it to its own cell size. */
  uCam: { value: Vector2 };
  /** Once a frame: copies the live `VISUAL.snow` look numbers (albedo, track reach, glints, texture, lift) into uniforms. */
  sync: () => void;
};

/** Compressed snow: the furrow darkens to this share at 0.3 m deep, and smooths the surface texture away. */
const FURROW_CAVITY = 0.62;
/** The surface texture's swell: its hollows (height below this band) darken by `texture.hollowShade`. */
const HOLLOW_BAND = [0.3, 0.65] as const;

export function createSnowShellMaterial(opts: {
  terrain: TerrainSplatMaterial;
  sun: DirectionalLight;
  field: SnowField;
  maps: SnowMaps;
  spec: ClipmapSpec;
  /** Receive the sun's shadow (default true); off where the terrain itself is unshadowed (the editor). */
  shadows?: boolean;
}): SnowShellMaterial {
  const { terrain, field, maps } = opts;
  const { terrainUniforms: U } = terrain;
  const cfg = VISUAL.snow;
  const worldM = maps.size * maps.texelM;

  const uCam = uniform(new Vector2());
  const uAlbedo = uniform(new Color());
  const uReach = uniform(new Vector2()); // tracks reach: full up to x, gone by y (m)
  const uGlint = uniform(new Vector4()); // strength, cell (m), spread, tightness
  const uGlintFade = uniform(new Vector2()); // fade near, far (m)
  const uTexA = uniform(new Vector4()); // surface texture: swell wavelength (m), swell slope, grain wavelength (m), grain slope
  const uTexB = uniform(new Vector4()); // hollow shade, light wrap, fade near, fade far (m)
  const uLift = uniform(0); // m of lift per m of the level's cell size

  const ctx: ShellContext = {
    maps,
    fieldTex: texture(field.texture),
    snowTex: texture(maps.snow),
    mapUv: (xz) => xz.add(worldM / 2).div(worldM),
    toFieldUv: (xz) => fract(xz.div(field.windowM)),
    uCam,
    uLift,
    trackReach: (xz) => float(1).sub(smoothstep(uReach.x, uReach.y, xz.sub(uCam).length())),
  };
  const { fieldTex, snowTex, mapUv, toFieldUv } = ctx;

  const sunShadow = opts.shadows === false ? null : createReceiverSunShadowNode(opts.sun);
  const texelM = field.windowM / field.res;
  const worldXZ = vec2(positionWorld.x, positionWorld.z);
  const mapSample = snowTex.sample(mapUv(worldXZ));
  // explicit LOD: these are read inside a branch, where implicit derivatives are undefined
  const reliefAt = (xz) =>
    trackRelief(fieldTex.sample(toFieldUv(xz)).level(0), snowTex.sample(mapUv(xz)).level(0).b, 1);

  const color = Fn(() => {
    const reach = ctx.trackReach(worldXZ);
    const gx = float(0).toVar();
    const gz = float(0).toVar();
    const furrow = float(0).toVar();
    If(reach.greaterThan(0.001), () => {
      // slope of the tracks' relief over a two-texel baseline, added to the hull's slope
      const e = float(2 * texelM);
      const dx = vec2(e, 0);
      const dz = vec2(0, e);
      gx.assign(
        reliefAt(worldXZ.add(dx))
          .sub(reliefAt(worldXZ.sub(dx)))
          .div(e.mul(2))
          .mul(reach),
      );
      gz.assign(
        reliefAt(worldXZ.add(dz))
          .sub(reliefAt(worldXZ.sub(dz)))
          .div(e.mul(2))
          .mul(reach),
      );
      furrow.assign(min(fieldTex.sample(toFieldUv(worldXZ)).level(0).x, mapSample.b).mul(reach));
    });
    const toEye = cameraPosition.sub(positionWorld);
    const eyeDist = toEye.length();
    const pixelM = max(fwidth(worldXZ.x), fwidth(worldXZ.y));

    // surface texture: a soft swell and fine powder bend the normal, and the swell's hollows are a little darker; compressed
    // snow (the furrow) is smooth, and the texture fades with distance
    const texFade = float(1)
      .sub(smoothstep(uTexB.z, uTexB.w, eyeDist))
      .mul(float(1).sub(smoothstep(0, 0.2, furrow).mul(0.8)));
    const swell = noiseRelief(worldXZ, uTexA.x, uTexA.y, 0, pixelM);
    const powder = noiseRelief(worldXZ, uTexA.z, uTexA.w, 5.7, pixelM);
    const n = normalize(
      vec3(
        mapSample.r.add(gx).add(swell.x.add(powder.x).mul(texFade)).negate(),
        1,
        mapSample.g.add(gz).add(swell.y.add(powder.y).mul(texFade)).negate(),
      ),
    );
    const hollow = float(1).sub(smoothstep(HOLLOW_BAND[0], HOLLOW_BAND[1], swell.z));
    const cavity = mix(float(1), float(FURROW_CAVITY), smoothstep(0, 0.3, furrow)).mul(
      float(1).sub(uTexB.x.mul(hollow).mul(texFade)),
    );
    const sunVis = sunShadow ? computeTerrainSunVisFloor(sunShadow, U.uShadowFloor) : float(1);
    const facing = dot(n, U.uSunDirection);
    // light wraps round the terminator (it scatters inside snow); `wrap` 0 is plain diffuse
    const lit = max(facing.add(uTexB.y), 0).div(float(1).add(uTexB.y));
    const sunLight = U.uSunColor.mul(U.uSunIntensity);
    const light = U.uAmbientColor.mul(U.uAmbientIntensity).add(sunLight.mul(lit).mul(sunVis));
    const glint = snowGlint({
      worldXZ,
      normal: n,
      half: normalize(U.uSunDirection.add(toEye.div(eyeDist))),
      pixelM,
      eyeDist,
      uGlint,
      uGlintFade,
    })
      .mul(sunVis)
      .mul(smoothstep(0, 0.15, max(facing, 0)));
    return uAlbedo.mul(cavity).mul(light).add(sunLight.mul(glint));
  });

  // Two draws of the same surface. The depth pass goes first and only writes depth where there is snow (one texture read a
  // pixel), so the terrain and grass under the snow are culled before they are shaded. The colour pass goes after the
  // terrain and does not write depth: it shades only the snow left in front, and none of the sunk shell.
  const positionNode = createShellPosition(ctx, opts.spec);
  const depth = new MeshBasicNodeMaterial();
  depth.name = 'snow-shell-depth';
  depth.lights = false;
  depth.positionNode = positionNode;
  depth.colorNode = vec3(0);
  depth.opacityNode = mapSample.b;
  depth.alphaTest = SHELL_MIN_DEPTH_M;
  depth.colorWrite = false;
  // pull the shell towards the camera a hair so it wins the depth test against the terrain it hides
  depth.polygonOffset = true;
  depth.polygonOffsetFactor = -2;
  depth.polygonOffsetUnits = -2;

  const material = new MeshBasicNodeMaterial() as SnowShellMaterial;
  material.name = 'snow-shell';
  material.lights = false;
  material.positionNode = positionNode;
  material.colorNode = color();
  material.opacityNode = mapSample.b;
  material.alphaTest = SHELL_MIN_DEPTH_M;
  material.depthWrite = false;
  // a little further forward than the depth pass, so its own depth never fails it
  material.polygonOffset = true;
  material.polygonOffsetFactor = -2;
  material.polygonOffsetUnits = -4;
  material.depth = depth;
  material.uCam = uCam;
  let albedo = '';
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
