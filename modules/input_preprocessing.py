"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Validate, normalize and standardize raw campus requests; build ANN feature vectors.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import (
    CAMPUS_LOCATIONS,
    CATEGORY_ALIASES,
    CATEGORY_DEFAULT_ROOM,
    CROWD_LEVEL_RANGE,
    FEATURE_ORDER,
    KB_PERSON_NAMES,
    PIPELINE_MODULES,
    REQUEST_TEMPLATE,
    REQUEST_TYPE_ENCODING,
    ROLE_ENCODING,
    SEVERITY_RANGE,
    TIME_SENSITIVITY_RANGE,
    VALID_CATEGORIES,
    VALID_REQUEST_TYPES,
    VALID_ROLES,
    VALID_SLOTS,
)
from exceptions import PreprocessingError, ValidationError

# ---------------------------------------------------------------------------
# Request-id counter and request-type number aliases
# ---------------------------------------------------------------------------

_REQUEST_COUNTER = 101

REQUEST_TYPE_NUMBER_MAP = {
    "1": "Navigation_Only",
    "2": "Eligibility_Check",
    "3": "Booking_or_Scheduling",
    "4": "Urgent_Service_Request",
    "5": "Full_Service_Request",
}

# Canonical request-type lookup (lowercase / underscored forms)
_REQUEST_TYPE_LOOKUP = {
    name.lower(): name for name in VALID_REQUEST_TYPES
}
for alias, canonical in REQUEST_TYPE_NUMBER_MAP.items():
    _REQUEST_TYPE_LOOKUP[alias] = canonical

# Location lookup: lowercase with underscores
_LOCATION_LOOKUP = {
    loc.lower(): loc for loc in CAMPUS_LOCATIONS
}

# Person-name lookup from KB constants
_PERSON_LOOKUP = {name.lower(): name for name in KB_PERSON_NAMES}

# Category lookup including aliases
_CATEGORY_LOOKUP = {cat.lower(): cat for cat in VALID_CATEGORIES}
for alias, canonical in CATEGORY_ALIASES.items():
    _CATEGORY_LOOKUP[alias.lower()] = canonical


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _next_request_id() -> str:
    """Allocate the next automatic request id (REQ101, REQ102, ...)."""
    global _REQUEST_COUNTER
    request_id = f"REQ{_REQUEST_COUNTER}"
    _REQUEST_COUNTER += 1
    return request_id


def reset_request_counter(start: int = 101) -> None:
    """Reset the automatic request-id counter (useful for demos and tests)."""
    global _REQUEST_COUNTER
    _REQUEST_COUNTER = int(start)


def _friendly_choices(values: List[Any]) -> str:
    """Format valid choices for error messages."""
    return ", ".join(str(item) for item in values)


def _normalize_token(text: str) -> str:
    """Lowercase a string and turn spaces/hyphens into underscores."""
    return (
        str(text).strip().lower().replace(" ", "_").replace("-", "_")
    )


def normalize_location(value: Any) -> str:
    """
    Normalize a campus location to its canonical CAMPUS_LOCATIONS name.

    Matching is case-insensitive; spaces and hyphens become underscores.
    Raises ValidationError when the location is unknown.
    """
    if value is None or str(value).strip() == "":
        raise ValidationError(
            "Location is required. Valid locations: "
            + _friendly_choices(CAMPUS_LOCATIONS)
        )
    key = _normalize_token(value)
    if key not in _LOCATION_LOOKUP:
        raise ValidationError(
            f"Unknown location {value!r}. Valid locations: "
            + _friendly_choices(CAMPUS_LOCATIONS)
        )
    return _LOCATION_LOOKUP[key]


def normalize_role(value: Any) -> str:
    """Normalize a role to lowercase and validate against VALID_ROLES."""
    if value is None or str(value).strip() == "":
        raise ValidationError(
            "Role is required. Valid roles: " + _friendly_choices(VALID_ROLES)
        )
    role = str(value).strip().lower()
    if role not in VALID_ROLES:
        raise ValidationError(
            f"Invalid role {value!r}. Valid roles: "
            + _friendly_choices(VALID_ROLES)
        )
    return role


