// src/dev/runtime/snowProbe.ts — DEV console hook: window.__pantheonSnow

import type { Vector3 } from 'three';
import type { SnowSystem } from '../../world/snow/snowSystem';
import { installDevHook } from './devHook';

export interface SnowProbeSources {
  snow: SnowSystem;
  /** The live player position, and the camera anchor the orb rides on (what the snow sinks). */
  player: Vector3;
  anchor: Vector3;
}

/**
 * Install `window.__pantheonSnow`: stamp an orb brush, re-bake (the DEV Snow section calls it), read the stats, and the
 * live player and anchor positions. Returns a disposer.
 */
export function initSnowProbe(src: SnowProbeSources): () => void {
  return installDevHook('__pantheonSnow', {
    stamp: src.snow.stamp,
    rebake: src.snow.rebake,
    stats: src.snow.stats,
    player: src.player,
    anchor: src.anchor,
  });
}
