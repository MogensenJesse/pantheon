# Village kit (Blender brief)

The village draws a **code-generated placeholder kit** (`src/world/village/assets/placeholder/`) for every key that has no modelled GLB here yet. Modelled files in this folder replace their key at load (`src/world/village/assets/villageKit.ts`, table `KIT`); missing files keep the placeholder, so the kit can be replaced piece by piece. Placeholder numbers are checked by `npm run check:village-kit`.

**Status:** the GLBs in this folder are baked with the painted atlas (`assets-src/village/textures/`; `assets-src/village/TEXTURES.md` lists the 15 strips of the one shared atlas). All 80 files weigh about 37 MB together: every file embeds the 1024 × 2048 atlas (ETC1S KTX2, about 0.32 MB) and the loader keeps one GPU copy. Footprints, doors, work slots, glow files, stages and LODs are listed under Asset keys; triangle budgets are below.

**Organic full detail** (lod0 only; `Builder.organic` is false for LOD1 and LOD2, which stay straight and keep their budgets): roofs sag and dip along the ridge, long timbers bow and taper, boards are proud and lean, stones are rough. Tune in `temple_build.py` (`BOW`, `ROOF_SAG`, `ROOF_SAG_MAX`, `RIDGE_DIP`, class `RoofShape`) and `house_build.py` (`ROOFS[...]`: lump, dents, wave).

Built by `assets-src/village/temple_build.py` (temple, the shared `Builder` and region table, `banded_slab`), `house_build.py` (house plans in `SPECS`: roof kind, rake-board tips, wall direction, porch, skirt, chimney), `village_extra_build.py` (workshop, granary, well, fence, stockpile, the showcase file) and `village_atlas.py` (the atlas strips, the loader for the painted strips in `assets-src/village/textures/` (or `VILLAGE_TEXTURES_DIR`) with numpy stand-ins as fallback, and the UV pass). Roofs are laid in bands one atlas strip high (`banded_slab`; the strips are metric, see `STRIP_SPECS`), so big planes never stretch a texture, and a per-face U shift (`uoff`) breaks up repeats; the far LODs use flat bands or stretched strip aliases (`shingle_far`, `stone_fit`).

## Conventions (every asset)

