"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: ANN priority prediction API combining Perceptron binary and MLP multiclass outputs.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import MLP_OUTPUT_ORDER, PRIORITY_OUTPUT_TEMPLATE
from exceptions import ANNError
from modules.ann_data_generator import (
    CRITICAL_SAMPLE_RAW,
    get_max_distance_scale,
    scale_features,
)
from modules.mlp import MLP
from modules.perceptron import Perceptron

WEIGHTS_DIR = ROOT / "data" / "ann_weights"
PERCEPTRON_PATH = WEIGHTS_DIR / "perceptron_weights.json"
MLP_PATH = WEIGHTS_DIR / "mlp_weights.json"

_PERCEPTRON: Optional[Perceptron] = None
_MLP: Optional[MLP] = None


def weights_available() -> bool:
    """Return True when both Perceptron and MLP weight JSON files exist."""
    return PERCEPTRON_PATH.exists() and MLP_PATH.exists()


def load_models(force_reload: bool = False) -> Tuple[Perceptron, MLP]:
    """
    Load Perceptron and MLP from data/ann_weights/.

    If weight files are missing, trains automatically via train_all() and
    prints a clear message. Models are cached in module-level globals.
    """
    global _PERCEPTRON, _MLP
    if (
        not force_reload
        and _PERCEPTRON is not None
        and _MLP is not None
        and _PERCEPTRON.trained
        and _MLP.trained
    ):
        return _PERCEPTRON, _MLP

    if not weights_available():
        print(
            "ANN weight files missing under data/ann_weights/. "
            "Training Perceptron and MLP automatically..."
        )
        from modules.ann_trainer import train_all

        train_all(force_regenerate=not (
            (ROOT / "data" / "ann_dataset.csv").exists()
        ), verbose=True)

    if not weights_available():
        raise ANNError("ANN weights still missing after automatic training.")

    perceptron = Perceptron()
    perceptron.load(PERCEPTRON_PATH)
    mlp = MLP()
    mlp.load(MLP_PATH)
    _PERCEPTRON = perceptron
    _MLP = mlp
    return perceptron, mlp


def _as_feature_matrix(scaled_feature_vector: Union[Sequence[float], np.ndarray]) -> np.ndarray:
    """Validate and reshape a scaled 7-D feature vector to shape (1, 7)."""
    vec = np.asarray(scaled_feature_vector, dtype=float).ravel()
    if vec.shape[0] != 7:
        raise ANNError(
            f"scaled_feature_vector must have 7 values matching FEATURE_ORDER, got {vec.shape[0]}."
        )
    return vec.reshape(1, -1)


def predict_priority(
    scaled_feature_vector: Union[Sequence[float], np.ndarray],
) -> Dict[str, Any]:
    """
    Predict campus request priority from a scaled FEATURE_ORDER vector.

    Returns a dict based on PRIORITY_OUTPUT_TEMPLATE with:
      - binary_priority: 'urgent' / 'not_urgent' from the Perceptron
      - final_priority: one of urgent/high/normal/low from the MLP
      - confidence: max softmax probability
      - mlp_probabilities: per-class softmax map
      - explanation: ANN gives priority only and grants no permission
    """
    X = _as_feature_matrix(scaled_feature_vector)
    perceptron, mlp = load_models()

    binary = perceptron.predict_label(X)[0]
    probs = mlp.predict_proba(X)[0]
    class_idx = int(np.argmax(probs))
    final_priority = MLP_OUTPUT_ORDER[class_idx]
    confidence = float(np.max(probs))

    result = dict(PRIORITY_OUTPUT_TEMPLATE)
    result["binary_priority"] = binary
    result["final_priority"] = final_priority
    result["confidence"] = confidence
    result["mlp_probabilities"] = {
        name: float(probs[i]) for i, name in enumerate(MLP_OUTPUT_ORDER)
    }
    result["explanation"] = (
        "ANN assigns request priority only; it grants no permission, "
        "approval, or access. Logic / KB remains the eligibility gatekeeper."
    )
    return result


def predict_priority_from_raw(
    raw_feature_vector: Union[Sequence[float], np.ndarray],
    max_distance: Optional[float] = None,
) -> Dict[str, Any]:
    """Scale a raw FEATURE_ORDER vector then call predict_priority."""
    max_d = float(max_distance) if max_distance is not None else get_max_distance_scale()
    scaled = scale_features(
        np.asarray(raw_feature_vector, dtype=float).reshape(1, -1),
        max_distance=max_d,
    )[0]
    return predict_priority(scaled)


if __name__ == "__main__":
    max_d = get_max_distance_scale()
    scaled_sample = scale_features(
        np.array([CRITICAL_SAMPLE_RAW], dtype=float),
        max_distance=max_d,
    )[0]
    expected = [0.0, 0.0, 0.8, 0.9, 0.5, 6.0 / max_d, 1.0]
    print(f"Max distance: {max_d}")
    print(f"Scaled sample: {scaled_sample.tolist()}")
    print(f"Expected:      {expected}")

    # Ensure models exist (train if needed)
    if not weights_available():
        print("Weights missing — running train_all()...")
        from modules.ann_trainer import train_all

        train_all(force_regenerate=True, verbose=True)
    else:
        load_models(force_reload=True)

    out = predict_priority(scaled_sample)
    print("\npredict_priority output:")
    for key, value in out.items():
        print(f"  {key}: {value}")

    assert out["final_priority"] == "high", f"Expected high, got {out['final_priority']}"
    assert out["binary_priority"] == "urgent", f"Expected urgent, got {out['binary_priority']}"
    print("\nann_priority self-check passed.")
