// src/world/village/model/assetKeys.ts — village kit asset keys and per-type metadata (pure, no three)

export const BUILDING_TYPES = [
  'temple',
  'house_a',
  'house_b',
  'house_c',
  'workshop',
  'granary',
  'farmstead',
  'shrine',
  'well',
] as const;

export type VillageBuildingType = (typeof BUILDING_TYPES)[number];

/** 0 foundation, 1 frame, 2 finished. */
export type VillageStage = 0 | 1 | 2;

const SINGLE_STAGE_TYPES: ReadonlySet<VillageBuildingType> = new Set(['temple', 'well']);
const GLOW_TYPES: ReadonlySet<VillageBuildingType> = new Set([
  'temple',
  'house_a',
  'house_b',
  'house_c',
  'workshop',
]);

/** Stages a type is built through; single-stage types only exist finished. */
export function buildingStages(type: VillageBuildingType): readonly VillageStage[] {
  return SINGLE_STAGE_TYPES.has(type) ? [2] : [0, 1, 2];
}

export function hasWindowGlow(type: VillageBuildingType): boolean {
  return GLOW_TYPES.has(type);
}

export function stageKey(type: VillageBuildingType, stage: VillageStage): string {
  return `village_${type}_s${stage}`;
}

export function glowKey(type: VillageBuildingType): string {
  return `village_${type}_glow`;
}

export const FENCE_KEY = 'village_fence';
export const STOCKPILE_KEY = 'village_stockpile';
export const GRAVE_KEY = 'village_grave';
export const STUMP_KEY = 'village_stump';
/** Bundles a villager carries in their arms: real size, origin at the bundle's centre-bottom. */
export const LOG_BUNDLE_KEY = 'village_log_bundle';
export const WHEAT_SHEAF_KEY = 'village_wheat_sheaf';

/**
 * The woodcutters' camp (lumber outpost) by the trees outside the village, stages as for buildings (0 crew camp,
 * 1 lean-to frame, 2 covered log store). A kit model only: not a building type, the planner does not place it.
 */
export function lumberCampKey(stage: VillageStage): string {
  return `village_lumber_camp_s${stage}`;
}

/**
 * The barracks: a palisaded training yard (weapon rack, straw dummy) before a turf-roofed hall, stages as for buildings
 * (0 hall plinth and staked yard, 1 hall frame and half the palisade, 2 finished). A kit model only: not a building type.
 */
export function barracksKey(stage: VillageStage): string {
  return `village_barracks_s${stage}`;
}

/**
 * The wizards' tower: a round stone tower with a balcony and a flared shingle spire crowned by a crystal, stages as for
 * buildings (0 plinth and first course, 1 half-built in scaffolding, 2 finished). A kit model only: not a building type.
 */
export function wizardTowerKey(stage: VillageStage): string {
  return `village_wizard_tower_s${stage}`;
}

/**
 * Kit convention (placeholder and GLB alike): metres, +Y up, origin at the footprint base
 * centre with y = 0 at the floor, and the door on local +Z.
 */
export interface VillageAssetMeta {
  /** Footprint inside the walls (m): local x by z. */
  footprint: readonly [number, number];
  /** Height from floor to the highest point (m). */
  height: number;
  /** Door centre on the footprint edge (local x, z). */
  door: readonly [number, number];
  /** Chimney top (local x, y, z); smoke rises from here. */
  chimney?: readonly [number, number, number];
  /** Height above the floor (m) of the player orb that floats over the roof, on the building's axis. */
  crownY?: number;
  /** Builder standing spots around the building (local x, z). */
  workSlots: readonly (readonly [number, number])[];
}
