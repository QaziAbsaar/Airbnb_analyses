# Phase 2 — Object Branch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (chosen: native) to implement this plan
> task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Given before/after keyframes of a view and their alignment, detect room objects and report each one as
`unchanged / moved / missing / new_item / not_verifiable` with a confidence score and severity.

**Architecture:** The detector and the embedder are injected (`Detector`, `Embedder` protocols), so all logic is unit-tested
with fakes. The real `YoloDetector` (Ultralytics YOLO11) and `DinoEmbedder` (DINOv2 ViT-S/14) import their heavy deps lazily
and come from the optional extra `ml`. Pairing uses the Hungarian algorithm (SciPy) on a cost of position + appearance.

**Tech Stack:** numpy, opencv, scipy; optional: ultralytics, torch.

**Spec:** `FYP_Project_Progress_and_Improvement_Report_v2_Hybrid.pdf` §8.3, §8.5, §9. Roadmap: `2026-12-08-00-roadmap.md`
(Phase 2, shared types, global constraints).

## Global Constraints

- Shared types exactly as in the roadmap. `Finding.box_before` is in BEFORE coords; `box_after` in the AFTER keyframe's own coords.
- New config values: `OBJECT_CLASSES` (the 23 §9 classes, snake_case), `VALUE_TIER` (class → `"low"|"high"`; high = tv, kettle,
  hair_dryer, minibar, safe, telephone, wall_art, bedside_lamp, mirror, chair, desk), `DET_SCORE_MIN = 0.35`,
  `DET_SCORE_KEEP = 0.15`, `MOVE_FRAC = 0.05`, `MAX_MOVE_FRAC = 0.5`, `W_POS = 0.5`, `W_EMB = 0.5`, `MATCH_COST_MAX = 0.8`,
  `COVER_MIN = 0.9`.
- Severity (§8.5): moved → low; new_item → low; missing + tier low → medium; missing + tier high → high;
  unchanged / not_verifiable → None. Labels not in `VALUE_TIER` count as tier low.
- Unit tests never import torch/ultralytics; tests for real models use `pytest.importorskip`.

## Review Focus

1. **Alignment failed** (`align.ok == False`): every before-object is `not_verifiable`. Never `missing`. → `test_failed_alignment_all_not_verifiable` (Task 3)
2. **Two identical items** (two pillows, two lamps): pairing must not invent moved/missing items. → `test_identical_twins_not_swapped` (Task 3)
3. **Detector flicker** (score 0.5 before, 0.2 after at the same place): this is `unchanged`, not missing. Before uses `DET_SCORE_MIN`, after keeps down to `DET_SCORE_KEEP`. → `test_low_score_after_still_matches` (Task 3)
4. **Object partly out of the after view** (box under 90% covered): `not_verifiable`. → `test_partly_uncovered_is_not_verifiable` (Task 3)
5. **Unknown label from the open-vocabulary detector:** no crash; severity uses tier low. → `test_unknown_label_severity` (Task 2)

---

### Task 1: Config + geometry helpers

**Files:** Modify `vision/roomcheck/config.py`, `vision/pyproject.toml` (add core dep `scipy`; extra `ml = ["ultralytics", "torch", "torchvision"]`).
Create `vision/roomcheck/geometry.py`, `vision/tests/test_geometry.py`.

