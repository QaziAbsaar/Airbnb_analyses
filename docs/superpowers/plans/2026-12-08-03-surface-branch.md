# Phase 3 — Surface / Damage Branch + Full Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (chosen: native). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Detect visible damage (stains, cracks, tears…) between aligned BEFORE/AFTER keyframes, classify it, and chain
Phases 1–3 into one `roomcheck inspect` command that turns two videos + reference photos into `findings.json`.

**Architecture:** A `ChangeModel` (injected) turns an aligned image pair into a patch-grid change map in [0, 1]. `PixelChange`
(Lab difference, no ML) is the always-available baseline, and `DinoChange` (DINOv2 patch-token cosine distance, lazy torch) is
the main model. Thresholded connected components become regions. Regions already explained by object findings are dropped. The remaining
regions are classified by an injected `DamageClassifier`; without one they are reported as `damage_type="unknown"`, never dropped.
`inspect_views` runs align → objects → surface for every view, and the `compare` CLI reuses it.

**Tech Stack:** numpy, opencv, scipy; optional ML: torch, timm.

**Spec:** report v2 §8.2, §8.4, §8.5, §9, §10. Roadmap Phase 3.

## Global Constraints

- Damage types are exactly `stain, crack_broken, tear, hole_dent, burn, wall_mark`. The classifier may also output `benign`, which is never reported.
  Without a classifier, the type is `unknown`.
- Damage severity (§8.5): `wall_mark` → low; `stain` → medium; `tear, hole_dent, burn` → medium, or high if the region covers ≥ `DAMAGE_LARGE_FRAC`
  (0.02) of the image; `crack_broken` → high; `unknown` → medium.
- Damage finding: `type=DAMAGE`, `label=damage_type`, `box_before` = the region in BEFORE coords, `box_after` = the region mapped back with `inv(H)`.
- New config: `CHANGE_THR = 0.35`, `MIN_REGION_FRAC = 0.001`, `MAX_CHANGED_FRAC = 0.25`, `COVERAGE_ERODE_PX = 3`,
  `EXPLAINED_IOU = 0.3`, `DAMAGE_LARGE_FRAC = 0.02`, `PIXEL_PATCH = 16`, `PIXEL_SCALE = 40.0` (Lab units for change = 1).
- Unit tests use `PixelChange` and fake classifiers only.

## Review Focus

1. **Global lighting change** between visits → no damage regions. → `test_lighting_change_no_damage` (Task 5)
2. **Alignment border artefacts** at the coverage edge → no regions (coverage eroded). → `test_coverage_edge_no_regions` (Task 1)
3. **A removed/moved object also shows as a change region** → only the object finding, not a duplicate damage. → `test_missing_object_not_double_reported` (Task 5)
4. **Bad alignment that slipped through** (> 25% of the view changed) → one `not_verifiable` "surface" finding, not a huge damage box. → `test_massive_change_not_verifiable` (Task 2)
5. **No damage classifier trained yet** → changes reported as `unknown` with medium severity. → `test_unknown_without_classifier` (Task 2)

---

### Task 1: Change models, change map, regions

**Files:** Create `vision/roomcheck/surface.py`, `vision/tests/test_surface.py`; Modify `config.py`, `pyproject.toml` (`ml` += `timm`).

**Interfaces — Produces:**
- `ChangeModel` Protocol: `__call__(before, after) -> np.ndarray[gh, gw]` float in [0, 1].
- `PixelChange()`: the per-pixel Lab Euclidean distance, block-averaged over `PIXEL_PATCH`, divided by `PIXEL_SCALE` and clipped to 1.
- `DinoChange(model="dinov2_vits14")`: lazy. Resizes so each side is a multiple of 14, and returns `1 - cos` of the patch tokens.
- `change_map(before, after_warped, coverage, model) -> np.ndarray[H, W]`: the grid is upsampled (linear) to image size, with zeros outside
  the coverage mask eroded by `COVERAGE_ERODE_PX`.
- `@dataclass Region: box: BBox; score: float; area_frac: float`.
- `change_regions(cmap) -> list[Region]`: `cmap > CHANGE_THR`, morphological close (5 px), then `connectedComponentsWithStats`. Components below
  `MIN_REGION_FRAC` are dropped. `score` is the mean cmap value inside the component.

- [ ] Tests: identical images → `cmap.max() < CHANGE_THR`, no regions; a 60×60 pasted dark square → exactly 1 region whose box is within 16 px of
  the square; the same square outside coverage → no regions; a 5×5 change → no region; `test_coverage_edge_no_regions`
  (`align()` of a crop pair, then change_map, gives no regions). Commit `feat(vision): change map and change regions`.

### Task 2: Damage classification + severity

**Files:** Create `vision/roomcheck/damage.py`, `vision/tests/test_damage.py`; Modify `scoring.py`, `config.py`.

