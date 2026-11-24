// src/editor/core/EditorSession.ts — map editor composition root

import { PointLight, Vector3 } from 'three';
import type { AssetRegistry } from '../../assets/assetManifest';
import { WORLD } from '../../config/world';
import {
  applyBiomeRules,
  inferBiomePaintRulesFromGrids,
} from '../../map/authoring/applyBiomeRules';
import type { GridDirtyRegion } from '../../map/authoring/gridDirtyRegion';
import { scaleHeightFromSource, scanHeightPeak } from '../../map/authoring/scaleMapHeight';
import { defaultBiomeBlurRadiusCells } from '../../map/biomeWeightBake';
import { createEmptyMapGrids } from '../../map/MapGrids';
import { BiomeId } from '../../map/MapTypes';
import { applyMapCumulusDeck, defaultMapCumulusDeck } from '../../map/mapCumulusDeck';
import { resolveMapWaterHeightNorm } from '../../map/mapWater';
import { defaultTerrainAuxMeta } from '../../map/terrainAux';
import { MAX_MAP_ENTITIES } from '../../map/validateMapPayload';
import { setValleyFogEditorPreview } from '../../rendering/atmosphere';
import { setCloudLifeDebug } from '../../rendering/clouds/cloudDevState';
import {
  buildCumulusDeckField,
  readDesignerPreviewDebug,
} from '../../rendering/clouds/cumulusDeckField';
import {
  initMeshCloudSystem,
  type MeshCloudSystemContext,
} from '../../rendering/clouds/MeshCloudSystem';
import type { SceneContext } from '../../rendering/SceneSetup';
import { applyWorldLightingFromElevation } from '../../rendering/sky/lightingCurves';
import { initSkySystem } from '../../rendering/sky/SkySystem';
import { applySunPositionFromCyclePhase } from '../../rendering/sky/sunCycle';
import { currentSunElevationDeg, sunDirectionFromSpherical } from '../../rendering/sunSpherical';
import {
  buildMapTerrain,
  disposeMapTerrain,
  type MapTerrainContext,
  setTerrainBiomeDebugVisible,
} from '../../world/MapTerrainBuilder';
import { createSnowSystem } from '../../world/snow/snowSystem';
import { createEditorPlaceMode } from '../place/EditorPlaceMode';
import { createEntityHeightEditor } from '../place/entityHeight';
import { bindActivePlaceOptionsModel, createPlaceOptionsModel } from '../place/placeOptions';
import { createEditorGridHistory } from '../session/editorGridHistory';
import { createEditorMapReload, type EditorMapMetaState } from '../session/editorMapReload';
import { createEditorSessionChrome } from '../session/editorSessionChrome';
import { createPaintBiomeTool } from '../tools/PaintBiomeTool';
import { applyPropBiomeFill, countPropsOnBiome } from '../tools/PropBiomeFill';
import { createPropBrushTool } from '../tools/PropBrushTool';
import { createSculptTool, type SculptFlushQuality } from '../tools/SculptTool';
import { createCloudDesignerDebugOverlay } from '../ui/cloudDesignerDebugOverlay';
import {
  bindActiveEditorAssetThumbnails,
  createEditorAssetThumbnailService,
  disposeAssetThumbnails,
} from '../ui/EditorAssetThumbnails';
import { initEditorBiomeLegend } from '../ui/EditorBiomeLegend';
import { createEditorCloudsPanel } from '../ui/EditorCloudsPanel';
import { bindActiveEditorDialog, createEditorDialogService } from '../ui/editorDialog';
import {
  bindActiveEditorToast,
  createEditorToastService,
  disposeEditorToast,
  setEditorToastParent,
} from '../ui/editorToast';
import type { EditorShellContext } from '../ui/shell/EditorShell';
import { createEditorBrushPreview } from './EditorBrushPreview';
import { initEditorCamera } from './EditorCamera';
import { EditorEntityStore } from './EditorEntityStore';
import type { EditorSnapshot } from './EditorHistory';
import { initEditorInput } from './EditorInput';
import { createEditorPointerRouter } from './EditorPointerRouter';
import { createEditorPropMixModel } from './EditorPropMixModel';
import { createEditorRenderLoop } from './EditorRenderLoop';
import { createEditorTerrainShape } from './EditorTerrainShape';
import { createEditorToolCoordinator } from './EditorToolCoordinator';
import { bindEditorViewport } from './EditorViewportFit';
import { createEditorWorkspaceStore } from './EditorWorkspaceStore';
import { createEditorAgxPresent } from './editorAgxPresent';
import { applyEditorPreethamSky } from './editorPreethamSky';

