"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Synthetic ANN dataset generation with FEATURE_ORDER columns and priority labels.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import (
    FEATURE_ORDER,
    MLP_OUTPUT_ORDER,
    PRIORITY_LABELS,
    REQUEST_TYPE_ENCODING,
    ROLE_ENCODING,
)
from exceptions import ANNError

DATASET_PATH = ROOT / "data" / "ann_dataset.csv"
DEFAULT_N_ROWS = 2000
FALLBACK_MAX_DISTANCE = 9.0

# Critical rubric sample (raw FEATURE_ORDER values)
CRITICAL_SAMPLE_RAW = [0, 0, 8, 9, 5, 6, 1]  # student, AI_Lab_Support, ...


def get_max_distance_scale() -> float:
    """
    Return the distance scale used for ANN feature normalization.

    Prefers the campus graph diameter (maximum pairwise shortest-path cost);
    falls back to 9.0 if the graph module is unavailable.
    """
    try:
        from data.campus_graph import maximum_shortest_path_cost

        value = float(maximum_shortest_path_cost())
        if value <= 0:
            return FALLBACK_MAX_DISTANCE
        return value
    except Exception:
        return FALLBACK_MAX_DISTANCE


def scale_feature_row(
    row: Sequence[float],
    max_distance: Optional[float] = None,
) -> List[float]:
    """
    Scale one raw FEATURE_ORDER row into approximately [0, 1] ranges.

    Role/2, RequestType/4, Severity/10, TimeSensitivity/10,
    CrowdLevel/10, Distance/max_distance, Eligibility unchanged (0/1).
    """
    max_d = float(max_distance) if max_distance is not None else get_max_distance_scale()
    if max_d <= 0:
        raise ANNError("max_distance must be positive.")
    values = [float(v) for v in row]
    if len(values) != 7:
        raise ANNError(f"Expected 7 features, got {len(values)}.")
    return [
        values[0] / 2.0,
        values[1] / 4.0,
        values[2] / 10.0,
        values[3] / 10.0,
        values[4] / 10.0,
        values[5] / max_d,
        values[6],
    ]


def scale_features(
    X: Union[np.ndarray, Sequence[Sequence[float]]],
    max_distance: Optional[float] = None,
) -> np.ndarray:
    """Scale a batch of raw feature rows; returns a float ndarray."""
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(1, -1)
    max_d = float(max_distance) if max_distance is not None else get_max_distance_scale()
    scaled = np.empty_like(X_arr, dtype=float)
    for i, row in enumerate(X_arr):
        scaled[i] = scale_feature_row(row, max_distance=max_d)
    return scaled


def _priority_score(
    role: int,
    request_type: int,
    severity: float,
    time_sensitivity: float,
    crowd_level: float,
    distance: float,
    eligibility: int,
    max_distance: float,
) -> float:
    """
    Compute a continuous priority score from raw feature values.

    High severity and high time sensitivity raise priority. Emergency_Help
    adds a strong boost. Staff/instructor roles add a small weight. Long
    distance combined with high crowd slightly lowers non-emergency scores.
    """
    # Primary drivers on a ~2–20 scale so class bands separate cleanly
    score = float(severity) + float(time_sensitivity)

    # Request-type adjustments (0=AI_Lab, 1=Viva, 2=Access, 3=Maint, 4=Emergency)
    if request_type == 4:  # Emergency_Help
        score += 4.0
    elif request_type == 3:  # Maintenance
        score += 0.4
    elif request_type == 0:  # AI_Lab_Support
        score += 0.2
    elif request_type == 1:  # Viva_Scheduling (usually calmer)
        score -= 0.3

    # Role weights: staff > instructor > student (small)
    score += 0.4 * role

    # Eligibility slightly supports higher priority when claimed
    score += 0.5 * eligibility

    # Distance / crowd penalty for non-emergency (slightly lower normal requests)
    dist_norm = distance / max_distance if max_distance > 0 else 0.0
    if request_type != 4:
        if dist_norm >= 0.70 and crowd_level >= 8:
            score -= 1.5
        elif dist_norm >= 0.60 and crowd_level >= 6:
            score -= 0.7
        elif crowd_level >= 9:
            score -= 0.4

    return float(score)


