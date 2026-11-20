"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Binary Perceptron baseline for urgent vs not_urgent priority classification.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from exceptions import ANNError

DEFAULT_WEIGHTS_PATH = ROOT / "data" / "ann_weights" / "perceptron_weights.json"


class Perceptron:
    """
    Classic binary Perceptron with 7 input weights plus bias.

    Output: 1 = urgent, 0 = not_urgent (step activation on weighted sum).
    """

    def __init__(self, n_features: int = 7, learning_rate: float = 0.1, seed: int = 42) -> None:
        """Initialize weights and bias with a fixed random seed."""
        if n_features != 7:
            raise ANNError("Perceptron expects exactly 7 features matching FEATURE_ORDER.")
        self.n_features = n_features
        self.learning_rate = float(learning_rate)
        self.seed = int(seed)
        rng = np.random.default_rng(self.seed)
        self.weights = rng.normal(0.0, 0.01, size=n_features).astype(float)
        self.bias = 0.0
        self.trained = False

    def _weighted_sum(self, x: np.ndarray) -> float:
        """Compute bias plus the dot product of weights and features."""
        return float(np.dot(self.weights, x) + self.bias)

    def _step(self, z: float) -> int:
        """Apply the step activation: 1 if z >= 0 else 0."""
        return 1 if z >= 0.0 else 0

    def fit(
        self,
        X: Union[np.ndarray, Sequence[Sequence[float]]],
        y: Union[np.ndarray, Sequence[int]],
        epochs: int = 50,
        shuffle: bool = True,
        verbose: bool = False,
    ) -> List[float]:
        """
        Train with the classic Perceptron learning rule.

        Returns a list of epoch accuracies on the training set.
        """
        X_arr = np.asarray(X, dtype=float)
        y_arr = np.asarray(y, dtype=int).ravel()
        if X_arr.ndim != 2 or X_arr.shape[1] != self.n_features:
            raise ANNError(
                f"Perceptron.fit expects shape (n, {self.n_features}), got {X_arr.shape}."
            )
        if len(y_arr) != len(X_arr):
            raise ANNError("X and y must have the same number of rows.")
        if not np.all(np.isin(y_arr, [0, 1])):
            raise ANNError("Perceptron targets must be 0 (not_urgent) or 1 (urgent).")

        rng = np.random.default_rng(self.seed)
        history: List[float] = []
        n = len(X_arr)
        for epoch in range(epochs):
            indices = np.arange(n)
            if shuffle:
                rng.shuffle(indices)
            errors = 0
            for i in indices:
                xi = X_arr[i]
                yi = int(y_arr[i])
                pred = self._step(self._weighted_sum(xi))
                update = yi - pred
                if update != 0:
                    errors += 1
                    self.weights += self.learning_rate * update * xi
                    self.bias += self.learning_rate * update
            acc = 1.0 - (errors / max(n, 1))
            history.append(acc)
            if verbose and (epoch % 5 == 0 or epoch == epochs - 1):
                print(f"  Perceptron epoch {epoch + 1}/{epochs} train_acc={acc:.4f}")
        self.trained = True
        return history

    def predict(self, X: Union[np.ndarray, Sequence[Sequence[float]]]) -> np.ndarray:
        """Return binary predictions (1=urgent, 0=not_urgent) for each row."""
        X_arr = np.asarray(X, dtype=float)
        if X_arr.ndim == 1:
            X_arr = X_arr.reshape(1, -1)
        if X_arr.shape[1] != self.n_features:
            raise ANNError(
                f"Perceptron.predict expects {self.n_features} features, got {X_arr.shape[1]}."
            )
        outputs = [self._step(self._weighted_sum(row)) for row in X_arr]
        return np.asarray(outputs, dtype=int)

    def predict_label(self, X: Union[np.ndarray, Sequence[Sequence[float]]]) -> List[str]:
        """Return 'urgent' / 'not_urgent' string labels for each row."""
        preds = self.predict(X)
        return ["urgent" if int(p) == 1 else "not_urgent" for p in preds]

    def save(self, path: Optional[Union[str, Path]] = None) -> Path:
        """Serialize weights and bias to a JSON file under data/ann_weights/."""
        target = Path(path) if path is not None else DEFAULT_WEIGHTS_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, Any] = {
            "n_features": self.n_features,
            "learning_rate": self.learning_rate,
            "seed": self.seed,
            "weights": self.weights.tolist(),
            "bias": float(self.bias),
            "trained": bool(self.trained),
        }
        with target.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        return target

    def load(self, path: Optional[Union[str, Path]] = None) -> "Perceptron":
        """Load weights and bias from a JSON file; returns self for chaining."""
        target = Path(path) if path is not None else DEFAULT_WEIGHTS_PATH
        if not target.exists():
            raise ANNError(f"Perceptron weights not found: {target}")
        with target.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        weights = np.asarray(payload["weights"], dtype=float)
        if weights.shape != (self.n_features,):
            raise ANNError(
                f"Expected {self.n_features} weights, found {weights.shape[0]} in {target}."
            )
        self.weights = weights
        self.bias = float(payload["bias"])
        self.learning_rate = float(payload.get("learning_rate", self.learning_rate))
        self.seed = int(payload.get("seed", self.seed))
        self.trained = bool(payload.get("trained", True))
        return self


if __name__ == "__main__":
    from modules.ann_data_generator import (
        generate_dataset,
        load_or_generate_dataset,
        scale_features,
    )

    df_rows = load_or_generate_dataset()
    X_raw = np.array([[row[f] for f in [
        "Role", "RequestType", "Severity", "TimeSensitivity",
        "CrowdLevel", "Distance", "Eligibility",
    ]] for row in df_rows], dtype=float)
    y = np.array([row["is_urgent"] for row in df_rows], dtype=int)
    X = scale_features(X_raw)

    model = Perceptron()
    model.fit(X, y, epochs=40, verbose=True)
    model.save()

    sample_raw = np.array([[0, 0, 8, 9, 5, 6, 1]], dtype=float)
    sample_scaled = scale_features(sample_raw)
    label = model.predict_label(sample_scaled)[0]
    print(f"Sample scaled={sample_scaled[0].tolist()} -> Perceptron={label}")
    assert label == "urgent", f"Expected urgent, got {label}"
    print("Perceptron self-check passed.")