def normalize_request_type(value: Any) -> str:
    """
    Normalize a pipeline request type.

    Accepts canonical names, lowercase/underscored forms, and menu numbers 1–5.
    """
    if value is None or str(value).strip() == "":
        raise ValidationError(
            "request_type is required. Valid types: "
            + _friendly_choices(VALID_REQUEST_TYPES)
        )
    raw = str(value).strip()
    # Allow numbered menu choices
    if raw in REQUEST_TYPE_NUMBER_MAP:
        return REQUEST_TYPE_NUMBER_MAP[raw]
    key = _normalize_token(raw)
    if key not in _REQUEST_TYPE_LOOKUP:
        raise ValidationError(
            f"Unsupported request_type {value!r}. Valid types: "
            + _friendly_choices(VALID_REQUEST_TYPES)
            + " (or menu numbers 1–5)."
        )
    return _REQUEST_TYPE_LOOKUP[key]


def normalize_category(value: Any) -> str:
    """
    Normalize a service category.

    Accepts canonical names and short aliases (Viva → Viva_Scheduling,
    Access → Access_Request).
    """
    if value is None or str(value).strip() == "":
        raise ValidationError(
            "category is required. Valid categories: "
            + _friendly_choices(VALID_CATEGORIES)
            + " (aliases: Viva, Access, Emergency)."
        )
    key = _normalize_token(value)
    if key not in _CATEGORY_LOOKUP:
        raise ValidationError(
            f"Unknown category {value!r}. Valid categories: "
            + _friendly_choices(VALID_CATEGORIES)
            + " (aliases: Viva, Access, Emergency)."
        )
    return _CATEGORY_LOOKUP[key]


def normalize_person_name(value: Any) -> str:
    """
    Match a person name case-insensitively against KB_PERSON_NAMES.

    An unknown name is NOT an error — Logic / KB may reject it later.
    """
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    return _PERSON_LOOKUP.get(text.lower(), text)


def _parse_int_in_range(
    value: Any,
    field_name: str,
    low: int,
    high: int,
    required: bool,
) -> int:
    """Parse an integer field and enforce an inclusive range."""
    if value is None or value == "":
        if required:
            raise ValidationError(
                f"{field_name} is required and must be an integer from "
                f"{low} to {high}."
            )
        return 0
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"{field_name} must be an integer from {low} to {high}, "
            f"got {value!r}."
        ) from exc
    if number < low or number > high:
        raise ValidationError(
            f"{field_name} must be an integer from {low} to {high}, "
            f"got {number}."
        )
    return number


def _parse_preferred_slot(value: Any, required: bool) -> Optional[int]:
    """Parse preferred_slot as one of VALID_SLOTS, or None when optional/absent."""
    if value is None or value == "":
        if required:
            raise ValidationError(
                "preferred_slot is required. Valid slots: "
                + _friendly_choices(VALID_SLOTS)
            )
        return None
    try:
        slot = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"preferred_slot must be one of {_friendly_choices(VALID_SLOTS)}, "
            f"got {value!r}."
        ) from exc
    if slot not in VALID_SLOTS:
        raise ValidationError(
            f"preferred_slot must be one of {_friendly_choices(VALID_SLOTS)}, "
            f"got {slot}."
        )
    return slot


def _parse_bool(value: Any, default: bool) -> bool:
    """Parse a boolean from common CLI/JSON forms, falling back to default."""
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "t", "yes", "y"}:
        return True
    if text in {"0", "false", "f", "no", "n"}:
        return False
    raise ValidationError(
        f"Expected a yes/no boolean, got {value!r}."
    )


def _require_nonempty(value: Any, field_name: str) -> str:
    """Require a non-empty string field."""
    if value is None or str(value).strip() == "":
        raise ValidationError(f"{field_name} is required.")
    return str(value).strip()


def _compute_pipeline_flags(
    request_type: str,
    route_guidance: bool,
    current_location: str,
) -> Dict[str, Any]:
    """
    Derive needs_* flags and selected_pipeline from the request type.

    Booking / Urgent add Search only when route_guidance is true and a
    current_location is present. Full_Service_Request always includes Search.
    """
    modules = list(PIPELINE_MODULES.get(request_type, []))
    needs_ann = "ANN" in modules
    needs_logic = "Logic_KB" in modules
    needs_csp = "CSP" in modules
    needs_search = "Search" in modules

    if request_type in ("Booking_or_Scheduling", "Urgent_Service_Request"):
        needs_search = bool(route_guidance and current_location)
        # Rebuild selected pipeline with optional Search at the end
        selected = [m for m in modules if m != "Search"]
        if needs_search:
            selected.append("Search")
        modules = selected
    elif request_type == "Full_Service_Request":
        needs_search = True
        if "Search" not in modules:
            modules = list(modules) + ["Search"]
    elif request_type == "Navigation_Only":
        needs_search = True
        modules = ["Search"]

    return {
        "needs_ann": needs_ann,
        "needs_logic": needs_logic,
        "needs_csp": needs_csp,
        "needs_search": needs_search,
        "selected_pipeline": modules,
    }


