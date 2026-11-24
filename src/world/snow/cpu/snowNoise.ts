// src/world/snow/cpu/snowNoise.ts — CPU port of three's `triNoise3D` (TSL), the noise that jitters the snow line
//
// Same four iterations and constants as three/src/nodes/math/TriNoise3D.js, at time 0 (no drift).
// Pure: no imports, so the node checks can run it.

const tri = (x: number): number => Math.abs(x - Math.floor(x) - 0.5);

/** Triangle-wave noise in [0, ~1.1], the value `triNoise3D(vec3(px, py, pz), speed, 0)` gives on the GPU. */
export function triNoise3D(px: number, py: number, pz: number): number {
  let x = px;
  let y = py;
  let z = pz;
  let bx = px;
  let by = py;
  let bz = pz;
  let scale = 1.4;
  let sum = 0;
  for (let i = 0; i < 4; i++) {
    const qx = bx * 2;
    const qy = by * 2;
    const qz = bz * 2;
    x += tri(qz + tri(qy));
    y += tri(qz + tri(qx));
    z += tri(qy + tri(qx));
    bx *= 1.8;
    by *= 1.8;
    bz *= 1.8;
    scale *= 1.5;
    x *= 1.2;
    y *= 1.2;
    z *= 1.2;
    sum += tri(z + tri(x + tri(y))) / scale;
    bx += 0.14;
    by += 0.14;
    bz += 0.14;
  }
  return sum;
}
