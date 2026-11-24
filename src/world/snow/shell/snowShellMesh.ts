// src/world/snow/shell/snowShellMesh.ts — the shell as one snapped clipmap, drawn twice (levels and snapping: cpu/snowClipmap.ts)
//
// The meshes sit at the origin; the vertex shader moves every vertex to its level's snapped lattice around `uCam`. The depth
// pass draws first (it hides the terrain under the snow), the colour pass right after the terrain (renderOrder 1.5; the
// terrain is 1), so the shell sunk where there is no snow is culled by the terrain before it is shaded.
import { BufferAttribute, BufferGeometry, Group, type Material, Mesh } from 'three';
import { buildClipmapArrays, type ClipmapSpec } from '../cpu/snowClipmap';

export interface SnowShellMesh {
  /** Both draws; toggle `visible` here. */
  mesh: Group;
  /** Triangles per draw. */
  triangles: number;
  dispose: () => void;
}

export function createSnowShellMesh(
  material: Material,
  depthMaterial: Material,
  spec: ClipmapSpec,
): SnowShellMesh {
  const arrays = buildClipmapArrays(spec);
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(arrays.positions, 3));
  geometry.setAttribute('aCell', new BufferAttribute(arrays.cell, 1));
  geometry.setIndex(new BufferAttribute(arrays.indices, 1));
  // The vertex shader moves everything: the bounds are meaningless.
  const depth = new Mesh(geometry, depthMaterial);
  depth.name = 'Snow shell depth';
  depth.frustumCulled = false;
  depth.renderOrder = -10;
  const color = new Mesh(geometry, material);
  color.name = 'Snow shell';
  color.frustumCulled = false;
  color.renderOrder = 1.5;
  const mesh = new Group();
  mesh.name = 'Snow shell';
  mesh.add(depth, color);
  mesh.visible = false;
  return {
    mesh,
    triangles: arrays.triangles,
    dispose: () => geometry.dispose(),
  };
}