/** The snow re-bakes once height edits have paused this long (ms): a bake of the whole map takes a few hundred ms. */
const SNOW_REBAKE_DELAY_MS = 400;

export interface EditorSession {
  run: () => Promise<void>;
  dispose: () => void;
  hasUnsavedChanges: () => boolean;
}

export interface EditorSessionDeps {
  canvas: HTMLCanvasElement;
  shell: EditorShellContext;
  setup: SceneContext;
  textures: Awaited<ReturnType<typeof import('../../world/terrain').loadTerrainTextures>>;
  assets: AssetRegistry;
  loadingEl: HTMLElement | null;
}

export function createEditorSession(deps: EditorSessionDeps): EditorSession {
  const { canvas, shell, setup, textures, assets, loadingEl } = deps;
  const { renderer, scene, sun, ambientLight } = setup;

  const sky = initSkySystem(scene, null);
  sky.setAuroraTuning({ enabled: false });
  sky.setNightHdriWeight(0);
  sun.intensity = 1.1;
  sun.castShadow = false;

  const toast = createEditorToastService();
  const dialog = createEditorDialogService();
  const thumbnailService = createEditorAssetThumbnailService();
  const unbindToast = bindActiveEditorToast(toast);
  const unbindDialog = bindActiveEditorDialog(dialog);
  const unbindThumbnails = bindActiveEditorAssetThumbnails(thumbnailService);

  const store = createEditorWorkspaceStore();
  const unbindPlaceOptions = bindActivePlaceOptionsModel(createPlaceOptionsModel());
  const mix = createEditorPropMixModel();
  const unsubLayout = store.subscribe((state) => shell.syncLayout(state));

  setEditorToastParent(shell.slots.overlays);
  toast.setParent(shell.slots.overlays);
  const biomeLegend = initEditorBiomeLegend(shell.slots.overlays);

  sun.target.position.set(0, 0, 0);

  const mapMeta: EditorMapMetaState = {
    id: 'new-map',
    persisted: false,
    grass: undefined,
    heightMode: 'shaped',
    terrainAuxMeta: defaultTerrainAuxMeta(),
  };
  let brushRadius = 12;

  const grids = createEmptyMapGrids();
  const sculptBase = new Float32Array(grids.height);
  const entityStore = new EditorEntityStore();

  const terrain: MapTerrainContext = buildMapTerrain(scene, textures, sun, grids, {
    receiveShadow: false,
    castShadow: false,
    vertexDisplacement: true,
    simpleShading: true,
    editorWaterPreview: true,
    renderer,
  });

  const editorCam = initEditorCamera(canvas);
  const unbindViewport = bindEditorViewport(canvas, renderer, editorCam.camera);

  // The game's snow, without tracks: it lies where the heights say, so every height write (sculpt, shape, map height,
  // undo, map load) re-bakes it once the edits pause.
  const snow = createSnowSystem({ scene, renderer, sun, terrain, basic: true });
  let snowRebakeTimer = 0;
  const applyHeightsToMesh = terrain.applyHeightsToMesh;
  terrain.applyHeightsToMesh = (region) => {
    applyHeightsToMesh(region);
    window.clearTimeout(snowRebakeTimer);
    snowRebakeTimer = window.setTimeout(snow.rebake, SNOW_REBAKE_DELAY_MS);
  };
  setValleyFogEditorPreview(false);

  const editorPlayerLight = new PointLight(0xffffff, 0, 6);
  scene.add(editorPlayerLight);

  const pointerRouter = createEditorPointerRouter();
  const input = initEditorInput(canvas, editorCam.camera, terrain.getWorldY, {
    isCameraNavigate: editorCam.isSpaceHeld,
    pointerRouter,
  });
  const brushPreview = createEditorBrushPreview(scene, terrain.getWorldY);

  let placeMode!: ReturnType<typeof createEditorPlaceMode>;
  let chrome!: ReturnType<typeof createEditorSessionChrome>;

  const applyTerrainHeights = (region?: GridDirtyRegion) => {
    terrain.applyHeightsToMesh(region);
    placeMode?.preview.refreshSurfaceHeights(region);
  };

  let gridHistory!: ReturnType<typeof createEditorGridHistory>;

  const shapeCtrl = createEditorTerrainShape({
    grids: terrain.grids,
    sculptBase,
    getMapId: () => mapMeta.id,
    applyHeights: applyTerrainHeights,
    bumpGridEpoch: () => gridHistory.bumpGridEpoch(),
  });

  let cloudsEpoch = 0;
  gridHistory = createEditorGridHistory({
    terrain,
    sculptBase,
    shapeCtrl,
    entityStore,
    getPlaceMode: () => placeMode,
    getSculptProps: () => chrome?.sculptProps,
    getCloudsEpoch: () => cloudsEpoch,
  });

  const { history, dirtyTracker } = gridHistory;

  const mapHeightM = () => scanHeightPeak(terrain.grids.height) * WORLD.HEIGHT_SCALE;

  let mapHeightGesture: { before: EditorSnapshot; sourcePeak: number } | null = null;
  let mapHeightRaf = 0;
  let mapHeightPendingM: number | null = null;

  const applyMapHeightFromGesture = (meters: number) => {
    if (!mapHeightGesture) return;
    scaleHeightFromSource(
      terrain.grids.height,
      sculptBase,
      mapHeightGesture.before.height,
      meters / WORLD.HEIGHT_SCALE,
      mapHeightGesture.sourcePeak,
    );
    applyTerrainHeights();
  };

  const beginMapHeightGesture = () => {
    if (mapHeightGesture) return;
    const before = history.beginGesture();
    mapHeightGesture = {
      before,
      sourcePeak: scanHeightPeak(before.height),
    };
  };

  const previewMapHeight = (meters: number) => {
    beginMapHeightGesture();
    mapHeightPendingM = meters;
    if (mapHeightRaf) return;
    mapHeightRaf = requestAnimationFrame(() => {
      mapHeightRaf = 0;
      if (mapHeightPendingM === null) return;
      applyMapHeightFromGesture(mapHeightPendingM);
    });
  };

  const commitMapHeight = (meters: number) => {
    if (mapHeightRaf) {
      cancelAnimationFrame(mapHeightRaf);
      mapHeightRaf = 0;
    }
    beginMapHeightGesture();
    applyMapHeightFromGesture(meters);
    mapHeightPendingM = null;
    const gesture = mapHeightGesture;
    mapHeightGesture = null;
    if (!gesture) return;
    const startM = Math.round(gesture.sourcePeak * WORLD.HEIGHT_SCALE);
    if (Math.round(meters) === startM) return;
    gridHistory.bumpGridEpoch();
    history.commitGesture(gesture.before);
    gridHistory.adoptLiveCache();
    syncChrome();
    chrome?.syncMapHeight();
  };

  const syncChrome = () => {
    store.patch({
      mapId: mapMeta.id,
      mapPersisted: mapMeta.persisted,
      dirty: dirtyTracker.isDirty(),
      canUndo: history.canUndo(),
      canRedo: history.canRedo(),
      entityCount: entityStore.size,
    });
    chrome?.refreshFillEstimate();
    chrome?.heightProps.refresh();
  };

  let sunPhase = 0.5;
  const editorSunDir = new Vector3();
  const EDITOR_SUN_DISTANCE = 120;
  const agx = createEditorAgxPresent(renderer, scene, editorCam.camera);

  const applyEditorDayCycle = (
    phase: number,
  ): ReturnType<typeof applyWorldLightingFromElevation> => {
    const pos = applySunPositionFromCyclePhase(phase);
    sunDirectionFromSpherical(pos.elevationDeg, pos.azimuthDeg, editorSunDir);
    sun.position.copy(editorSunDir).multiplyScalar(EDITOR_SUN_DISTANCE);
    const lighting = applyWorldLightingFromElevation(pos.elevationDeg, sun, ambientLight, sky);
    applyEditorPreethamSky(sky, pos.elevationDeg);
    agx.setExposure(lighting.globalExposure);
    return lighting;
  };
  applyEditorDayCycle(sunPhase);
  let animateClouds = false;
  let windTime = 0;
  const debugViews = { coverage: false, clusters: false, fade: false };
  const debugOverlay = createCloudDesignerDebugOverlay(scene);

  const cloudSystem: MeshCloudSystemContext | null = initMeshCloudSystem(scene, sun, {
    buildField: () => {
      applyMapCumulusDeck(mapMeta.clouds);
      return buildCumulusDeckField();
    },
    windElapsed: () => (animateClouds ? windTime : 0),
  });
  cloudSystem?.bindTerrainHeight({
    heightMap: terrain.heightMap,
    worldSize: WORLD.SIZE,
    heightScale: WORLD.HEIGHT_SCALE,
    getWorldY: terrain.getWorldY,
  });

  const applyCloudFieldVisibility = (): void => {
    if (!cloudSystem || store.get().cloudsVisible) return;
    cloudSystem.root.visible = false;
  };

  const rebuildCloudField = (): void => {
    applyMapCumulusDeck(mapMeta.clouds);
    cloudSystem?.rebuild();
    applyCloudFieldVisibility();
    debugOverlay.sync(debugViews, readDesignerPreviewDebug());
  };

  const editCloudDeck = (partial: Partial<import('../../map/MapTypes').MapCumulusDeck>): void => {
    const current = mapMeta.clouds ?? defaultMapCumulusDeck();
    const next = { ...current, ...partial };
    if (next.deckMinY > next.deckMaxY) {
      if (partial.deckMinY !== undefined) next.deckMaxY = next.deckMinY;
      else next.deckMinY = next.deckMaxY;
    }
    next.edgeFadeM = Math.min(Math.max(0, next.edgeFadeM), next.spread * 0.5);
    mapMeta.clouds = next;
    cloudsEpoch += 1;
    rebuildCloudField();
    cloudsPanel.sync();
    syncChrome();
  };

  const cloudsPanel = createEditorCloudsPanel(shell.slots.propertiesBody, store, {
    getDeck: () => mapMeta.clouds ?? defaultMapCumulusDeck(),
    onDeckChange: editCloudDeck,
    getAnimate: () => animateClouds,
    onAnimate: (animate) => {
      animateClouds = animate;
      if (!animate) windTime = 0;
    },
    getDebugViews: () => debugViews,
    onDebugViewsChange: (views) => {
      debugViews.coverage = views.coverage;
      debugViews.clusters = views.clusters;
      debugViews.fade = views.fade;
      setCloudLifeDebug(views.fade);
      debugOverlay.sync(debugViews, readDesignerPreviewDebug());
    },
  });

  const reloadMap = createEditorMapReload({
    terrain,
    sculptBase,
    shapeCtrl,
    getPlaceMode: () => placeMode,
    history,
    dirtyTracker,
    store,
    mapMeta,
    bumpGridEpoch: gridHistory.bumpGridEpoch,
    resetSnapshotCache: gridHistory.resetSnapshotCache,
    prewarmCache: gridHistory.prewarmCache,
    syncChrome,
    syncTerrainShape: () => {
      chrome?.syncTerrainShape();
      chrome?.syncMapHeight();
    },
    syncBiomePaintRules: (rules) => chrome?.syncBiomePaintRules(rules),
    onCloudDeckLoaded: () => {
      rebuildCloudField();
      cloudsPanel.sync();
    },
  });

  const flushSculpt = (region: GridDirtyRegion | undefined, quality: SculptFlushQuality) => {
    if (quality === 'soften') {
      shapeCtrl.bakeSoften(region);
      return;
    }
    gridHistory.bumpGridEpoch();
    applyTerrainHeights(region);
  };

  const sculpt = createSculptTool({
    grids: terrain.grids,
    sculptBase,
    input,
    onFlush: flushSculpt,
    worldSize: WORLD.SIZE,
    sampleRidge: (x, z) => shapeCtrl.sampleRidge(x, z),
  });

  const paint = createPaintBiomeTool(
    terrain.grids,
    input,
    (opts) => {
      gridHistory.bumpGridEpoch();
      terrain.uploadBiomeMap(opts);
    },
    WORLD.SIZE,
  );

  const unsubHistory = history.subscribe(syncChrome);
  const unbindHistoryKeys = history.bindKeyboard();

  const heightEditor = createEntityHeightEditor({
    store: entityStore,
    history,
    redraw: (uids) => {
      for (const uid of uids) placeMode.preview.applyEntityTransform(uid);
      placeMode.gizmo.update();
    },
    onCommitted: syncChrome,
  });

  placeMode = createEditorPlaceMode(
    scene,
    assets,
    terrain,
    entityStore,
    editorCam.camera,
    canvas,
    editorCam.isSpaceHeld,
    pointerRouter,
    (uids) => {
      heightEditor.setSelection(uids);
      placeMode.gizmo.setSelectedUids(uids);
      store.patch({ selectionCount: uids.length });
      chrome?.heightProps.refresh();
    },
    history,
  );

  const propBrush = createPropBrushTool(
    entityStore,
    input,
    {
      getMixIds: () => mix.getIds(),
      getMixWeights: () => mix.getWeights(),
      getGrids: () => terrain.grids,
      worldSize: WORLD.SIZE,
      getWaterHeightNorm: () => resolveMapWaterHeightNorm(mapMeta.water),
    },
    {
      onEntitiesAdded: (uids) => {
        placeMode.preview.addEntities(uids, { withHighlights: false });
        store.patch({ entityCount: entityStore.size });
      },
      onEntitiesRemoved: (uids) => {
        placeMode.preview.removeEntities(uids);
        store.patch({ entityCount: entityStore.size });
      },
    },
  );

  const setBrushRadius = (radius: number) => {
    brushRadius = radius;
    sculpt.setOptions({ radius });
    paint.setOptions({ radius });
    propBrush.setOptions({ radius });
  };

  const coordinator = createEditorToolCoordinator({
    store,
    history,
    input,
    sculpt,
    paint,
    propBrush,
    placeMode,
    brushPreview,
    onChromeChange: syncChrome,
    onStrokeCommitted: (region) => {
      gridHistory.adoptLiveCache(region);
      chrome?.syncMapHeight();
    },
  });

  chrome = createEditorSessionChrome({
    shell,
    store,
    assets,
    mix,
    services: { toast, dialog, thumbnails: thumbnailService },
    mapDocumentHandlers: {
      getGrids: () => terrain.grids,
      getMapMeta: () => ({ id: mapMeta.id, persisted: mapMeta.persisted }),
      getHeightBase: () => sculptBase,
      getTerrainShape: () => shapeCtrl.getShape(),
      getBiomePaintRules: () => chrome.getBiomePaintRules(),
      onMapLoaded: (map, loadedGrids, persisted = false) => reloadMap(loadedGrids, map, persisted),
      onMapSaved: (map) => {
        mapMeta.id = map.id;
        mapMeta.persisted = true;
        dirtyTracker.markClean();
        syncChrome();
      },
      serializeEntities: () => entityStore.serialize(),
      getGrass: () => mapMeta.grass,
      getHeightMode: () => mapMeta.heightMode,
      getWater: () => mapMeta.water,
      getClouds: () => mapMeta.clouds ?? defaultMapCumulusDeck(),
      getTerrainAuxMeta: () => mapMeta.terrainAuxMeta,
      isDirty: () => dirtyTracker.isDirty(),
    },
    documentBarHandlers: {
      onUndo: () => {
        history.undo();
        syncChrome();
      },
      onRedo: () => {
        history.redo();
        syncChrome();
      },
      onFogPreviewChange: (enabled) => setValleyFogEditorPreview(enabled),
      onBiomeVisChange: (enabled) => {
        setTerrainBiomeDebugVisible(terrain, enabled);
        biomeLegend.setVisible(enabled);
      },
      onCloudsVisibleChange: (visible) => {
        if (!cloudSystem) return;
        cloudSystem.root.visible = visible;
      },
      getDayPhase: () => sunPhase,
      onDayPhase: (phase) => {
        sunPhase = phase;
        applyEditorDayCycle(phase);
      },
    },
    toolRailHandlers: {
      onToolChange: coordinator.setTool,
    },
    propertiesTabsHandlers: {
      onPlaceSubModeChange: coordinator.setPlaceSubMode,
      onPaintSubModeChange: coordinator.setPaintSubMode,
    },
    biomeHandlers: {
      onBiomeChange: (biome) => paint.setOptions({ biome }),
    },
    sculptHandlers: {
      getBrushRadius: () => brushRadius,
      getSculptStrength: () => sculpt.getOptions().strength,
      getSoften: () => sculpt.getOptions().soften,
      getRidge: () => sculpt.getOptions().ridge,
      getMapHeightM: () => mapHeightM(),
      onMapHeightInput: previewMapHeight,
      onMapHeightChange: commitMapHeight,
      onBrushRadius: setBrushRadius,
      onSculptStrength: (strength) => sculpt.setOptions({ strength }),
      onSofteningChange: (soften) => sculpt.setOptions({ soften }),
      onRidgeChange: (ridge) => sculpt.setOptions({ ridge }),
      getTerrainShape: () => shapeCtrl.getShape(),
      onTerrainShapeChange: (shape) => {
        shapeCtrl.setShape(shape);
        syncChrome();
      },
    },
    paintHandlers: {
      getBrushRadius: () => brushRadius,
      getBrushHardness: () => paint.getOptions().hardness,
      onBrushRadius: setBrushRadius,
      onBrushHardness: (hardness) => paint.setOptions({ hardness }),
      onApplyBiomeRules: (rules) => {
        const before = history.beginGesture();
        applyBiomeRules(terrain.grids, rules, WORLD.SIZE);
        mapMeta.biomePaintRules = rules;
        gridHistory.bumpGridEpoch();
        terrain.uploadBiomeMap({ blurRadiusCells: defaultBiomeBlurRadiusCells() });
        history.commitGesture(before);
        syncChrome();
      },
    },
    heightHandlers: heightEditor,
    placeHandlers: {
      getBrushRadius: () => brushRadius,
      onBrushRadius: setBrushRadius,
      onBrushDensity: (density) => propBrush.setOptions({ density }),
      onBrushSpacing: (spacing) => propBrush.setOptions({ spacing }),
      onBrushBiome: (biome) => propBrush.setOptions({ biome }),
      onBrushSizeBias: (sizeBias01) => propBrush.setOptions({ sizeBias01 }),
      getFillEstimateContext: () => ({
        grids: terrain.grids,
        entityCount: entityStore.size,
        worldSize: WORLD.SIZE,
        countPropsOnBiome: (biome) => countPropsOnBiome(entityStore, terrain.grids, biome),
        waterHeightNorm: resolveMapWaterHeightNorm(mapMeta.water),
      }),
      onApplyBiomeFill: ({
        biome,
        mix: mixIds,
        weights,
        density01,
        spacing,
        sizeBias01,
        replaceExisting,
      }) => {
        if (mixIds.length === 0) {
          toast.show('Shift+click props to build a mix before applying fill.', 'error');
          return;
        }
        const hasWeight = mixIds.some((id) => (weights[id] ?? 1) > 0);
        if (!hasWeight) {
          toast.show('Give at least one mix item a weight above 0.', 'error');
          return;
        }
        const before = history.beginGesture();
        const result = applyPropBiomeFill({
          store: entityStore,
          grids: terrain.grids,
          worldSize: WORLD.SIZE,
          biome,
          mix: mixIds,
          weights,
          density01,
          spacing,
          sizeBias01,
          replaceExisting,
          waterHeightNorm: resolveMapWaterHeightNorm(mapMeta.water),
        });
        if (result.removedUids.length > 0) {
          placeMode.preview.removeEntities(result.removedUids);
        }
        if (result.addedUids.length > 0) {
          placeMode.preview.addEntities(result.addedUids, { withHighlights: false });
        }
        history.commitGesture(before);
        const capNote = result.saveCapped ? ` (save cap ${MAX_MAP_ENTITIES})` : '';
        const action = replaceExisting
          ? `Fill: removed ${result.removedUids.length}, placed ${result.addedUids.length}`
          : `Fill: placed ${result.addedUids.length}`;
        toast.show(`${action}${capNote}.`, result.saveCapped ? 'error' : 'success');
        syncChrome();
      },
    },
  });

  const unbindSaveKey = chrome.mapDocument.bindKeyboardSave();

  paint.setOptions({ biome: BiomeId.Forest });
  sculpt.setOptions({ strength: 0.04, soften: false, ridge: false });
  setBrushRadius(brushRadius);
  coordinator.syncPlaceInteractions();
  chrome.syncBiomePaintRules(inferBiomePaintRulesFromGrids(terrain.grids, WORLD.SIZE));
  dirtyTracker.markClean();
  syncChrome();

  const loop = createEditorRenderLoop({
    setup,
    editorCam,
    terrain,
    editorPlayerLight,
    present: () => agx.render(),
    tick: (dt) => {
      coordinator.tick(dt);
      if (animateClouds) windTime += dt;
      const lighting = applyEditorDayCycle(sunPhase);
      const elevationDeg = currentSunElevationDeg();
      const deck = mapMeta.clouds ?? defaultMapCumulusDeck();
      cloudSystem?.setPreviewDeckMotion({
        windSpeed: deck.windSpeed,
        edgeFadeM: deck.edgeFadeM,
      });
      cloudSystem?.update({
        camera: editorCam.camera,
        sun,
        elapsed: windTime,
        elevationDeg,
        daylightFactor: lighting.daylightFactor,
        hdriWeight: 0,
        atmosphereBlendT: lighting.atmosphereBlendT,
      });
      applyCloudFieldVisibility();
      sky.update(sun, editorCam.camera, windTime);
      snow.update(dt, editorCam.controls.target);
    },
  });

  let disposed = false;

  return {
    run: async () => {
      try {
        await renderer.compileAsync(scene, editorCam.camera);
        if (disposed) return;
        // Upload height/biome DataTextures and compile copyTextureToTexture so
        // the first sculpt dab does not hitch on a full-grid GPU upload.
        renderer.render(scene, editorCam.camera);
        if (disposed) return;
        agx.render();
        if (disposed) return;
        gridHistory.prewarmCache();
        const blitWarm = Math.min(127, terrain.grids.size - 1);
        terrain.applyHeightsToMesh({
          iMin: 0,
          iMax: blitWarm,
          jMin: 0,
          jMax: blitWarm,
        });
        if (loadingEl) loadingEl.classList.add('hidden');
        loop.run();
      } catch (err) {
        if (disposed) return;
        console.error('Editor shader warmup failed', err);
        if (loadingEl) {
          loadingEl.textContent = 'Editor failed to start — see console.';
          loadingEl.classList.remove('hidden');
        }
        throw err;
      }
    },
    hasUnsavedChanges: () => dirtyTracker.isDirty(),
    dispose: () => {
      if (disposed) return;
      disposed = true;
      if (mapHeightRaf) cancelAnimationFrame(mapHeightRaf);
      loop.dispose();
      unbindPlaceOptions();
      unbindToast();
      unbindDialog();
      unbindThumbnails();
      unbindViewport();
      unsubLayout();
      unsubHistory();
      unbindHistoryKeys();
      unbindSaveKey();
      history.dispose();
      placeMode.dispose();
      chrome.dispose();
      biomeLegend.dispose();
      toast.dispose();
      thumbnailService.dispose();
      disposeEditorToast();
      disposeAssetThumbnails();
      cloudsPanel.dispose();
      debugOverlay.dispose();
      cloudSystem?.dispose();
      sky.dispose();
      agx.dispose();
      brushPreview.dispose();
      input.dispose();
      editorCam.dispose();
      scene.remove(editorPlayerLight);
      window.clearTimeout(snowRebakeTimer);
      snow.dispose();
      disposeMapTerrain(terrain);
      textures.dispose();
      shell.dispose();
    },
  };
}
