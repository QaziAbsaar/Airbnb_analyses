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