**Interfaces — Produces:** `iou(a: BBox, b: BBox) -> float`; `center(b: BBox) -> tuple[float, float]`;
`project_box(b: BBox, H: np.ndarray) -> BBox` (the axis-aligned box around the 4 projected corners);
`coverage_frac(b: BBox, coverage: np.ndarray) -> float` (the fraction of the box's pixels that are True; the box is clipped to the image; 0.0 if the box is fully outside).

- [ ] Tests: `iou` of identical = 1, disjoint = 0, half-overlap = 1/3; `project_box` with a translation H (+30, -10) moves the box by exactly that;
  `coverage_frac` = 1.0 for all-True, 0.5 for a box half over a False half, 0.0 for a box outside the image. RED → implement → GREEN → commit
  `feat(vision): geometry helpers and phase 2 config`.

### Task 2: Scoring (confidence + severity)

**Files:** Create `vision/roomcheck/scoring.py`, `vision/tests/test_scoring.py`.

**Interfaces — Produces:** `severity(type: FindingType, label: str) -> Severity | None` (the rule in Global Constraints);
`confidence(type, before: Detection | None, after: Detection | None, cover: float) -> float` in [0, 1]:
missing = `before.score * cover`; new_item = `after.score`; moved / unchanged = `min(before.score, after.score)`;
not_verifiable = `before.score`.

- [ ] Tests: `severity(MISSING,"tv") == HIGH`, `severity(MISSING,"towel") == MEDIUM`, `severity(MOVED,"tv") == LOW`,
  `severity(NEW_ITEM,"x") == LOW`, `severity(UNCHANGED,"tv") is None`; `test_unknown_label_severity`:
  `severity(MISSING,"suitcase") == MEDIUM`; the confidence formulas on sample detections. RED → GREEN → commit
  `feat(vision): confidence and severity rules`.

### Task 3: Object comparison

**Files:** Create `vision/roomcheck/objects.py`, `vision/tests/test_objects.py`.

**Interfaces — Consumes:** Task 1 helpers, Task 2 scoring, `Alignment`.
**Produces:** `compare_objects(view_id: str, before: list[Detection], after: list[Detection], align: Alignment) -> list[Finding]`.
Algorithm:
1. Keep before detections with score ≥ `DET_SCORE_MIN` and after detections with score ≥ `DET_SCORE_KEEP`.
2. If `not align.ok`, every kept before detection becomes `not_verifiable` and the function returns.
3. Project the after boxes into BEFORE coords with `align.H`. `diag` is the diagonal of `align.coverage.shape`.
4. Cost(i, j) = `inf` if labels differ, else `W_POS*min(1, d/(MAX_MOVE_FRAC*diag)) + W_EMB*(1-cos)`, where d is the centre distance and
   cos is the dot product of L2-normalised embeddings. If either embedding is None, the cost is `min(1, d/(MAX_MOVE_FRAC*diag))` alone.
   Pairs come from `scipy.optimize.linear_sum_assignment` on a cost matrix where inf is replaced by 1e6, keeping only pairs with cost < `MATCH_COST_MAX`.
5. A paired item is `moved` if d > `MOVE_FRAC*diag`, else `unchanged`.
   An unpaired before item is `missing` if `coverage_frac ≥ COVER_MIN`, else `not_verifiable`.
   An unpaired after item is `new_item` only if its score ≥ `DET_SCORE_MIN`; otherwise it is dropped.
6. Fill in confidence and severity via Task 2.

- [ ] Tests (identity H, a 1280×720 all-True coverage unless stated): all unchanged; missing; moved (shift 200 px); small shift (10 px) = unchanged;
  new_item; label mismatch = missing + new_item; `test_failed_alignment_all_not_verifiable`; `test_identical_twins_not_swapped`
  (two pillows 300 px apart, both unchanged); `test_low_score_after_still_matches`; `test_partly_uncovered_is_not_verifiable`;
  `test_projection_used` (H translates +50 px, after boxes are offset by -50 → unchanged); embeddings: same label, 300 px move, cos 0.95 → moved.
  RED → GREEN → commit `feat(vision): before/after object comparison`.

### Task 4: Detector + embedder adapters

**Files:** Create `vision/roomcheck/detect.py`, `vision/roomcheck/embed.py`, `vision/tests/test_detect.py`.

**Interfaces — Produces:**
- `Detector` Protocol: `__call__(img) -> list[Detection]`.
- `FakeDetector(dets)`, which returns a copy of `dets`.
- `YoloDetector(weights: str, classes: list[str] | None = None)`. It imports `ultralytics` lazily; with `classes` set on a `yolov8s-worldv2.pt`-type model it calls `set_classes`. It maps `results[0].boxes` → `Detection(label=names[cls], score=conf, box=BBox(*xyxy))`.
- `Embedder` Protocol: `__call__(img, boxes: list[BBox]) -> np.ndarray[N, D]`. `DinoEmbedder(model="dinov2_vits14")` loads lazily via torch.hub, crops each box, resizes it to 224, applies ImageNet normalisation and returns the L2-normalised CLS token.
- `attach_embeddings(img, dets, embedder) -> list[Detection]`, which returns new Detections with `embedding` set.

- [ ] Tests: `FakeDetector` round-trip; `attach_embeddings` with a lambda embedder that returns `np.eye(N, 4)` gives each detection its row and leaves the input unchanged;
  `test_yolo_detector_smoke` uses `pytest.importorskip("ultralytics")`. RED → GREEN → commit `feat(vision): detector and embedder adapters`.

### Task 5: CLI `compare`

**Files:** Modify `vision/roomcheck/cli.py`; Create `vision/roomcheck/report_json.py`; Test `vision/tests/test_cli_compare.py`.

**Interfaces — Produces:** `findings_to_json(findings: list[Finding]) -> list[dict]` (enums → value, BBox → `{x1,y1,x2,y2}`).
Subcommand: `compare --before DIR --after DIR --weights PT [--classes] [--embed] [--json OUT]`. For each `<view>.jpg` in both
dirs it runs `align`, then detection on both, then embeddings if `--embed`, then `compare_objects`. A view present only in `--before` produces no
object findings and a stderr warning. It prints one line per non-unchanged finding and writes all findings as JSON. Exit 0.
The detector is created through `_load_detector(args) -> Detector` so tests can monkeypatch it.

- [ ] Tests: `findings_to_json` round-trip through `json.dumps`; CLI end-to-end with monkeypatched `_load_detector` returning a
  detector whose output depends on the image (a lamp in "before", none in "after") → JSON contains one `missing` `bedside_lamp`
  with severity `high`. RED → GREEN → commit `feat(vision): compare CLI with JSON findings`.

### Task 6: Labelling helpers + scripts

**Files:** Create `vision/roomcheck/labels.py`, `vision/tests/test_labels.py`, `scripts/autolabel.py`, `scripts/train_detector.py`.

**Interfaces — Produces:** `to_yolo_line(cls_idx: int, box: BBox, w: int, h: int) -> str` (`"c cx cy bw bh"` normalised, 6 d.p.);
`write_data_yaml(root: Path, classes: list[str]) -> Path` (`path`, `train: images/train`, `val: images/val`, `names`).
`scripts/autolabel.py --images DIR --out DIR`: YOLO-World with `OBJECT_CLASSES` writes `labels/<stem>.txt`, for human correction.
`scripts/train_detector.py --data data.yaml --epochs 100`: Ultralytics `YOLO("yolo11s.pt").train(...)`.

- [ ] Tests: `to_yolo_line(2, BBox(0,0,640,360), 1280, 720) == "2 0.250000 0.250000 0.500000 0.500000"`; yaml contains all names in order.
  RED → GREEN → commit `feat: labelling helpers and detector training scripts`.
