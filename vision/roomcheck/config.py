"""All tunable thresholds. Calibrate these on real room captures, not in module code."""

# Frame sampling
SAMPLE_FPS = 4.0
FRAME_MAX_SIDE = 1920  # sampled frames are capped to this (4K -> 1080p) to bound memory

# Quality gate
SHARPNESS_MIN = 100.0  # variance of Laplacian on grayscale
EXPOSURE_MIN = 40  # mean gray level
EXPOSURE_MAX = 215

# Feature matching
MATCH_MAX_SIDE = 960  # longer side after downscaling for matching
ORB_FEATURES = 2000
RATIO_TEST = 0.75
RANSAC_REPROJ = 5.0
MIN_INLIERS = 25
H_DET_MIN = 0.5  # allowed area scale of a homography
H_DET_MAX = 2.0

# --- Phase 2: object branch ---
OBJECT_CLASSES = [
    "bed", "pillow", "duvet", "bedside_lamp", "tv", "tv_remote", "ac_remote", "kettle", "mug", "chair",
    "desk", "mirror", "curtain", "towel", "hair_dryer", "hanger", "wall_art", "trash_bin", "telephone",
    "minibar", "safe", "rug", "toiletries_tray",
]
_HIGH = {"tv", "kettle", "hair_dryer", "minibar", "safe", "telephone", "wall_art", "bedside_lamp", "mirror", "chair", "desk"}
VALUE_TIER = {c: ("high" if c in _HIGH else "low") for c in OBJECT_CLASSES}

DET_SCORE_MIN = 0.35  # a detection must reach this to be reported as present/new
DET_SCORE_KEEP = 0.15  # weaker AFTER detections still count as "still there" (avoids flicker -> false missing)
MOVE_FRAC = 0.05  # centre shift > 5% of image diagonal = moved
MAX_MOVE_FRAC = 0.5  # beyond half the diagonal, position gives no evidence it is the same object
W_POS = 0.5
W_EMB = 0.5
MATCH_COST_MAX = 0.8
COVER_MIN = 0.9  # box must be >= 90% visible in both views to call it missing
RELABEL_IOU = 0.5  # unpaired before/after boxes overlapping this much = detector relabelled it, not missing

# --- Phase 3: surface / damage branch ---
DAMAGE_TYPES = ["stain", "crack_broken", "tear", "hole_dent", "burn", "wall_mark"]
CHANGE_THR = 0.35  # change-map value above which a pixel counts as changed
MIN_REGION_FRAC = 0.0005  # smaller changed regions are ignored (~21x21 px at 1280x720; 1 DINO token passes)
MAX_CHANGED_FRAC = 0.25  # > this share of the COVERED area changed -> alignment suspect, surface not verifiable
COVERAGE_ERODE_PX = 3  # ignore the interpolated border of the warped image
EXPLAINED_IOU = 0.3  # change region overlapping an object finding is that finding, not damage
DAMAGE_LARGE_FRAC = 0.02  # tear/hole/burn covering >= 2% of the view is high severity
PIXEL_PATCH = 16  # PixelChange block size
PIXEL_SCALE = 40.0  # Lab distance that maps to change = 1.0
PIXEL_BLUR_SIGMA = 2.0  # PixelChange pre-blur: suppresses JPEG/video noise and slight blur
PIXEL_L_WEIGHT = 0.25  # PixelChange weight of lightness vs colour: local lamps/shadows mostly change L
EXPLAIN_MIN_SHARE = 0.25  # containment explains a region only if it is >= 25% of the object box
BENIGN_MIN_PROB = 0.7  # classifier must be this sure of 'benign' to suppress a region