- Metres, glTF Y-up. **Origin at the base centre of the footprint, y = 0 at the floor.** The door faces local **+Z** (Blender: −Y).
- The footprint is the inside of the walls; roofs may overhang it. Nothing below y = 0 except hidden foundations.
- **Normals exported.** The shipped `nordic-hut` / `stave-church` GLBs have none and shade flat; do not repeat that.
- Colour: vertex colours (`COLOR_0`) multiply the albedo, so a vertex-coloured mesh with a white material works (the placeholder does exactly this). Textures, if used, are KTX2.
- Three LOD files per asset: `<key>.glb`, `<key>_lod1.glb`, `<key>_lod2.glb`, each with the **same number of submeshes**.
- Material names are classified by substring: avoid `leaf`, `leaves`, `needle`, `bark`, `trunk`, `flower`, `petal`, `plant`, `bush`, `clover`, `mushroom` unless foliage shading is wanted. Suggested names: `wood`, `stone`, `thatch`, `plaster`, `window`, `window_glow`.
- **Metadata as glTF extras** on the building node (Blender custom properties, exported with *Include → Custom Properties*), in glTF axes (x, z = Blender x, −y): `footprint` `[w, d]` (inside of the walls, used for planning and the level pad), `door` `[x, z]`, `workSlots` `[[x, z], …]`, optional `chimney` `[x, y, z]`, optional `crownY` (height of the orb the game hovers on the building's axis). Empties do not survive the bake (its prune step drops them).
- **Textures:** one shared trim-sheet atlas for every building (`assets-src/village/village_atlas.png`, 1024 × 2048, 15 horizontal strips that span the full width: U repeats, V stays inside the strip; the strips and their sizes are in `assets-src/village/TEXTURES.md`). The loader keeps one copy per texture name, so the whole village costs one texture. The painted colours are dark and the props' noon shadow floor is 0.12, so the game grades the textured kit materials: `VISUAL.village.KIT_LOOK` lifts the sun-shadowed sides (`SHADE` 0.5) and multiplies the colours (`GAIN` 1.4); live in the console with `__pantheonVillage.kitLook({ shade, gain })`.
- **LODs are authored** (the bake's automatic simplify cannot reduce flat-shaded meshes: every edge is a UV seam).

## Asset keys

A building is built through stages, each its own mesh with the same footprint and origin:

| Key | Stages | Footprint (m) | Height (m) |
|---|---|---|---|
| `village_house_a_s0` `_s1` `_s2` | foundation, frame, finished | 5 × 4 | 5.6 |
| `village_house_b_s0` `_s1` `_s2` | | 6 × 5 (modelled, porch included) | 6.0 |
| `village_house_c_s0` `_s1` `_s2` | | 7 × 6 (modelled, porch included) | 6.6 |
| `village_workshop_s0` `_s1` `_s2` | open front | 5 × 6 (modelled, front = gable end) | 6.5 |
| `village_granary_s0` `_s1` `_s2` | on 0.9 m stone feet | 3.2 × 3.2 | 6.1 |
| `village_temple_s2` | finished only | 14 × 14 (stone terrace; cruciform temple on it) | 18.9 |
| `village_well_s2` | finished only | 2.2 × 2.2 | 3.4 |
| `village_lumber_camp_s0` `_s1` `_s2` | crew camp, lean-to frame, covered log store (open front) | 5 × 6 | 3.2 |
| `village_barracks_s0` `_s1` `_s2` | hall plinth and staked yard, hall frame and half the palisade, palisaded yard before a turf-roofed hall (gate on the front) | 8 × 10 | 6.1 |
| `village_wizard_tower_s0` `_s1` `_s2` | stone plinth and first course, half-built tower in scaffolding, round stone tower with a balcony, a banner and a flared spire crowned by a crystal | 6.3 × 6.3 | 17.8 |
| `village_woodstore_s0` `_s1` `_s2` | stone feet with the sill logs and a log pile, log walls half up, closed log storehouse on 0.6 m stone feet (door in the front gable) | 3.2 × 3.6 | 5.9 |

Stage 0 is a low foundation (≤ 0.5 m), stage 1 the timber frame with an open roof, stage 2 the finished building. `village_<type>_glow` (house, workshop, temple) is a separate set of flat quads just in front of the windows, coloured warm (vertex colour); the game draws it additively at night. Keep real window panes dark in the main mesh.

Small pieces (single LOD, no stages): `village_fence` (2 m segment along local X: two round posts and two round rails; `fence.glb`) and `village_stockpile` (a pyramid of six logs, about 1.7 × 0.9 × 0.8 m; `stockpile.glb`). Both built by `village_extra_build.py` (`make_pieces`). Carried bundles (single LOD, real size, origin at the centre of the underside): `village_log_bundle` (four 0.8 m logs tied with two ropes; `log_bundle.glb`) and `village_wheat_sheaf` (a tied sheaf, 0.93 m; `wheat_sheaf.glb`). They and the lumber camp (`village_lumber_camp_s*`, the woodcutters' outpost by the trees, not a building type) are built by `lumber_camp_build.py` and not drawn by the game yet. So is the barracks (`village_barracks_s*`: a palisaded training yard with a gate, a weapon rack of spears and a straw dummy, before a turf-roofed hall with shields on its wall; not a building type), built by `barracks_build.py`, its hall a house plan (`SPECS['barracks']`). So is the wizards' tower (`village_wizard_tower_s*`: a round stone tower on a plinth with an arched door, slit windows, a timber balcony and a banner under a flared shingle spire with a crystal; not a building type), built by `tower_build.py`. So is the woodstore (`village_woodstore_s*`, where the village keeps its wood, while the lumber camp is where it is cut: log walls crossing at the corners, both gables open over stacked log ends, split firewood along the right side under the eave, a hoist beam over the door and a plank ramp up to it; not a building type), built by `woodstore_build.py`. `assets-src/village/village_models.blend` stands every model in one row, textured with the stand-in atlas (`make_showcase` rebuilds it from the scripts; a snapshot, the game never reads it). `village_steps` is not used by the game. There are no crop meshes: wheat in the fields is grass (the grass data map's B channel marks the plot; see AGENTS.md).

## Triangle budgets (lod0 / lod1 / lod2)

| Asset | Budget |
|---|---|
| House or workshop or granary, finished | 12,000 / 3,000 / 500 (organic `house_c` 8,336 / 1,926 / 506) |
| Any foundation or frame stage | 4,000 / 2,000 / 600 (`house_c` s0 902 / 122 / 122, s1 3,278 / 1,202 / 554) |
| Temple (hero asset, one instance) | organic 14,962 / 2,152 / 564: stepped shingle courses, stone blocks, battens |
| Well | 1,500 / 500 / 250 (organic 1,566 / 642 / 310: slightly over, and the LODs already were) |
| Fence segment, stockpile | 400 each, single LOD (organic 192 and 360) |
| Villager | 1,200, single LOD (`villagers.glb`: 828 to 1,196; placeholders 180 to 252) |

About 60 buildings are drawn at once, with up to 200 villagers.

## Villager

`villagers.glb` holds all sixteen figures (eight roles x two sexes), built by `assets-src/village/villager_build.py` from the user's style sheets (chunky Norse settlers, about 4 heads tall); the optional `--blend` argument saves a snapshot (none is kept in the repo). Rebuild:

```
blender --background --factory-startup --python assets-src/village/villager_build.py -- --glb public/models/village-kit/villagers.glb [--preview <dir>] [--blend <path>]
```

Segmented toy figures, **no armature**: the vertex shader swings rigid parts about their joints (idle, walk, hammer, pray, carry, chop, hoe, fish). Feet at y = 0, facing +Z, arms hanging. Each figure is a node `villager_<role>_<m|f>` (role = builder, priest, idler, farmer, woodcutter, fisherman, soldier, wizard) with one child per rig part; the child sits at its joint and carries extras `part` (`Torso`, `Head`, `ArmL`, `ArmR`, `LegL`, `LegR`, `Tool` for the work roles and the soldier, hanging from the hand and shown only while working (the soldier's spear stands upright, point up), `Staff` for priests and wizards (the wizard's with a crystal), hidden while praying) and `pivot` (figure space). The pivots must match `VILLAGER_RIG` in `villagerFigure.ts`. Materials are flat colours, except the slots `villager_skin`, `villager_hair` and `villager_tunic`, which the game tints per villager. Back loads (basket, logs, net) belong to the torso, the soldier's round shield to `ArmL`. The game reads no UVs or textures from this file; the placeholders in `villagerFigure.ts` stand in for any figure the file lacks. `npm run check:village-kit` (kit check) verifies parts, slots, triangles and height of every figure.

## Ages

Pantheon itself draws one age; the Hive theme's villages advance through three, and `assets-src/village/age_build.py` builds the kit for the other two (none of it is in `KIT` in `villageKit.ts`, so the game loads none of it):

- **Age 1, the Founding age** (`<type>_a1_s<n>`): primitive Norse builds on the same footprints, doors and work spots: sunken pit houses under thatch (the big hall under sods), an open smithy, a wicker crib on stilts for the granary, a sweep well, a lean-to log camp, a pit hall behind a wattle-fenced yard for the barracks, a timber watchtower with the crystal for the wizards' tower, split wood stacked in a round on flat stones under a thatch cone on a forked pole for the woodstore.
- **Age 3, the Golden age** (`<type>_a3_s<n>`): each age-2 builder run under `STYLE` in `house_build.py` (shingles under a gilded ridge, gilded bargeboards and horns, plain board ends turned dragon heads), its stone dressed pale (the `ashlar` strip), then shields, braziers and gilded vanes; the wizards' tower's spire gilded.
- **Temples:** `temple_a1` (a timber hof in a ship setting of rune stones), `temple_a2` (a plainer stave hof, the Town age's in the theme) and `temple_a3` (`temple` gilded, with raven pillars and the well of Urd); each carries its own `crownY`.

Their metadata is the age-2 type's (footprint, door, work slots); a pit house's or the smithy's `chimney` is where its smoke leaves. The atlas is 1024 x 4096 since: its second half holds `wattle`, `ashlar` and `gold`.

## Making and shipping an asset

Sources live in `assets-src/village/` (not shipped). Every model is generated by script so it can be rebuilt and tweaked by parameter:

1. In Blender (MCP or the Python console):
   ```python
   root = r"<repo>/assets-src/village"
   out = r"<repo>/public/models/village-kit"
   tb, hb, at = {}, {}, {}
   exec(open(root + "/temple_build.py").read(), tb)
   hb['tb'] = tb
   exec(open(root + "/house_build.py").read(), hb)
   exec(open(root + "/village_extra_build.py").read(), hb)
   exec(open(root + "/lumber_camp_build.py").read(), hb)
   exec(open(root + "/barracks_build.py").read(), hb)
   exec(open(root + "/tower_build.py").read(), hb)
   exec(open(root + "/woodstore_build.py").read(), hb)
   exec(open(root + "/age_build.py").read(), hb)
   exec(open(root + "/village_atlas.py").read(), at)
   atlas = root + "/village_atlas.png"
   tb['make'](out, at, atlas)                                   # temple, 3 LODs + glow
   hb['make'](out, at, atlas, kinds=('house_c', 'house_a', 'house_b', 'workshop', 'granary', 'well'))  # every stage and LOD + glow
   hb['make_pieces'](out, at, atlas)                            # fence, stockpile
   hb['make'](out, at, atlas, kinds=('lumber_camp',))           # lumber camp, every stage and LOD
   hb['make_pieces'](out, at, atlas, kinds=('log_bundle', 'wheat_sheaf'))  # carried bundles
   hb['make'](out, at, atlas, kinds=('barracks',))              # barracks, every stage and LOD
   hb['make'](out, at, atlas, kinds=('wizard_tower',))          # wizards' tower, every stage and LOD
   hb['make'](out, at, atlas, kinds=('woodstore',))             # woodstore, every stage and LOD
   hb['make'](out, at, atlas, kinds=[k + a for a in ('_a1', '_a3') for k in hb['AGE_KINDS']])  # the other ages, see below
   hb['make_temples'](out, at, atlas)                           # temple_a1, temple_a2, temple_a3
   hb['make_showcase'](root + "/village_models.blend", at, atlas)
   ```
   This builds the atlas from the painted strips (see `TEXTURES.md`), builds every model and writes `*.gltf` with PNG sidecars. `tb['preview'](path)` renders a flat-colour check image. `make_showcase` empties the scene and saves the .blend, so run it last.
2. Bake each file to KTX2 (`--no-lod`: the LODs are already authored), then delete the sidecars:
   ```bash
   for f in public/models/village-kit/*.gltf; do node scripts/assets/bake-play-props.mjs --one "$f" --no-lod --keep-sources; done
   rm public/models/village-kit/*.gltf public/models/village-kit/*.bin public/models/village-kit/*.png
   ```
   Glow meshes use two materials: `tpl_glow` (cyan, keeps `TEMPLE_RUNE_DAY_GLOW` by day) and `tpl_glow_warm` (dusk only like house windows); the game picks by the `warm` in the material name, the colour is the vertex colour.
3. The loader keeps one copy per texture name: when the atlas changes, re-export and re-bake every file (steps 1 and 2 for all kinds).
4. Add the key to `KIT` in `villageKit.ts` (`type` when the file carries building metadata, `single` when it has no LOD siblings), then `npm run check:village-kit` (the headless sim reads the same extras).
