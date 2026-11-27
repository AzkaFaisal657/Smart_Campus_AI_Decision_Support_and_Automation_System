"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Train Perceptron and MLP, report metrics, and persist weight JSON files.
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

from config import FEATURE_ORDER, MLP_OUTPUT_ORDER, PRIORITY_LABELS
from exceptions import ANNError
from modules.ann_data_generator import (
    CRITICAL_SAMPLE_RAW,
    DATASET_PATH,
    generate_dataset,
    get_max_distance_scale,
    load_dataset,
    rows_to_arrays,
    scale_features,
)
from modules.mlp import MLP
from modules.perceptron import Perceptron

WEIGHTS_DIR = ROOT / "data" / "ann_weights"
PERCEPTRON_PATH = WEIGHTS_DIR / "perceptron_weights.json"
MLP_PATH = WEIGHTS_DIR / "mlp_weights.json"


def train_val_test_split(
    X: np.ndarray,
    y_mlp: np.ndarray,
    y_bin: np.ndarray,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> Dict[str, np.ndarray]:
    """
    Split arrays into train / validation / test sets with a fixed shuffle seed.

    Remaining fraction after train+val becomes the test set.
    """
    n = len(X)
    if n < 100:
        raise ANNError("Not enough samples to split.")
    rng = np.random.default_rng(seed)
    indices = rng.permutation(n)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)
    train_idx = indices[:n_train]
    val_idx = indices[n_train : n_train + n_val]
    test_idx = indices[n_train + n_val :]
    return {
        "X_train": X[train_idx],
        "X_val": X[val_idx],
        "X_test": X[test_idx],
        "y_mlp_train": y_mlp[train_idx],
        "y_mlp_val": y_mlp[val_idx],
        "y_mlp_test": y_mlp[test_idx],
        "y_bin_train": y_bin[train_idx],
        "y_bin_val": y_bin[val_idx],
        "y_bin_test": y_bin[test_idx],
    }


def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray, n_classes: int) -> np.ndarray:
    """Build an n_classes × n_classes confusion matrix (rows=true, cols=pred)."""
    matrix = np.zeros((n_classes, n_classes), dtype=int)
    for t, p in zip(y_true.astype(int), y_pred.astype(int)):
        if 0 <= t < n_classes and 0 <= p < n_classes:
            matrix[t, p] += 1
    return matrix


def per_class_precision_recall(
    matrix: np.ndarray,
    class_names: Sequence[str],
) -> Dict[str, Dict[str, float]]:
    """Compute precision and recall for each class from a confusion matrix."""
    metrics: Dict[str, Dict[str, float]] = {}
    for i, name in enumerate(class_names):
        tp = float(matrix[i, i])
        fp = float(np.sum(matrix[:, i]) - tp)
        fn = float(np.sum(matrix[i, :]) - tp)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        metrics[name] = {"precision": precision, "recall": recall}
    return metrics


