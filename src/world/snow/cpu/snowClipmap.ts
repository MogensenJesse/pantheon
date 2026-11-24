// src/world/snow/cpu/snowClipmap.ts — the shell's snapped clipmap as plain arrays (the mesh wraps them in a BufferGeometry)
//
// Level l is a square ring of `cells` x `cells` cells of size `cellM * 2^l` with a hole in the middle that the finer level
// covers. Every vertex carries its level's cell size (`aCell`): the vertex shader adds the camera position snapped to that
// size, so each level's lattice is fixed in the world. The levels snap independently, so a hole edge can sit up to 0.75 cell
// off the finer level's edge; the hole is one cell smaller than the finer level's extent to cover that. Where a level ends,
// its vertices have slid (geomorph, by the orb's exact distance) onto the next level's surface, so the overlap draws the
// same surface twice and a re-snap as the orb moves changes nothing you can see. Pure: no imports.

export interface ClipmapSpec {
  /** Levels, finest first. */
  levels: number;
  /** Cells per side of every level (multiple of 4). */
  cells: number;
  /** Cell size (m) of the finest level; each level doubles it. */
  cellM: number;
}

export interface ClipmapArrays {
  /** Local XZ lattice per vertex as (x, 0, z). */
  positions: Float32Array;
  /** Cell size (m) of the vertex's level. */
  cell: Float32Array;
  indices: Uint16Array | Uint32Array;
  triangles: number;
}

/** Half of the hole, in cells of the level itself. */
export const clipmapHoleHalf = (cells: number): number => cells / 4 - 1;

/** Cell size (m) of level `level`. */
export const clipmapCellM = (spec: ClipmapSpec, level: number): number => spec.cellM * 2 ** level;

/** Cell size (m) of the coarsest level (the one that does not morph). */
export const clipmapCoarsestCellM = (spec: ClipmapSpec): number =>
  clipmapCellM(spec, spec.levels - 1);

/** Whether cell (a, b) of a level other than the finest is in its hole (the finer level draws there). */
const inHole = (spec: ClipmapSpec, level: number, a: number, b: number): boolean => {
  const hole = clipmapHoleHalf(spec.cells);
  return (
    level > 0 &&
    Math.abs(a + 0.5 - spec.cells / 2) < hole &&
    Math.abs(b + 0.5 - spec.cells / 2) < hole
  );
};

export function buildClipmapArrays(spec: ClipmapSpec): ClipmapArrays {
  const { levels, cells } = spec;
  const side = cells + 1;
  const vertsPerLevel = side * side;
  const positions = new Float32Array(levels * vertsPerLevel * 3);
  const cell = new Float32Array(levels * vertsPerLevel);
  const index: number[] = [];
  for (let l = 0; l < levels; l++) {
    const c = clipmapCellM(spec, l);
    const base = l * vertsPerLevel;
    for (let b = 0; b <= cells; b++) {
      for (let a = 0; a <= cells; a++) {
        const v = base + b * side + a;
        positions[3 * v] = (a - cells / 2) * c;
        positions[3 * v + 2] = (b - cells / 2) * c;
        cell[v] = c;
      }
    }
    for (let b = 0; b < cells; b++) {
      for (let a = 0; a < cells; a++) {
        if (inHole(spec, l, a, b)) continue;
        const v00 = base + b * side + a;
        const v10 = v00 + 1;
        const v01 = v00 + side;
        const v11 = v01 + 1;
        index.push(v00, v01, v10, v10, v01, v11);
      }
    }
  }
  const indices = positions.length / 3 > 65535 ? new Uint32Array(index) : new Uint16Array(index);
  return { positions, cell, indices, triangles: index.length / 3 };
}

/** Half extent (m) of the coarsest level: past this the clipmap draws nothing. */
export const clipmapExtentM = (spec: ClipmapSpec): number =>
  (spec.cells / 2) * clipmapCoarsestCellM(spec);

/** Whether level `l` draws world point (px, pz) when the clipmap follows (camX, camZ); the shader's snapping, replayed. */
export function clipmapLevelDraws(
  spec: ClipmapSpec,
  l: number,
  camX: number,
  camZ: number,
  px: number,
  pz: number,
): boolean {
  const c = clipmapCellM(spec, l);
  const sx = Math.floor(camX / c + 0.5) * c;
  const sz = Math.floor(camZ / c + 0.5) * c;
  const a = Math.floor((px - sx) / c) + spec.cells / 2;
  const b = Math.floor((pz - sz) / c) + spec.cells / 2;
  if (a < 0 || b < 0 || a >= spec.cells || b >= spec.cells) return false;
  return !inHole(spec, l, a, b);
}

/** Whether some level draws world point (px, pz) when the clipmap follows (camX, camZ). */
export function clipmapCovers(
  spec: ClipmapSpec,
  camX: number,
  camZ: number,
  px: number,
  pz: number,
): boolean {
  for (let l = 0; l < spec.levels; l++) {
    if (clipmapLevelDraws(spec, l, camX, camZ, px, pz)) return true;
  }
  return false;
}

/**
 * Geomorph band, in the level's own cells from the orb (max of |dx|, |dz|). The next level can start drawing 29 cells out
 * (its hole is 30 of these cells and its centre snaps up to one cell off the orb), so the morph is done by 28; the level
 * itself reaches at least 31.5 cells, and the one inside it is fully morphed by 14 of these cells, before this one starts.
 */
export const MORPH_START_CELLS = 20;
export const MORPH_END_CELLS = 28;

/**
 * Height of level `l`'s mesh at world (px, pz) with the shader's geomorph: each vertex slides from `height(x, z, cell)` (the
 * surface a level with that cell size gives at a point) onto the next level's triangle under it, then the triangle is
 * interpolated. Every cell is split along its (x1, z0)-(x0, z1) diagonal, as `buildClipmapArrays` indexes it.
 */
export function clipmapHeightAt(
  spec: ClipmapSpec,
  l: number,
  camX: number,
  camZ: number,
  px: number,
  pz: number,
  height: (x: number, z: number, cell: number) => number,
): number {
  const c = clipmapCellM(spec, l);
  const vertex = (vx: number, vz: number): number => {
    const ox = Math.abs(Math.round(vx / c)) % 2;
    const oz = Math.abs(Math.round(vz / c)) % 2;
    const coarse =
      (height(vx + ox * c, vz - oz * c, 2 * c) + height(vx - ox * c, vz + oz * c, 2 * c)) / 2;
    const away = Math.max(Math.abs(vx - camX), Math.abs(vz - camZ)) / c;
    const t = Math.min(
      1,
      Math.max(0, (away - MORPH_START_CELLS) / (MORPH_END_CELLS - MORPH_START_CELLS)),
    );
    const morph = l < spec.levels - 1 ? t : 0;
    return height(vx, vz, c) * (1 - morph) + coarse * morph;
  };
  const x0 = Math.floor(px / c) * c;
  const z0 = Math.floor(pz / c) * c;
  const u = (px - x0) / c;
  const v = (pz - z0) / c;
  const h10 = vertex(x0 + c, z0);
  const h01 = vertex(x0, z0 + c);
  if (u + v <= 1) {
    const h00 = vertex(x0, z0);
    return h00 + u * (h10 - h00) + v * (h01 - h00);
  }
  const h11 = vertex(x0 + c, z0 + c);
  return h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11);
}
