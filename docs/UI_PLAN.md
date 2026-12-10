# Smart Campus UI Plan

## 1. Architecture Overview

The web UI is a pure-Python standard-library HTTP server (`ui/server.py`, launched by `run_ui.py`) serving a single-page application from `ui/static/` (plain HTML, CSS, ES modules, no build step, no external dependencies) and a JSON API under `/api/*` backed by `ui/api.py`. All domain computation stays in the existing `modules/` and `data/` packages.

## 2. Page Structure (Hash Routing)

Top tab bar (icon + label, blue underline on active tab, collapsing to a bottom bar + More menu below 720px):
1. `#/request` — **Request**: 3-step guided form (Who, What, Details) + Review step, Load sample menu, Map picker modal, and full Result view (Decision banner, 7-stage Pipeline Timeline, Priority card, Eligibility card, Assignment card, Route card with Campus Map, Final message & export).
2. `#/map` — **Map**: Interactive SVG Campus Map + Search Lab (Origin/Destination selector with swap, Weighted/Unweighted toggle, Algorithm selector, Route summary card, Interactive step list, 9-algorithm Compare table with multi-route overlay).
3. `#/knowledge` — **Knowledge**: Segmented tabs for Query (FOL entailment + proof/missing-facts), Facts & Rules (tables + Add fact + Reset KB with confirmation), and Propositional (truth table + Horn forward chaining demo).
4. `#/scheduler` — **Scheduler**: Room booking grid (rooms x slots 1–4 + quick booking form routed through `/api/request` so Logic gate applies) and Viva scheduling view (G1–G6 constraint graph with typed edges, group/slot/heuristics controls, 9 constraint checks, heuristics comparison stats table).
5. `#/scenarios` — **Scenarios**: Table of `data/sample_requests.json` with Run, Load into form, Run all, and expandable full Result view.
6. `#/ann` — **ANN**: Hypothetical request priority predictor (Perceptron + MLP probabilities + "priority only" notice) and cached held-out test split Model Report (accuracies, confusion matrix heatmaps, precision/recall, 7-4-3-4 SVG architecture diagram).
7. `#/architecture` — **Architecture**: SVG pipeline & lifecycle diagram, 4 hard rules, and plain-language glossary.

## 3. Design Tokens (`ui/static/css/tokens.css`)

- **Palette**:
  - `--bg-page`: `#EEF0F3`, `--bg-surface`: `#FFFFFF`, `--border`: `#DDE1E6`
  - `--text`: `#1B2430`, `--text-muted`: `#5B6675`
  - `--primary`: `#0B5CA8`, `--primary-hover`: `#094A87`, `--primary-soft`: `#E6F0FA`
  - `--map-ground`: `#F3F4F6`, `--map-road`: `#FFFFFF`, `--map-road-edge`: `#E1E4E8`
  - `--route`: `#F0525A`, `--route-text`: `#C23A42`
  - `--success`: `#1E8E3E`, `--success-soft`: `#E6F4EA`
  - `--warning`: `#B26A00`, `--warning-soft`: `#FEF3E0`
  - `--danger`: `#C62828`, `--danger-soft`: `#FDEAEA`
- **Typography**: System font stack, sizes `12, 14, 16, 20, 24, 32px`, weights `400, 500, 600`, tabular numerals (`font-variant-numeric: tabular-nums`).
- **Spacing & Shape**: `4px` base unit (`4, 8, 12, 16, 24, 32, 48px`), radii `8px` (inputs/buttons), `12px` (cards), `9999px` (chips), 1px borders, subtle card/popover shadows.

## 4. Component Inventory (`ui/static/js/components/`)

- `card.js` — Card with icon title, optional close/action area.
- `chip.js` — Status chip (icon + label, never color alone).
- `stepper.js` — Numeric up/down stepper and paired slider+stepper (1–10).
- `segmented.js` — Segmented control (e.g. role, graph type, Knowledge sub-tabs).
- `table.js` — Sticky-header table with row hover, optional chevron/click action.
- `toast.js` — Non-blocking confirmation/error toasts.
- `tooltip.js` — Accessible hover/focus tooltip.
- `pipelineTimeline.js` — 7-stage ordered list (`Preprocessing`, `Router`, `ANN`, `Logic_KB`, `CSP`, `Search`, `Final`) with `done`, `skipped`, `failed`, `not_reached` states.
- `resultView.js` — Reusable full pipeline result view shared by Request and Scenarios pages.
- `campusMap.js` — Reusable pure-SVG campus map (`create`, `setRoute`, `setOverlays`, `setSelection`, `on`, `destroy`).

## 5. API Contract (`ui/api.py` & `ui/server.py`)

Envelope: `{"ok": true, "data": ...}` or `{"ok": false, "error": {"type": "...", "message": "...", "field": "..." | null}}`.

- `GET /api/meta` -> `config` constants (`VALID_ROLES`, `VALID_REQUEST_TYPES`, `VALID_CATEGORIES`, `CATEGORY_TO_ROOMS`, `CAMPUS_LOCATIONS`, `VALID_SLOTS`, `PIPELINE_MODULES`, `KB_PERSON_NAMES`, ranges).
- `GET /api/graph` -> `data.campus_graph` (`NODE_COORDINATES`, `WEIGHTED_EDGES`, `maximum_shortest_path_cost`, `heuristic_scale_factor`).
- `POST /api/request` -> `modules.request_router.execute_pipeline(raw)` + normalized 7-stage status array. Maps `ValidationError` messages to form fields.
- `POST /api/route` -> `modules.search_navigation.find_route(start, goal, graph_type, algorithm)` + auto policy explanation.
- `POST /api/route/compare` -> `modules.search_navigation.compare_algorithms(start, goal, graph_type)`.
- `GET /api/kb` -> `modules.logic_kb.view_kb()`.
- `POST /api/kb/query` -> `modules.logic_kb.answer_query(query)`.
- `POST /api/kb/fact` -> `modules.logic_kb.add_fact(fact)`.
- `POST /api/kb/reset` -> `modules.logic_kb.reset_kb()` + `view_kb()`.
- `POST /api/kb/truth-table` -> `modules.logic_kb.truth_table(expression)` + `extract_variables(expression)` + `horn_forward_chain` demo.
- `GET /api/scheduler/state` -> `modules.csp_scheduler.load_scenarios()`.
- `POST /api/scheduler/viva` -> `modules.csp_scheduler.solve_viva_scheduling(...)`.
- `POST /api/scheduler/compare` -> `solve_viva_scheduling` with `use_heuristics=True` and `False`.
- `POST /api/ann/predict` -> `modules.ann_priority.predict_priority_from_raw(raw_vector)`.
- `GET /api/ann/report` -> Cached evaluation on `train_val_test_split(..., seed=42)` test split using saved weights from `load_models()`, `confusion_matrix`, `per_class_precision_recall`, `accuracy_score`.
- `GET /api/scenarios` -> `data/sample_requests.json`.
- `POST /api/scenarios/run` -> Run one or all sample requests via `execute_pipeline`.