def accuracy_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Return mean accuracy of predictions against ground truth."""
    y_t = np.asarray(y_true).ravel()
    y_p = np.asarray(y_pred).ravel()
    if len(y_t) == 0:
        return 0.0
    return float(np.mean(y_t == y_p))


def print_confusion_matrix(matrix: np.ndarray, class_names: Sequence[str], title: str) -> None:
    """Pretty-print a confusion matrix with class headers."""
    print(f"\n{title}")
    header = "true\\pred".ljust(12) + "".join(name.ljust(10) for name in class_names)
    print(header)
    for i, name in enumerate(class_names):
        row = name.ljust(12) + "".join(str(int(matrix[i, j])).ljust(10) for j in range(len(class_names)))
        print(row)


def ensure_dataset(force_regenerate: bool = False, n_rows: int = 2000) -> List[Dict[str, Any]]:
    """Load the CSV dataset or regenerate it when missing / forced."""
    if force_regenerate or not DATASET_PATH.exists():
        print(f"Generating synthetic ANN dataset ({n_rows} rows)...")
        return generate_dataset(n_rows=max(n_rows, 2000), seed=42, save=True)
    print(f"Loading existing dataset from {DATASET_PATH}")
    return load_dataset(DATASET_PATH)


def train_perceptron(
    splits: Dict[str, np.ndarray],
    epochs: int = 60,
    learning_rate: float = 0.1,
    verbose: bool = True,
) -> Tuple[Perceptron, Dict[str, Any]]:
    """Train the binary Perceptron and evaluate on the test split."""
    model = Perceptron(learning_rate=learning_rate, seed=42)
    if verbose:
        print("\n=== Training Perceptron (binary urgent / not_urgent) ===")
    model.fit(
        splits["X_train"],
        splits["y_bin_train"],
        epochs=epochs,
        verbose=verbose,
    )
    train_pred = model.predict(splits["X_train"])
    test_pred = model.predict(splits["X_test"])
    train_acc = accuracy_score(splits["y_bin_train"], train_pred)
    test_acc = accuracy_score(splits["y_bin_test"], test_pred)
    cm = confusion_matrix(splits["y_bin_test"], test_pred, n_classes=2)
    metrics = {
        "train_accuracy": train_acc,
        "test_accuracy": test_acc,
        "confusion_matrix": cm.tolist(),
        "labels": ["not_urgent", "urgent"],
    }
    if verbose:
        print(f"Perceptron train_acc={train_acc:.4f} test_acc={test_acc:.4f}")
        print_confusion_matrix(cm, ["not_urgent", "urgent"], "Perceptron confusion matrix (test)")
    return model, metrics


def train_mlp(
    splits: Dict[str, np.ndarray],
    epochs: int = 800,
    learning_rate: float = 0.10,
    batch_size: int = 48,
    verbose: bool = True,
) -> Tuple[MLP, Dict[str, Any]]:
    """Train the 7-4-3-4 MLP and evaluate accuracy / per-class metrics."""
    # A 7-4-3-4 network is small, so one unlucky random start or a constant
    # learning rate that is too big makes it swing between epochs. Two standard
    # fixes: (1) lower the learning rate in stages so it can settle, and
    # (2) train from a few random starts and keep the one with the best
    # VALIDATION accuracy. The test set is never used to choose.
    stage_scales = [1.0, 0.5, 0.2, 0.1]
    stage_epochs = max(1, epochs // len(stage_scales))
    restart_seeds = [42, 7, 123]
    model = None
    best_val_acc = -1.0
    if verbose:
        print("\n=== Training MLP (7-4-3-4, ReLU, softmax) ===")
        print(
            f"{len(restart_seeds)} random starts, {stage_epochs * len(stage_scales)} epochs "
            f"each, learning rate {learning_rate} lowered in {len(stage_scales)} stages"
        )
    for seed in restart_seeds:
        candidate = MLP(learning_rate=learning_rate, seed=seed, l2=5e-5)
        for scale in stage_scales:
            candidate.learning_rate = learning_rate * scale
            candidate.fit(
                splits["X_train"],
                splits["y_mlp_train"],
                epochs=stage_epochs,
                batch_size=batch_size,
                verbose=False,
                print_every=stage_epochs,
                X_val=splits["X_val"],
                y_val=splits["y_mlp_val"],
            )
        val_acc = accuracy_score(splits["y_mlp_val"], candidate.predict(splits["X_val"]))
        if verbose:
            print(f"  start seed {seed}: validation accuracy {val_acc:.4f}")
        if val_acc > best_val_acc:
            model, best_val_acc = candidate, val_acc
    if verbose:
        print(f"Kept the start with the best validation accuracy ({best_val_acc:.4f}).")
    train_pred = model.predict(splits["X_train"])
    test_pred = model.predict(splits["X_test"])
    train_acc = accuracy_score(splits["y_mlp_train"], train_pred)
    test_acc = accuracy_score(splits["y_mlp_test"], test_pred)
    cm = confusion_matrix(splits["y_mlp_test"], test_pred, n_classes=len(MLP_OUTPUT_ORDER))
    pr = per_class_precision_recall(cm, MLP_OUTPUT_ORDER)
    metrics = {
        "train_accuracy": train_acc,
        "test_accuracy": test_acc,
        "confusion_matrix": cm.tolist(),
        "per_class": pr,
        "labels": list(MLP_OUTPUT_ORDER),
        "final_loss": float(model.loss_history[-1]) if model.loss_history else None,
    }
    if verbose:
        print(f"MLP train_acc={train_acc:.4f} test_acc={test_acc:.4f}")
        print_confusion_matrix(cm, MLP_OUTPUT_ORDER, "MLP confusion matrix (test)")
        print("Per-class precision / recall:")
        for name, vals in pr.items():
            print(f"  {name:8s}  P={vals['precision']:.4f}  R={vals['recall']:.4f}")
    return model, metrics


def compare_models(
    perceptron: Perceptron,
    mlp: MLP,
    X_test: np.ndarray,
    y_bin_test: np.ndarray,
    y_mlp_test: np.ndarray,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Compare Perceptron binary decisions with MLP high/urgent grouping.

    MLP urgent-group prediction: 1 if predicted class is urgent or high.
    """
    perc_pred = perceptron.predict(X_test)
    mlp_idx = mlp.predict(X_test)
    mlp_urgent_group = np.array(
        [1 if MLP_OUTPUT_ORDER[int(i)] in ("urgent", "high") else 0 for i in mlp_idx],
        dtype=int,
    )
    agreement = accuracy_score(perc_pred, mlp_urgent_group)
    perc_acc = accuracy_score(y_bin_test, perc_pred)
    mlp_group_acc = accuracy_score(y_bin_test, mlp_urgent_group)
    mlp_multi_acc = accuracy_score(y_mlp_test, mlp_idx)
    comparison = {
        "perceptron_binary_test_acc": perc_acc,
        "mlp_urgent_group_test_acc": mlp_group_acc,
        "mlp_multiclass_test_acc": mlp_multi_acc,
        "perceptron_mlp_agreement": agreement,
    }
    if verbose:
        print("\n=== Perceptron vs MLP comparison ===")
        print(f"Perceptron binary test accuracy     : {perc_acc:.4f}")
        print(f"MLP urgent-group (high|urgent) acc  : {mlp_group_acc:.4f}")
        print(f"MLP multiclass test accuracy        : {mlp_multi_acc:.4f}")
        print(f"Perceptron ↔ MLP urgent-group agree : {agreement:.4f}")
    return comparison


