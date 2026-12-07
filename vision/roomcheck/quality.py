"""Frame quality gate: sharpness and exposure."""
import cv2
import numpy as np

from . import config


def _gray(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img


def sharpness(img: np.ndarray) -> float:
    return float(cv2.Laplacian(_gray(img), cv2.CV_64F).var())


def exposure_ok(img: np.ndarray) -> bool:
    return config.EXPOSURE_MIN <= float(_gray(img).mean()) <= config.EXPOSURE_MAX


def is_usable(img: np.ndarray) -> bool:
    return sharpness(img) >= config.SHARPNESS_MIN and exposure_ok(img)