def _validate_required_fields(raw: Dict[str, Any], request_type: str) -> None:
    """Raise ValidationError when type-specific required fields are missing."""
    # Common fields checked by the caller after normalization; here we check
    # type-specific presence before deeper parsing.
    if request_type == "Navigation_Only":
        for field in ("current_location", "destination"):
            if not str(raw.get(field, "") or "").strip():
                raise ValidationError(
                    f"Navigation_Only requires {field}. Valid locations: "
                    + _friendly_choices(CAMPUS_LOCATIONS)
                )
    elif request_type == "Eligibility_Check":
        if not str(raw.get("query", "") or "").strip():
            raise ValidationError(
                "Eligibility_Check requires a FOL query, "
                "for example UsesLab(DrKhan, Lab1)."
            )
    elif request_type == "Booking_or_Scheduling":
        if not str(raw.get("category", "") or "").strip():
            raise ValidationError(
                "Booking_or_Scheduling requires category. Valid: "
                + _friendly_choices(VALID_CATEGORIES)
            )
        if raw.get("preferred_slot") is None or raw.get("preferred_slot") == "":
            raise ValidationError(
                "Booking_or_Scheduling requires preferred_slot. Valid slots: "
                + _friendly_choices(VALID_SLOTS)
            )
    elif request_type == "Urgent_Service_Request":
        for field in (
            "category",
            "current_location",
            "severity",
            "time_sensitivity",
            "crowd_level",
        ):
            if raw.get(field) is None or str(raw.get(field)).strip() == "":
                raise ValidationError(
                    f"Urgent_Service_Request requires {field}."
                )
    elif request_type == "Full_Service_Request":
        for field in (
            "category",
            "current_location",
            "preferred_slot",
            "severity",
            "time_sensitivity",
            "crowd_level",
        ):
            if raw.get(field) is None or str(raw.get(field)).strip() == "":
                raise ValidationError(
                    f"Full_Service_Request requires {field}."
                )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def preprocess_request(raw_request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and normalize a raw request into a REQUEST_TEMPLATE-based dict.

    Auto-assigns request_id (REQ101, REQ102, ...) unless one is supplied.
    Adds needs_ann / needs_logic / needs_csp / needs_search and selected_pipeline.
    Raises ValidationError or PreprocessingError with friendly messages.
    """
    if not isinstance(raw_request, dict):
        raise PreprocessingError("Request must be a dictionary of fields.")

    try:
        raw = dict(raw_request)

        name_raw = _require_nonempty(raw.get("name"), "name")
        role = normalize_role(raw.get("role"))
        request_type = normalize_request_type(raw.get("request_type"))
        name = normalize_person_name(name_raw)

        _validate_required_fields(raw, request_type)

        category = ""
        current_location = ""
        destination = ""
        preferred_slot: Optional[int] = None
        severity = 0
        time_sensitivity = 0
        crowd_level = 0
        group_id = ""
        query = ""
        eligibility_claim = False
        description_note = str(raw.get("description_note", "") or "").strip()
        route_guidance = False
        graph_type = str(raw.get("graph_type", "weighted") or "weighted").strip().lower()

        if graph_type not in ("weighted", "unweighted"):
            raise ValidationError(
                f"graph_type must be 'weighted' or 'unweighted', got {graph_type!r}."
            )

        if request_type == "Navigation_Only":
            current_location = normalize_location(raw.get("current_location"))
            destination = normalize_location(raw.get("destination"))
            route_guidance = False

        elif request_type == "Eligibility_Check":
            query = _require_nonempty(raw.get("query"), "query")

        elif request_type == "Booking_or_Scheduling":
            category = normalize_category(raw.get("category"))
            preferred_slot = _parse_preferred_slot(raw.get("preferred_slot"), required=True)
            if str(raw.get("current_location", "") or "").strip():
                current_location = normalize_location(raw.get("current_location"))
            group_id = str(raw.get("group_id", "") or "").strip()
            if category == "Viva_Scheduling" and not group_id:
                raise ValidationError(
                    "group_id is required when category is Viva_Scheduling "
                    "(for example G1–G6)."
                )
            route_guidance = _parse_bool(raw.get("route_guidance"), default=False)
            # Route guidance without a location cannot add Search
            if route_guidance and not current_location:
                # Keep the flag as requested, but Search will not be enabled
                pass

        elif request_type == "Urgent_Service_Request":
            category = normalize_category(raw.get("category"))
            current_location = normalize_location(raw.get("current_location"))
            severity = _parse_int_in_range(
                raw.get("severity"), "severity",
                SEVERITY_RANGE[0], SEVERITY_RANGE[1], required=True,
            )
            time_sensitivity = _parse_int_in_range(
                raw.get("time_sensitivity"), "time_sensitivity",
                TIME_SENSITIVITY_RANGE[0], TIME_SENSITIVITY_RANGE[1], required=True,
            )
            crowd_level = _parse_int_in_range(
                raw.get("crowd_level"), "crowd_level",
                CROWD_LEVEL_RANGE[0], CROWD_LEVEL_RANGE[1], required=True,
            )
            preferred_slot = _parse_preferred_slot(
                raw.get("preferred_slot"), required=False
            )
            group_id = str(raw.get("group_id", "") or "").strip()
            if category == "Viva_Scheduling" and not group_id:
                raise ValidationError(
                    "group_id is required when category is Viva_Scheduling."
                )
            # JSON omission of eligibility_claim defaults to True for Urgent/Full
            if "eligibility_claim" not in raw:
                eligibility_claim = True
            else:
                eligibility_claim = _parse_bool(
                    raw.get("eligibility_claim"), default=True
                )
            route_guidance = _parse_bool(raw.get("route_guidance"), default=False)

        elif request_type == "Full_Service_Request":
            category = normalize_category(raw.get("category"))
            current_location = normalize_location(raw.get("current_location"))
            preferred_slot = _parse_preferred_slot(
                raw.get("preferred_slot"), required=True
            )
            severity = _parse_int_in_range(
                raw.get("severity"), "severity",
                SEVERITY_RANGE[0], SEVERITY_RANGE[1], required=True,
            )
            time_sensitivity = _parse_int_in_range(
                raw.get("time_sensitivity"), "time_sensitivity",
                TIME_SENSITIVITY_RANGE[0], TIME_SENSITIVITY_RANGE[1], required=True,
            )
            crowd_level = _parse_int_in_range(
                raw.get("crowd_level"), "crowd_level",
                CROWD_LEVEL_RANGE[0], CROWD_LEVEL_RANGE[1], required=True,
            )
            group_id = str(raw.get("group_id", "") or "").strip()
            if category == "Viva_Scheduling" and not group_id:
                raise ValidationError(
                    "group_id is required when category is Viva_Scheduling."
                )
            if "eligibility_claim" not in raw:
                eligibility_claim = True
            else:
                eligibility_claim = _parse_bool(raw.get("eligibility_claim"), default=True)
            # Full always uses Search; route_guidance may still be recorded
            route_guidance = _parse_bool(raw.get("route_guidance"), default=True)

        else:
            raise ValidationError(
                f"Unsupported request_type {request_type!r}."
            )

        flags = _compute_pipeline_flags(
            request_type, route_guidance, current_location
        )

        request_id = str(raw.get("request_id", "") or "").strip()
        if not request_id:
            request_id = _next_request_id()

        standard = dict(REQUEST_TEMPLATE)
        standard["request_id"] = request_id
        standard["name"] = name
        standard["role"] = role
        standard["request_type"] = request_type
        standard["category"] = category
        standard["current_location"] = current_location
        standard["destination"] = destination
        standard["preferred_slot"] = preferred_slot
        standard["severity"] = severity
        standard["time_sensitivity"] = time_sensitivity
        standard["crowd_level"] = crowd_level
        standard["group_id"] = group_id
        standard["query"] = query
        standard["eligibility_claim"] = eligibility_claim
        standard["description_note"] = description_note
        standard["route_guidance"] = route_guidance
        standard["graph_type"] = graph_type
        standard["needs_ann"] = flags["needs_ann"]
        standard["needs_logic"] = flags["needs_logic"]
        standard["needs_csp"] = flags["needs_csp"]
        standard["needs_search"] = flags["needs_search"]
        standard["selected_pipeline"] = flags["selected_pipeline"]
        return standard

    except (ValidationError, PreprocessingError):
        raise
    except Exception as exc:
        raise PreprocessingError(
            f"Could not preprocess request: {exc}"
        ) from exc


def _distance_for_request(request: Dict[str, Any]) -> float:
    """
    Shortest weighted-path cost from current_location to the category default room.

    Returns 0.0 when location or category is missing or the path cannot be computed.
    """
    current = str(request.get("current_location", "") or "").strip()
    category = str(request.get("category", "") or "").strip()
    if not current or not category:
        return 0.0
    goal = CATEGORY_DEFAULT_ROOM.get(category)
    if not goal:
        return 0.0
    try:
        from data.campus_graph import shortest_path_cost

        return float(shortest_path_cost(current, goal))
    except Exception:
        return 0.0


def build_raw_feature_vector(request: Dict[str, Any]) -> List[float]:
    """
    Build a raw FEATURE_ORDER vector for ANN priority prediction.

    FEATURE_ORDER = Role, RequestType, Severity, TimeSensitivity,
    CrowdLevel, Distance, Eligibility.

    Note: RequestType encodes the service CATEGORY (see REQUEST_TYPE_ENCODING),
    not the pipeline request_type. Eligibility is the user's eligibility_claim
    only (0/1); Logic / KB verifies permission independently later.
    """
    role = str(request.get("role", "") or "").strip().lower()
    category = str(request.get("category", "") or "").strip()

    role_value = float(ROLE_ENCODING.get(role, 0))
    type_value = float(REQUEST_TYPE_ENCODING.get(category, 0))
    severity = float(request.get("severity", 0) or 0)
    time_sensitivity = float(request.get("time_sensitivity", 0) or 0)
    crowd_level = float(request.get("crowd_level", 0) or 0)
    distance = float(_distance_for_request(request))
    eligibility = 1.0 if bool(request.get("eligibility_claim", False)) else 0.0

    # Align with FEATURE_ORDER positions
    vector = [
        role_value,
        type_value,
        severity,
        time_sensitivity,
        crowd_level,
        distance,
        eligibility,
    ]
    if len(vector) != len(FEATURE_ORDER):
        raise PreprocessingError(
            f"Feature vector length {len(vector)} != FEATURE_ORDER "
            f"({len(FEATURE_ORDER)})."
        )
    return vector


def build_ann_feature_vector(request: Dict[str, Any]) -> List[float]:
    """
    Build a scaled [0, 1] FEATURE_ORDER vector for the Perceptron / MLP.

    Scaling table (documented for the report):
      Role            / 2          (student=0, instructor=1, staff=2)
      RequestType     / 4          (category encoding 0..4)
      Severity        / 10
      TimeSensitivity / 10
      CrowdLevel      / 10
      Distance        / max_shortest_path_cost (campus graph diameter)
      Eligibility        already 0 or 1 (eligibility_claim; not Logic approval)

    Pure Python scaling — numpy is used only inside the ANN modules.
    """
    raw = build_raw_feature_vector(request)
    try:
        from data.campus_graph import maximum_shortest_path_cost

        max_distance = float(maximum_shortest_path_cost())
    except Exception:
        max_distance = 9.0
    if max_distance <= 0:
        max_distance = 9.0

    # Role/2, RequestType/4, Sev/10, TS/10, Crowd/10, Dist/max, Eligibility 0/1
    scaled = [
        raw[0] / 2.0,
        raw[1] / 4.0,
        raw[2] / 10.0,
        raw[3] / 10.0,
        raw[4] / 10.0,
        raw[5] / max_distance,
        raw[6],
    ]
    return scaled


def is_standardized_request(request: Dict[str, Any]) -> bool:
    """Return True when the dict already carries preprocessing pipeline flags."""
    if not isinstance(request, dict):
        return False
    return (
        "needs_ann" in request
        and "needs_logic" in request
        and "needs_csp" in request
        and "needs_search" in request
        and bool(request.get("request_type"))
        and bool(request.get("request_id"))
    )


if __name__ == "__main__":
    sample = {
        "name": "ali",
        "role": " STUDENT ",
        "request_type": "Full_Service_Request",
        "category": "AI_Lab_Support",
        "current_location": "hostel",
        "preferred_slot": 2,
        "severity": 8,
        "time_sensitivity": 9,
        "crowd_level": 5,
    }
    out = preprocess_request(sample)
    print(out)
    print("raw:", build_raw_feature_vector(out))
    print("scaled:", build_ann_feature_vector(out))