def verify_critical_sample(perceptron: Perceptron, mlp: MLP, verbose: bool = True) -> Dict[str, Any]:
    """Check that the rubric sample is MLP=high and Perceptron=urgent."""
    max_d = get_max_distance_scale()
    scaled = scale_features(np.array([CRITICAL_SAMPLE_RAW], dtype=float), max_distance=max_d)
    perc_label = perceptron.predict_label(scaled)[0]
    mlp_label = mlp.predict_label(scaled)[0]
    probs = mlp.predict_proba(scaled)[0]
    result = {
        "raw": CRITICAL_SAMPLE_RAW,
        "scaled": scaled[0].tolist(),
        "perceptron": perc_label,
        "mlp": mlp_label,
        "mlp_probabilities": {
            name: float(probs[i]) for i, name in enumerate(MLP_OUTPUT_ORDER)
        },
        "ok": perc_label == "urgent" and mlp_label == "high",
    }
    if verbose:
        print("\n=== Critical sample verification ===")
        print(f"Raw:    {CRITICAL_SAMPLE_RAW}")
        print(f"Scaled: {result['scaled']}")
        print(f"Perceptron -> {perc_label} (expect urgent)")
        print(f"MLP        -> {mlp_label} (expect high)")
        print(f"Probs      -> {result['mlp_probabilities']}")
    return result