**Interfaces — Produces:**
- `scoring.damage_severity(damage_type: str, area_frac: float) -> Severity` (the rule above).
- `DamageClassifier` Protocol: `__call__(crop) -> tuple[str, float]`. `TimmDamageClassifier(weights: str, classes: list[str])`: lazy timm
  `efficientnet_b0`, softmax.
- `damage_findings(view_id, after_warped, regions, H, classifier | None) -> list[Finding]`:
  if the summed `area_frac` > `MAX_CHANGED_FRAC`, return one `Finding(view_id, NOT_VERIFIABLE, "surface", 1.0)`.
  Otherwise, per region: crop `after_warped` at the box (Phase 2 `crop_box`), classify, skip `benign`, set confidence = `prob × min(1, score / CHANGE_THR)`
  capped at 1 (or `score` alone if there is no classifier), and set `box_after = project_box(box, inv(H))`.

- [ ] Tests: the severity table; `test_unknown_without_classifier`; a fake classifier returns `benign` → no finding, `stain` 0.9 → `stain`,
  medium; `test_massive_change_not_verifiable`; `box_after` with an H translating +50 → shifted by -50.
  Commit `feat(vision): damage findings and severity`.

### Task 3: Drop regions explained by object findings

**Files:** Modify `surface.py`, test in `test_surface.py`.

**Interfaces — Produces:** `drop_explained(regions, findings, H) -> list[Region]`. A region is explained if its box has
`iou` ≥ `EXPLAINED_IOU`, or is ≥ 50% contained, with a finding's `box_before`, or with its `box_after` projected by `H`, for findings of type
missing / moved / new_item / not_verifiable.

- [ ] Tests: a region over a missing object's box → dropped; a region over a moved object's new spot (via `box_after`+H) → dropped;
  an unrelated region → kept. Commit `feat(vision): ignore change regions explained by object findings`.

### Task 4: Synthetic training pairs

**Files:** Create `vision/roomcheck/synth.py`, `vision/tests/test_synth.py`, `scripts/synth_pairs.py`.

**Interfaces — Produces:** `remove_object(img, box) -> np.ndarray` (`cv2.inpaint` TELEA on the box mask, dilated 5 px);
`move_object(img, box, dx, dy) -> tuple[np.ndarray, BBox]` (removes, then pastes the crop at the offset, clipped to the image);
`add_stain(img, center, radius, rng) -> tuple[np.ndarray, BBox]` (an irregular blob of random brown/dark tint, alpha 0.4–0.7, feathered).
`scripts/synth_pairs.py --images DIR --labels DIR --out DIR --n N` writes `pair_XXXX_before.jpg`, `pair_XXXX_after.jpg` and `pair_XXXX.json`
(`{findings:[{type,label,box_before,box_after,damage_type}]}`, the Phase 7 label format).

- [ ] Tests: remove → pixels inside the box change and pixels well outside are unchanged; move → the returned box is offset and its content matches the
  source crop; stain → change only inside the returned box, the box lies inside the image, deterministic for a fixed rng. Commit
  `feat: synthetic training pair generator`.

### Task 5: Pipeline + `inspect` CLI

**Files:** Create `vision/roomcheck/pipeline.py`, `vision/tests/test_pipeline.py`; Modify `cli.py` (the `compare` CLI uses `inspect_views`;
add `inspect`); Create `scripts/train_damage.py`.

**Interfaces — Produces:**
- `@dataclass InspectionResult: findings: list[Finding]; alignments: dict[str, Alignment]; missing_views: list[str]`.
- `inspect_views(before: dict[str, img], after: dict[str, img], detector, change_model, damage_clf=None, embedder=None) -> InspectionResult`.
  For each BEFORE view: if there is no AFTER view, its objects are `not_verifiable` and it is added to `missing_views`. Otherwise run align → detect (+embed) →
  `compare_objects`; if the alignment is ok, run `change_map` → `change_regions` → `drop_explained` → `damage_findings`.
- `run_inspection(before_video, after_video, refs, **models) -> InspectionResult`: `select_keyframes` on both videos, then `inspect_views` on the found views.
  `missing_views` = the union of views missing in either video.
- CLI `inspect --before-video --after-video --refs DIR --weights PT [--open-vocab] [--embed] [--change pixel|dino] [--damage-weights PT]
  --out DIR` writes `before/<view>.jpg`, `after/<view>.jpg` and `findings.json` (`{"missing_views": [...], "findings": [...]}`). It exits 2 if any
  view is missing, else 0.
- `scripts/train_damage.py --data DIR (ImageFolder) --epochs 30`: timm efficientnet_b0 fine-tune that saves `damage.pt` and `classes.json`.

- [ ] Tests (fake detector, PixelChange): `test_stain_reported_as_damage`; `test_missing_object_not_double_reported`;
  `test_lighting_change_no_damage`; a view only in BEFORE → `missing_views`; CLI `inspect` end-to-end on synthetic videos with
  a monkeypatched detector → `findings.json` has a damage finding; the existing compare CLI tests still pass. Commit `feat(vision): full inspection pipeline and inspect CLI`.
