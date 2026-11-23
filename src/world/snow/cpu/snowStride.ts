// src/world/snow/cpu/snowStride.ts — footprints at an even stride along a path, whatever the frame rate
//
// A mover that is drawn once a frame covers different distances per frame; stamping one print per frame would leave gaps at
// low fps and bunch up at high. This walks the segment since the last print and emits one every `strideM`, carrying the
// remainder. A jump of more than `maxStamps` strides (a teleport, a camera cut) is not a path: one print at the end.
// Pure: no imports.

export interface StridePoint {
  x: number;
  z: number;
}

/** One stretch of path as a single brush: unit heading and the length swept back from the end point (0 = a single print). */
export interface Sweep {
  dirX: number;
  dirZ: number;
  lenM: number;
}

/**
 * The path from `last` to `to` as one swept brush written to `out`, and `last` moves to `to`. Nothing (false) until the mover
 * is at least `minM` from `last` (it keeps counting from there, so a slow crawl still draws), and at the start (a NaN x in
 * `last`, which is only set). A move over `jumpM` was a teleport, not a path: a single print at the end (`lenM` 0).
 */
export function sweepStep(
  last: StridePoint,
  to: StridePoint,
  minM: number,
  jumpM: number,
  out: Sweep,
): boolean {
  if (Number.isNaN(last.x)) {
    last.x = to.x;
    last.z = to.z;
    return false;
  }
  const dx = to.x - last.x;
  const dz = to.z - last.z;
  const dist = Math.hypot(dx, dz);
  if (dist < minM) return false;
  out.dirX = dx / dist;
  out.dirZ = dz / dist;
  out.lenM = dist > jumpM ? 0 : dist;
  last.x = to.x;
  last.z = to.z;
  return true;
}

/**
 * Emits the prints between `last` and `to` (heading = direction of travel) and advances `last` to the last one.
 * `last` with a NaN x means no print yet: `to` becomes the start and nothing is emitted. Returns the count.
 */
export function walkStride(
  last: StridePoint,
  to: StridePoint,
  strideM: number,
  maxStamps: number,
  emit: (x: number, z: number, dirX: number, dirZ: number) => void,
): number {
  if (Number.isNaN(last.x)) {
    last.x = to.x;
    last.z = to.z;
    return 0;
  }
  const dx = to.x - last.x;
  const dz = to.z - last.z;
  const dist = Math.hypot(dx, dz);
  if (dist < strideM) return 0;
  const dirX = dx / dist;
  const dirZ = dz / dist;
  if (dist > maxStamps * strideM) {
    last.x = to.x;
    last.z = to.z;
    emit(to.x, to.z, dirX, dirZ);
    return 1;
  }
  const n = Math.floor(dist / strideM);
  for (let k = 1; k <= n; k++) {
    emit(last.x + dirX * strideM * k, last.z + dirZ * strideM * k, dirX, dirZ);
  }
  last.x += dirX * strideM * n;
  last.z += dirZ * strideM * n;
  return n;
}
