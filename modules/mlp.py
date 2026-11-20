"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Manual 7-4-3-4 MLP with ReLU hidden layers and softmax output for priority.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import MLP_OUTPUT_ORDER, PRIORITY_LABELS
from exceptions import ANNError

DEFAULT_WEIGHTS_PATH = ROOT / "data" / "ann_weights" / "mlp_weights.json"


def _relu(z: np.ndarray) -> np.ndarray:
    """Apply ReLU element-wise."""
    return np.maximum(0.0, z)


def _relu_grad(z: np.ndarray) -> np.ndarray:
    """Return the ReLU derivative (1 where z > 0 else 0)."""
    return (z > 0.0).astype(float)


def _softmax(logits: np.ndarray) -> np.ndarray:
    """Numerically stable softmax over the last axis."""
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    exp_z = np.exp(shifted)
    return exp_z / np.sum(exp_z, axis=-1, keepdims=True)


def _one_hot(y: np.ndarray, n_classes: int) -> np.ndarray:
    """Convert integer class indices to one-hot rows."""
    eye = np.eye(n_classes, dtype=float)
    return eye[y]


class MLP:
    """
    Feed-forward network with architecture exactly 7 → 4 → 3 → 4.

    Hidden activations: ReLU. Output: softmax + categorical cross-entropy.
    Class order matches MLP_OUTPUT_ORDER: urgent, high, normal, low.
    """

    def __init__(
        self,
        learning_rate: float = 0.05,
        seed: int = 42,
        l2: float = 1e-4,
    ) -> None:
        """Initialize all weight matrices and bias vectors with a fixed seed."""
        self.learning_rate = float(learning_rate)
        self.seed = int(seed)
        self.l2 = float(l2)
        self.class_names = list(MLP_OUTPUT_ORDER)
        self.n_classes = len(self.class_names)
        if self.class_names != list(PRIORITY_LABELS):
            # Keep train/eval aligned even if configs drift; prefer MLP_OUTPUT_ORDER.
            pass
        self._init_parameters()
        self.trained = False
        self.loss_history: List[float] = []

    def _init_parameters(self) -> None:
        """Create W1(4x7), W2(3x4), W3(4x3) and matching biases via He init."""
        rng = np.random.default_rng(self.seed)
        # He initialization for ReLU layers
        self.W1 = rng.normal(0.0, np.sqrt(2.0 / 7), size=(4, 7)).astype(float)
        self.bias_h1 = np.zeros(4, dtype=float)
        self.W2 = rng.normal(0.0, np.sqrt(2.0 / 4), size=(3, 4)).astype(float)
        self.bias_h2 = np.zeros(3, dtype=float)
        self.W3 = rng.normal(0.0, np.sqrt(2.0 / 3), size=(4, 3)).astype(float)
        self.bias_out = np.zeros(4, dtype=float)

    def forward(self, X: np.ndarray) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """
        Run a forward pass and return (probabilities, cache).

        Cache stores pre-activations and activations needed for backprop.
        """
        X_arr = np.asarray(X, dtype=float)
        if X_arr.ndim == 1:
            X_arr = X_arr.reshape(1, -1)
        if X_arr.shape[1] != 7:
            raise ANNError(f"MLP expects 7 features, got {X_arr.shape[1]}.")

        z1 = X_arr @ self.W1.T + self.bias_h1
        a1 = _relu(z1)
        z2 = a1 @ self.W2.T + self.bias_h2
        a2 = _relu(z2)
        z3 = a2 @ self.W3.T + self.bias_out
        probs = _softmax(z3)
        cache = {"X": X_arr, "z1": z1, "a1": a1, "z2": z2, "a2": a2, "z3": z3, "probs": probs}
        return probs, cache

    def _cross_entropy(self, probs: np.ndarray, y_onehot: np.ndarray) -> float:
        """Mean categorical cross-entropy plus optional L2 penalty."""
        eps = 1e-12
        ce = -np.mean(np.sum(y_onehot * np.log(probs + eps), axis=1))
        if self.l2 > 0:
            reg = 0.5 * self.l2 * (
                np.sum(self.W1 ** 2) + np.sum(self.W2 ** 2) + np.sum(self.W3 ** 2)
            )
            ce += reg
        return float(ce)

    def _backward(self, cache: Dict[str, np.ndarray], y_onehot: np.ndarray) -> None:
        """Manual backprop updating all weights and biases in place."""
        X = cache["X"]
        a1, a2 = cache["a1"], cache["a2"]
        z1, z2 = cache["z1"], cache["z2"]
        probs = cache["probs"]
        n = X.shape[0]

        # Softmax + CE gradient
        dz3 = (probs - y_onehot) / n
        dW3 = dz3.T @ a2 + self.l2 * self.W3
        db3 = np.sum(dz3, axis=0)

        da2 = dz3 @ self.W3
        dz2 = da2 * _relu_grad(z2)
        dW2 = dz2.T @ a1 + self.l2 * self.W2
        db2 = np.sum(dz2, axis=0)

        da1 = dz2 @ self.W2
        dz1 = da1 * _relu_grad(z1)
        dW1 = dz1.T @ X + self.l2 * self.W1
        db1 = np.sum(dz1, axis=0)

        lr = self.learning_rate
        self.W3 -= lr * dW3
        self.bias_out -= lr * db3
        self.W2 -= lr * dW2
        self.bias_h2 -= lr * db2
        self.W1 -= lr * dW1
        self.bias_h1 -= lr * db1

    def fit(
        self,
        X: Union[np.ndarray, Sequence[Sequence[float]]],
        y: Union[np.ndarray, Sequence[int]],
        epochs: int = 200,
        batch_size: int = 64,
        verbose: bool = False,
        print_every: int = 20,
        X_val: Optional[np.ndarray] = None,
        y_val: Optional[np.ndarray] = None,
    ) -> List[float]:
        """
        Train with mini-batch SGD, manual forward and backprop.

        y must be integer class indices in MLP_OUTPUT_ORDER.
        Returns the list of training losses per epoch.
        """
        X_arr = np.asarray(X, dtype=float)
        y_arr = np.asarray(y, dtype=int).ravel()
        if X_arr.ndim != 2 or X_arr.shape[1] != 7:
            raise ANNError(f"MLP.fit expects shape (n, 7), got {X_arr.shape}.")
        if len(y_arr) != len(X_arr):
            raise ANNError("X and y must have the same number of rows.")
        if np.any(y_arr < 0) or np.any(y_arr >= self.n_classes):
            raise ANNError(f"Class indices must be in [0, {self.n_classes - 1}].")

        rng = np.random.default_rng(self.seed)
        self.loss_history = []
        n = len(X_arr)
        for epoch in range(epochs):
            indices = rng.permutation(n)
            X_shuf = X_arr[indices]
            y_shuf = y_arr[indices]
            epoch_losses: List[float] = []
            for start in range(0, n, batch_size):
                end = start + batch_size
                xb = X_shuf[start:end]
                yb = y_shuf[start:end]
                y_oh = _one_hot(yb, self.n_classes)
                probs, cache = self.forward(xb)
                loss = self._cross_entropy(probs, y_oh)
                epoch_losses.append(loss)
                self._backward(cache, y_oh)
            mean_loss = float(np.mean(epoch_losses)) if epoch_losses else 0.0
            self.loss_history.append(mean_loss)
            if verbose and (epoch % print_every == 0 or epoch == epochs - 1):
                msg = f"  MLP epoch {epoch + 1}/{epochs} loss={mean_loss:.4f}"
                if X_val is not None and y_val is not None:
                    val_acc = self.accuracy(X_val, y_val)
                    msg += f" val_acc={val_acc:.4f}"
                print(msg)
        self.trained = True
        return self.loss_history

    def predict_proba(self, X: Union[np.ndarray, Sequence[Sequence[float]]]) -> np.ndarray:
        """Return softmax probability rows for each input vector."""
        probs, _ = self.forward(X)
        return probs

    def predict(self, X: Union[np.ndarray, Sequence[Sequence[float]]]) -> np.ndarray:
        """Return integer class indices (argmax of softmax)."""
        probs = self.predict_proba(X)
        return np.argmax(probs, axis=1).astype(int)

    def predict_label(self, X: Union[np.ndarray, Sequence[Sequence[float]]]) -> List[str]:
        """Return class name strings from MLP_OUTPUT_ORDER."""
        idxs = self.predict(X)
        return [self.class_names[int(i)] for i in idxs]

    def accuracy(
        self,
        X: Union[np.ndarray, Sequence[Sequence[float]]],
        y: Union[np.ndarray, Sequence[int]],
    ) -> float:
        """Compute classification accuracy on labeled data."""
        y_arr = np.asarray(y, dtype=int).ravel()
        preds = self.predict(X)
        if len(preds) == 0:
            return 0.0
        return float(np.mean(preds == y_arr))

    def save(self, path: Optional[Union[str, Path]] = None) -> Path:
        """Serialize all weights and biases to JSON under data/ann_weights/."""
        target = Path(path) if path is not None else DEFAULT_WEIGHTS_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, Any] = {
            "architecture": [7, 4, 3, 4],
            "class_names": self.class_names,
            "learning_rate": self.learning_rate,
            "seed": self.seed,
            "l2": self.l2,
            "W1": self.W1.tolist(),
            "bias_h1": self.bias_h1.tolist(),
            "W2": self.W2.tolist(),
            "bias_h2": self.bias_h2.tolist(),
            "W3": self.W3.tolist(),
            "bias_out": self.bias_out.tolist(),
            "trained": bool(self.trained),
        }
        with target.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
        return target

    def load(self, path: Optional[Union[str, Path]] = None) -> "MLP":
        """Load network parameters from JSON; returns self for chaining."""
        target = Path(path) if path is not None else DEFAULT_WEIGHTS_PATH
        if not target.exists():
            raise ANNError(f"MLP weights not found: {target}")
        with target.open(encoding="utf-8") as handle:
            payload = json.load(handle)
        self.W1 = np.asarray(payload["W1"], dtype=float)
        self.bias_h1 = np.asarray(payload["bias_h1"], dtype=float)
        self.W2 = np.asarray(payload["W2"], dtype=float)
        self.bias_h2 = np.asarray(payload["bias_h2"], dtype=float)
        self.W3 = np.asarray(payload["W3"], dtype=float)
        self.bias_out = np.asarray(payload["bias_out"], dtype=float)
        if self.W1.shape != (4, 7) or self.W2.shape != (3, 4) or self.W3.shape != (4, 3):
            raise ANNError(f"MLP weight shapes in {target} do not match 7-4-3-4.")
        self.class_names = list(payload.get("class_names", MLP_OUTPUT_ORDER))
        self.learning_rate = float(payload.get("learning_rate", self.learning_rate))
        self.seed = int(payload.get("seed", self.seed))
        self.l2 = float(payload.get("l2", self.l2))
        self.trained = bool(payload.get("trained", True))
        return self


if __name__ == "__main__":
    from modules.ann_data_generator import load_or_generate_dataset, scale_features
    from config import FEATURE_ORDER, MLP_OUTPUT_ORDER as ORDER

    rows = load_or_generate_dataset()
    X_raw = np.array([[row[f] for f in FEATURE_ORDER] for row in rows], dtype=float)
    label_to_idx = {name: i for i, name in enumerate(ORDER)}
    y = np.array([label_to_idx[row["priority_label"]] for row in rows], dtype=int)
    X = scale_features(X_raw)

    mlp = MLP(learning_rate=0.08, seed=42)
    mlp.fit(X, y, epochs=120, batch_size=64, verbose=True, print_every=20)
    mlp.save()

    sample = scale_features(np.array([[0, 0, 8, 9, 5, 6, 1]], dtype=float))
    pred = mlp.predict_label(sample)[0]
    print(f"Sample -> MLP={pred} probs={mlp.predict_proba(sample)[0].tolist()}")
    assert pred == "high", f"Expected high, got {pred}"
    print("MLP self-check passed.")