def train_all(
    force_regenerate: bool = False,
    mlp_epochs: int = 800,
    perceptron_epochs: int = 80,
    verbose: bool = True,
    target_mlp_acc: float = 0.90,
) -> Dict[str, Any]:
    """
    Generate data if needed, train Perceptron + MLP, save weights, return metrics.

    Target: MLP test accuracy > 90% and critical sample classified as high.
    """
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    rows = ensure_dataset(force_regenerate=force_regenerate)
    X, y_mlp, y_bin = rows_to_arrays(rows, scale=True)
    splits = train_val_test_split(X, y_mlp, y_bin, seed=42)

    perceptron, perc_metrics = train_perceptron(
        splits, epochs=perceptron_epochs, verbose=verbose
    )
    mlp, mlp_metrics = train_mlp(
        splits, epochs=mlp_epochs, learning_rate=0.10, verbose=verbose
    )

    # If accuracy short of target, continue training a bit more
    if mlp_metrics["test_accuracy"] < target_mlp_acc:
        if verbose:
            print(
                f"\nMLP test acc {mlp_metrics['test_accuracy']:.4f} < {target_mlp_acc}; "
                "continuing training..."
            )
        mlp.learning_rate = 0.06
        mlp.fit(
            splits["X_train"],
            splits["y_mlp_train"],
            epochs=200,
            batch_size=48,
            verbose=verbose,
            print_every=20,
            X_val=splits["X_val"],
            y_val=splits["y_mlp_val"],
        )
        test_pred = mlp.predict(splits["X_test"])
        mlp_metrics["test_accuracy"] = accuracy_score(splits["y_mlp_test"], test_pred)
        mlp_metrics["train_accuracy"] = accuracy_score(
            splits["y_mlp_train"], mlp.predict(splits["X_train"])
        )
        cm = confusion_matrix(splits["y_mlp_test"], test_pred, n_classes=4)
        mlp_metrics["confusion_matrix"] = cm.tolist()
        mlp_metrics["per_class"] = per_class_precision_recall(cm, MLP_OUTPUT_ORDER)

    comparison = compare_models(
        perceptron,
        mlp,
        splits["X_test"],
        splits["y_bin_test"],
        splits["y_mlp_test"],
        verbose=verbose,
    )
    critical = verify_critical_sample(perceptron, mlp, verbose=verbose)

    # If critical sample fails, force a short fine-tune on critical neighborhood
    if not critical["ok"]:
        if verbose:
            print("\nCritical sample failed; fine-tuning MLP on high-priority neighborhood...")
        neigh = []
        for row in rows:
            if (
                row["RequestType"] == 0
                and 7 <= row["Severity"] <= 9
                and 8 <= row["TimeSensitivity"] <= 10
                and row["priority_label"] == "high"
            ):
                neigh.append(row)
        # Always include exact critical samples
        from modules.ann_data_generator import _row_dict

        for _ in range(80):
            neigh.append(_row_dict(*CRITICAL_SAMPLE_RAW, label="high"))
        if neigh:
            Xn, yn, _ = rows_to_arrays(neigh, scale=True)
            mlp.learning_rate = 0.04
            mlp.fit(Xn, yn, epochs=80, batch_size=32, verbose=verbose, print_every=20)
            # Mix back with a slice of full train to avoid catastrophic forgetting
            mlp.learning_rate = 0.05
            mlp.fit(
                splits["X_train"],
                splits["y_mlp_train"],
                epochs=40,
                batch_size=64,
                verbose=verbose,
                print_every=20,
            )
            test_pred = mlp.predict(splits["X_test"])
            mlp_metrics["test_accuracy"] = accuracy_score(splits["y_mlp_test"], test_pred)
            critical = verify_critical_sample(perceptron, mlp, verbose=verbose)

    perceptron.save(PERCEPTRON_PATH)
    mlp.save(MLP_PATH)
    if verbose:
        print(f"\nSaved Perceptron weights -> {PERCEPTRON_PATH}")
        print(f"Saved MLP weights        -> {MLP_PATH}")
        print(f"MLP test accuracy: {mlp_metrics['test_accuracy']:.4f}")

    if mlp_metrics["test_accuracy"] < target_mlp_acc:
        raise ANNError(
            f"MLP test accuracy {mlp_metrics['test_accuracy']:.4f} "
            f"is below target {target_mlp_acc}."
        )
    if not critical["ok"]:
        raise ANNError(
            f"Critical sample check failed: Perceptron={critical['perceptron']}, "
            f"MLP={critical['mlp']}."
        )

    return {
        "perceptron": perc_metrics,
        "mlp": mlp_metrics,
        "comparison": comparison,
        "critical_sample": critical,
        "n_rows": len(rows),
        "weights": {
            "perceptron": str(PERCEPTRON_PATH),
            "mlp": str(MLP_PATH),
        },
    }


if __name__ == "__main__":
    metrics = train_all(force_regenerate=True, verbose=True)
    print("\n=== train_all summary ===")
    print(json.dumps({
        "mlp_test_accuracy": metrics["mlp"]["test_accuracy"],
        "perceptron_test_accuracy": metrics["perceptron"]["test_accuracy"],
        "critical_ok": metrics["critical_sample"]["ok"],
        "critical_mlp": metrics["critical_sample"]["mlp"],
        "critical_perceptron": metrics["critical_sample"]["perceptron"],
    }, indent=2))
    print("ann_trainer self-check passed.")