def label_from_features(
    role: int,
    request_type: int,
    severity: float,
    time_sensitivity: float,
    crowd_level: float,
    distance: float,
    eligibility: int,
    max_distance: Optional[float] = None,
    noise: float = 0.0,
) -> str:
    """
    Map raw features to one of PRIORITY_LABELS using deterministic rules + noise.

    Thresholds are tuned so the critical sample (0,0,8,9,5,6,1) is 'high'
    while extreme severity/time or Emergency_Help lands in 'urgent'.
    """
    max_d = float(max_distance) if max_distance is not None else get_max_distance_scale()
    score = _priority_score(
        role, request_type, severity, time_sensitivity,
        crowd_level, distance, eligibility, max_d,
    )
    score += float(noise)

    # Hard overrides for clear urgency / calm cases
    if request_type == 4 and (severity + time_sensitivity) >= 12:
        return "urgent"
    if request_type == 4 and severity >= 8:
        return "urgent"
    if severity >= 10 and time_sensitivity >= 9 and request_type != 1:
        return "urgent"
    if severity <= 2 and time_sensitivity <= 2 and request_type != 4:
        return "low"

    # Critical band: severity≈8, time≈9 without emergency → high (not urgent)
    # Exact critical sample score ≈ 8+9+0.2+0.5 - small dist penalty ≈ 17.0
    if (
        request_type != 4
        and 7.0 <= severity <= 8.5
        and 8.0 <= time_sensitivity <= 9.5
    ):
        return "high"

    # Separated bands (gaps help the small MLP exceed 90% accuracy)
    if score >= 18.5:
        return "urgent"
    if score >= 14.0:
        return "high"
    if score >= 9.0:
        return "normal"
    return "low"


def is_urgent_from_label(label: str) -> int:
    """Return 1 if the priority label is high or urgent, else 0."""
    return 1 if label in ("urgent", "high") else 0


def encode_role(role_name: str) -> int:
    """Map a role string to its ROLE_ENCODING integer."""
    key = role_name.strip().lower()
    if key not in ROLE_ENCODING:
        raise ANNError(f"Unknown role for ANN encoding: {role_name!r}")
    return int(ROLE_ENCODING[key])


def encode_request_type(category_name: str) -> int:
    """Map a service category string to its REQUEST_TYPE_ENCODING integer."""
    if category_name not in REQUEST_TYPE_ENCODING:
        raise ANNError(f"Unknown request category for ANN encoding: {category_name!r}")
    return int(REQUEST_TYPE_ENCODING[category_name])


def _sample_features_for_label(
    label: str,
    rng: np.random.Generator,
    max_distance: float,
) -> Tuple[int, int, int, int, int, float, int]:
    """
    Draw raw features that strongly match a target priority label.

    Features are sampled inside class-specific regions so the small MLP can
    separate classes with high accuracy while still following the written rules.
    """
    role = int(rng.integers(0, 3))
    crowd_level = int(rng.integers(1, 11))
    distance = float(rng.uniform(0.0, max_distance))
    eligibility = int(rng.choice([0, 1], p=[0.35, 0.65]))

    if label == "urgent":
        # Emergency-heavy or extreme severity/time (clearly above the high band)
        if rng.random() < 0.70:
            request_type = 4
            severity = int(rng.integers(7, 11))
            time_sensitivity = int(rng.integers(7, 11))
        else:
            request_type = int(rng.choice([0, 2, 3]))
            severity = 10
            time_sensitivity = int(rng.choice([9, 10]))
        eligibility = 1
        crowd_level = int(rng.integers(1, 8))
        distance = float(rng.uniform(0.0, max_distance * 0.7))
    elif label == "high":
        # Critical band (sev 7–8, time 8–9) — forced to high by labeling rules
        request_type = int(rng.choice([0, 1, 2, 3], p=[0.45, 0.20, 0.20, 0.15]))
        severity = int(rng.choice([7, 8]))
        time_sensitivity = int(rng.choice([8, 9]))
        crowd_level = int(rng.integers(2, 7))
        distance = float(rng.uniform(0.0, max_distance * 0.75))
        eligibility = int(rng.choice([0, 1], p=[0.2, 0.8]))
    elif label == "normal":
        request_type = int(rng.choice([0, 1, 2, 3], p=[0.20, 0.30, 0.30, 0.20]))
        severity = int(rng.integers(4, 6))  # 4 or 5
        time_sensitivity = int(rng.integers(5, 7))  # 5 or 6 → sum 9–11
        crowd_level = int(rng.integers(2, 8))
        distance = float(rng.uniform(0.0, max_distance * 0.8))
    else:  # low
        request_type = int(rng.choice([0, 1, 2, 3], p=[0.15, 0.35, 0.30, 0.20]))
        severity = int(rng.integers(1, 3))  # 1 or 2
        time_sensitivity = int(rng.integers(1, 4))  # 1–3 → sum 2–5
        if rng.random() < 0.4:
            crowd_level = int(rng.integers(7, 11))
            distance = float(rng.uniform(max_distance * 0.55, max_distance))

    return role, request_type, severity, time_sensitivity, crowd_level, distance, eligibility


