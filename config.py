"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Shared constants, templates, encodings and category-to-room mapping.
"""

# ---------------------------------------------------------------------------
# Standard request / module output templates (exact keys required by rubric)
# ---------------------------------------------------------------------------

REQUEST_TEMPLATE = {
    "request_id": "",
    "name": "",
    "role": "",
    "request_type": "",
    "category": "",
    "current_location": "",
    "destination": "",
    "preferred_slot": None,
    "severity": 0,
    "time_sensitivity": 0,
    "crowd_level": 0,
    "group_id": "",
    "query": "",
    "eligibility_claim": False,
    "description_note": "",
    "route_guidance": False,
}

ROUTER_OUTPUT_TEMPLATE = {
    "request_id": "",
    "selected_pipeline": [],
    "needs_ann": False,
    "needs_logic": False,
    "needs_csp": False,
    "needs_search": False,
}

PRIORITY_OUTPUT_TEMPLATE = {
    "binary_priority": "",
    "final_priority": "",
    "confidence": 0.0,
}

LOGIC_OUTPUT_TEMPLATE = {
    "allowed": False,
    "entailed": False,
    "explanation": "",
}

CSP_OUTPUT_TEMPLATE = {
    "decision": "",
    "assigned_room": "",
    "assigned_slot": None,
    "destination": "",
    "notes": "",
}

SEARCH_OUTPUT_TEMPLATE = {
    "algorithm_used": "",
    "path": [],
    "cost": 0,
    "steps": 0,
}

FINAL_RESPONSE_TEMPLATE = {
    "request_id": "",
    "decision": "",
    "priority": {},
    "eligibility": {},
    "assignment": {},
    "route": {},
    "message": "",
}

# ---------------------------------------------------------------------------
# ANN feature encoding
# FEATURE_ORDER "RequestType" encodes the service CATEGORY, not the pipeline
# request type (Navigation_Only, Booking_or_Scheduling, etc.).
# ---------------------------------------------------------------------------

FEATURE_ORDER = [
    "Role",
    "RequestType",
    "Severity",
    "TimeSensitivity",
    "CrowdLevel",
    "Distance",
    "Eligibility",
]

ROLE_ENCODING = {"student": 0, "instructor": 1, "staff": 2}

REQUEST_TYPE_ENCODING = {
    "AI_Lab_Support": 0,
    "Viva_Scheduling": 1,
    "Access_Request": 2,
    "Maintenance": 3,
    "Emergency_Help": 4,
}

# Scaling maxima for ANN input (scaled vector in [0, 1])
ROLE_SCALE_MAX = 2
REQUEST_TYPE_SCALE_MAX = 4
SEVERITY_SCALE_MAX = 10
TIME_SENSITIVITY_SCALE_MAX = 10
CROWD_LEVEL_SCALE_MAX = 10
# Distance scale max is filled at runtime from the campus graph diameter.

# ---------------------------------------------------------------------------
# Valid vocabularies
# ---------------------------------------------------------------------------

VALID_ROLES = ["student", "instructor", "staff"]

VALID_REQUEST_TYPES = [
    "Navigation_Only",
    "Eligibility_Check",
    "Booking_or_Scheduling",
    "Urgent_Service_Request",
    "Full_Service_Request",
]

VALID_CATEGORIES = [
    "AI_Lab_Support",
    "Viva_Scheduling",
    "Access_Request",
    "Maintenance",
    "Emergency_Help",
]

# Short aliases accepted by the CLI / preprocessor
CATEGORY_ALIASES = {
    "viva": "Viva_Scheduling",
    "viva_scheduling": "Viva_Scheduling",
    "access": "Access_Request",
    "access_request": "Access_Request",
    "ai_lab_support": "AI_Lab_Support",
    "maintenance": "Maintenance",
    "emergency_help": "Emergency_Help",
    "emergency": "Emergency_Help",
}

VALID_SLOTS = [1, 2, 3, 4]
SEVERITY_RANGE = (1, 10)
TIME_SENSITIVITY_RANGE = (1, 10)
CROWD_LEVEL_RANGE = (1, 10)

CAMPUS_LOCATIONS = [
    "Main_Gate",
    "Parking",
    "Admin_Block",
    "Student_Services",
    "Exam_Hall",
    "Seminar_Room",
    "Library",
    "AI_Lab",
    "Science_Block",
    "Cafeteria",
    "Hostel",
    "Medical_Center",
    "Bus_Stop",
]

# Category → candidate rooms for CSP and default Search destination
CATEGORY_TO_ROOMS = {
    "AI_Lab_Support": ["AI_Lab"],
    "Viva_Scheduling": ["Seminar_Room", "Exam_Hall"],
    "Access_Request": ["Admin_Block", "Student_Services"],
    "Maintenance": ["Admin_Block"],
    "Emergency_Help": ["Medical_Center"],
}

# Default room used for ANN distance feature (first room in mapping)
CATEGORY_DEFAULT_ROOM = {
    category: rooms[0] for category, rooms in CATEGORY_TO_ROOMS.items()
}

# Pipelines: exact module names used in traces
PIPELINE_MODULES = {
    "Navigation_Only": ["Search"],
    "Eligibility_Check": ["Logic_KB"],
    "Booking_or_Scheduling": ["Logic_KB", "CSP"],  # Search optional via route_guidance
    "Urgent_Service_Request": ["ANN", "Logic_KB", "CSP"],  # Search optional
    "Full_Service_Request": ["ANN", "Logic_KB", "CSP", "Search"],
}

PRIORITY_LABELS = ["urgent", "high", "normal", "low"]
MLP_OUTPUT_ORDER = ["urgent", "high", "normal", "low"]

# Knowledge-base person name canonical forms (case-insensitive matching)
KB_PERSON_NAMES = [
    "Ali",
    "Sara",
    "DrKhan",
    "Bilal",
    "Ayesha",
    "Hassan",
]

PROJECT_ROOT_MARKERS = ("config.py", "main.py", "modules")
AUTHORS = "Azka (24F-3068), Noor (24F-3094)"
COURSE = "AL2002 Artificial Intelligence Lab — Fall 2026"
PROJECT_NAME = "Smart Campus AI Decision Support and Automation System"
