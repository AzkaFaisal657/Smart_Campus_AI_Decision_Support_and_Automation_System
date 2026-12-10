# Smart Campus AI Decision Support and Automation System
CLI decision-support system for a smart campus. Users submit structured requests; Input & Preprocessing validates them; the Request Router selects a pipeline; AI modules (ANN, Logic/KB, CSP, Search) run as needed; Final Response combines only the modules that ran.

## AI concepts per module

| Module | File(s) | AI concepts |
|--------|---------|-------------|
| Input & Preprocessing | `modules/input_preprocessing.py` | Validation, normalization, feature encoding for ANN |
| Request Router | `modules/request_router.py` | Pipeline control flow; stops on Logic rejection |
| ANN Priority | `perceptron.py`, `mlp.py`, `ann_*` | Perceptron learning rule; MLP backprop (7-4-3-4); softmax |
| Logic / KB | `modules/logic_kb.py` | FOL (unify, forward/backward chaining); propositional truth tables |
| CSP Scheduler | `modules/csp_scheduler.py` | Backtracking, MRV, DH, LCV, forward checking, AC-3 |
| Search / Navigation | `modules/search_navigation.py` | BFS, DFS, DLS, IDS, UCS, Bidirectional BFS, Greedy, A*, RBFS |
| Final Response | `modules/final_response.py` | Integration of module outputs into one decision |

Hard rules: ANN predicts priority only; Logic/KB is the gatekeeper; CSP never runs before Logic approval; not every request uses every module.

## Install

Requires Python 3.10+. The only third-party dependency is NumPy.

```bash
pip install -r requirements.txt
```

## How to run

```bash
python main.py
```

Main menu options: guided request form, sample JSON request, all demo scenarios, ANN tools, Logic tools, CSP demo, Search comparison, exit.

### Module / demo run order (recommended for viva & screenshots)

1. `python main.py` — interactive CLI  
2. Menu **7** — Search comparison (Hostel → AI_Lab)  
3. Menu **5** — Logic tools (KB view, UsesLab query, propositional demo)  
4. Menu **6** — CSP viva / booking demo  
5. Menu **4** — ANN train / evaluate / compare  
6. Menu **3** — run all demo scenarios  
7. Or non-interactively:

```bash
python tests/run_demo_scenarios.py
python tests/test_modules.py
python tools/verify_all.py
python tools/make_submission_zip.py
```

## Folder map

```
AI_project/
  main.py                 CLI entry point
  config.py               Templates, encodings, category→room map
  exceptions.py           Custom exception classes
  requirements.txt
  data/
    campus_graph.py       13 nodes, 19 edges, heuristics
    knowledge_base.json   FOL facts and rules R1–R14
    csp_scenarios.json    Bookings + G1–G6 viva constraints
    sample_requests.json  Demo request payloads
    ann_dataset.csv       Synthetic ANN training data
    ann_weights/          Saved Perceptron / MLP weights
  modules/                All AI and pipeline modules
  tests/                  Demos and assert-based tests
  tools/                  Submission zip + verification
  docs/                   Diagram notes, graph check, report helper
  dist/                   Generated submission zip (created by tools)
  run_ui.py               Web UI entry point (127.0.0.1:8765)
  ui/                     Pure-Python HTTP server, API adapter, and static SPA
```

## Web interface

Start the local web UI (binds to `127.0.0.1` only, uses Python standard library + existing modules):

```bash
python run_ui.py
# Optional flags:
python run_ui.py --port 8765 --no-browser
```

Pages (hash-routed):
- `#/request`: 3-step guided request form, sample loader, map picker, 7-stage pipeline timeline, and module result cards.
- `#/map`: Interactive schematic SVG campus map and Search Lab (Weighted/Unweighted, 9-algorithm comparison with route overlays).
- `#/knowledge`: FOL query evaluator with proofs, given/derived facts & rules R1–R14, and propositional truth table + Horn demo.
- `#/scheduler`: Room booking grid (Logic-gated) and G1–G6 viva constraint graph with heuristics comparison.
- `#/ann`: Hypothetical priority predictor and held-out test split evaluation report (confusion matrices + 7-4-3-4 diagram).
- `#/scenarios`: Run any or all of the 15 demo requests from `data/sample_requests.json`.
- `#/architecture`: Pipeline lifecycle diagram, hard rules, and glossary.

## Authors

- Azka — 24F-3068  
- Noor — 24F-3094  