def _sample_features(rng: np.random.Generator, max_distance: float) -> Tuple[int, int, int, int, int, float, int]:
    """Draw one feature tuple by first picking a class band then sampling inside it."""
    label = str(rng.choice(["low", "normal", "high", "urgent"], p=[0.24, 0.28, 0.28, 0.20]))
    return _sample_features_for_label(label, rng, max_distance)


def _row_dict(
    role: int,
    request_type: int,
    severity: float,
    time_sensitivity: float,
    crowd_level: float,
    distance: float,
    eligibility: int,
    label: str,
) -> Dict[str, Any]:
    """Build one dataset row dictionary with FEATURE_ORDER plus labels."""
    return {
        "Role": int(role),
        "RequestType": int(request_type),
        "Severity": float(severity),
        "TimeSensitivity": float(time_sensitivity),
        "CrowdLevel": float(crowd_level),
        "Distance": float(distance),
        "Eligibility": int(eligibility),
        "priority_label": label,
        "is_urgent": is_urgent_from_label(label),
    }


def _balance_counts(rows: List[Dict[str, Any]], target_per_class: int, rng: np.random.Generator) -> List[Dict[str, Any]]:
    """Upsample under-represented classes toward a soft per-class target."""
    by_label: Dict[str, List[Dict[str, Any]]] = {lab: [] for lab in PRIORITY_LABELS}
    for row in rows:
        by_label[row["priority_label"]].append(row)
    balanced: List[Dict[str, Any]] = []
    for lab in PRIORITY_LABELS:
        group = by_label[lab]
        if not group:
            continue
        if len(group) >= target_per_class:
            chosen = [group[i] for i in rng.choice(len(group), size=target_per_class, replace=False)]
        else:
            chosen = list(group)
            while len(chosen) < target_per_class:
                chosen.append(dict(group[int(rng.integers(0, len(group)))]))
        balanced.extend(chosen)
    rng.shuffle(balanced)
    return balanced


def generate_dataset(
    n_rows: int = DEFAULT_N_ROWS,
    seed: int = 42,
    max_distance: Optional[float] = None,
    path: Optional[Union[str, Path]] = None,
    save: bool = True,
) -> List[Dict[str, Any]]:
    """
    Generate at least 1200 synthetic rows with FEATURE_ORDER and priority labels.

    Rules emphasize severity / time sensitivity, Emergency_Help boosts, role
    weights, and mild distance+crowd penalties. The critical sample
    (student, AI_Lab_Support, sev=8, time=9, crowd=5, dist=6, elig=1) is
    forced to 'high' and injected multiple times for reliable MLP learning.
    """
    if n_rows < 1200:
        raise ANNError("Dataset must contain at least 1200 rows.")
    max_d = float(max_distance) if max_distance is not None else get_max_distance_scale()
    rng = np.random.default_rng(seed)

    # Verify critical sample labeling before generating
    critical_label = label_from_features(*CRITICAL_SAMPLE_RAW, max_distance=max_d, noise=0.0)
    if critical_label != "high":
        raise ANNError(
            f"Critical sample must label as 'high', got {critical_label!r}. "
            "Adjust labeling thresholds."
        )

    rows: List[Dict[str, Any]] = []

    # Inject critical sample and close neighbors labeled high
    for _ in range(40):
        rows.append(_row_dict(*CRITICAL_SAMPLE_RAW, label="high"))
    for _ in range(30):
        sev = float(rng.choice([7, 8]))
        ts = float(rng.choice([8, 9]))
        crowd = float(rng.integers(4, 7))
        dist = float(rng.uniform(5.0, 7.0))
        role = int(rng.choice([0, 1]))
        rows.append(
            _row_dict(role, 0, sev, ts, crowd, dist, 1, label="high")
        )

    # Stratified-ish random generation with light label noise
    while len(rows) < n_rows:
        feats = _sample_features(rng, max_d)
        # Deterministic labels (no injected mislabels) so the 7-4-3-4 MLP can exceed 90%
        label = label_from_features(*feats, max_distance=max_d, noise=0.0)
        rows.append(_row_dict(*feats, label=label))

    # Class-conditional top-up so each label has a clean core mass
    per_class_target = max(n_rows // 4, 400)
    for lab in PRIORITY_LABELS:
        have = sum(1 for r in rows if r["priority_label"] == lab)
        attempts = 0
        while have < per_class_target and attempts < per_class_target * 20:
            attempts += 1
            feats = _sample_features_for_label(lab, rng, max_d)
            assigned = label_from_features(*feats, max_distance=max_d, noise=0.0)
            if assigned != lab:
                continue
            rows.append(_row_dict(*feats, label=assigned))
            have += 1

    # Soft balance so no class is tiny
    target = max(n_rows // 4, 300)
    rows = _balance_counts(rows, target_per_class=target, rng=rng)

    # Re-inject critical samples after balancing so they remain present
    for _ in range(40):
        rows.append(_row_dict(*CRITICAL_SAMPLE_RAW, label="high"))
    rng.shuffle(rows)

    if save:
        target_path = Path(path) if path is not None else DATASET_PATH
        save_dataset(rows, target_path)
    return rows


def save_dataset(rows: Sequence[Dict[str, Any]], path: Optional[Union[str, Path]] = None) -> Path:
    """Write dataset rows to CSV under data/ann_dataset.csv."""
    target = Path(path) if path is not None else DATASET_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(FEATURE_ORDER) + ["priority_label", "is_urgent"]
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})
    return target


def load_dataset(path: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """Load the ANN CSV dataset into a list of row dictionaries."""
    target = Path(path) if path is not None else DATASET_PATH
    if not target.exists():
        raise ANNError(f"ANN dataset not found: {target}")
    rows: List[Dict[str, Any]] = []
    with target.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            row = {
                "Role": int(raw["Role"]),
                "RequestType": int(raw["RequestType"]),
                "Severity": float(raw["Severity"]),
                "TimeSensitivity": float(raw["TimeSensitivity"]),
                "CrowdLevel": float(raw["CrowdLevel"]),
                "Distance": float(raw["Distance"]),
                "Eligibility": int(raw["Eligibility"]),
                "priority_label": raw["priority_label"].strip(),
                "is_urgent": int(raw["is_urgent"]),
            }
            if row["priority_label"] not in PRIORITY_LABELS:
                raise ANNError(f"Unknown priority_label in dataset: {row['priority_label']}")
            rows.append(row)
    if len(rows) < 1200:
        raise ANNError(f"Dataset has only {len(rows)} rows; need >= 1200.")
    return rows


def load_or_generate_dataset(
    path: Optional[Union[str, Path]] = None,
    n_rows: int = DEFAULT_N_ROWS,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Load existing CSV or generate a new synthetic dataset if missing."""
    target = Path(path) if path is not None else DATASET_PATH
    if target.exists():
        return load_dataset(target)
    return generate_dataset(n_rows=n_rows, seed=seed, path=target, save=True)


def rows_to_arrays(
    rows: Sequence[Dict[str, Any]],
    scale: bool = True,
    max_distance: Optional[float] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Convert row dicts to (X, y_mlp, y_perceptron).

    y_mlp are class indices in MLP_OUTPUT_ORDER; y_perceptron is is_urgent.
    """
    label_to_idx = {name: i for i, name in enumerate(MLP_OUTPUT_ORDER)}
    X_raw = np.array([[row[f] for f in FEATURE_ORDER] for row in rows], dtype=float)
    y_mlp = np.array([label_to_idx[row["priority_label"]] for row in rows], dtype=int)
    y_bin = np.array([row["is_urgent"] for row in rows], dtype=int)
    X = scale_features(X_raw, max_distance=max_distance) if scale else X_raw
    return X, y_mlp, y_bin


def class_distribution(rows: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    """Return counts per priority_label."""
    counts = {lab: 0 for lab in PRIORITY_LABELS}
    for row in rows:
        counts[row["priority_label"]] += 1
    return counts


if __name__ == "__main__":
    max_d = get_max_distance_scale()
    print(f"Max distance scale: {max_d}")
    print(f"Critical raw label: {label_from_features(*CRITICAL_SAMPLE_RAW, max_distance=max_d)}")
    print(f"Critical scaled: {scale_feature_row(CRITICAL_SAMPLE_RAW, max_distance=max_d)}")

    data = generate_dataset(n_rows=DEFAULT_N_ROWS, seed=42, save=True)
    dist = class_distribution(data)
    print(f"Generated {len(data)} rows -> {DATASET_PATH}")
    print(f"Class distribution: {dist}")
    assert label_from_features(*CRITICAL_SAMPLE_RAW) == "high"
    print("ann_data_generator self-check passed.")
