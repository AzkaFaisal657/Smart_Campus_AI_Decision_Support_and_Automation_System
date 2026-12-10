# Report Helper — Smart Campus AI Decision Support and Automation System

Course: AL2002 Artificial Intelligence Lab, Fall 2026  
Authors: Azka (24F-3068), Noor (24F-3094)

Use this outline when assembling the Word submission report (code + screenshots). The final report is assembled manually; this file is a checklist and structure guide.

---

## 1. Project Overview

Suggested content:

- Project name and course/authors line.
- Goal: campus request handling with separated intelligence (intent → router → ANN / Logic / CSP / Search → final response).
- Five request types and three roles (`student`, `instructor`, `staff`).
- Pipelines (exact module names: `ANN`, `Logic_KB`, `CSP`, `Search`):
  - Navigation_Only → Search
  - Eligibility_Check → Logic_KB
  - Booking_or_Scheduling → Logic_KB → CSP → (optional Search)
  - Urgent_Service_Request → ANN → Logic_KB → CSP → (optional Search)
  - Full_Service_Request → ANN → Logic_KB → CSP → Search
- Hard rules: ANN = priority only; Logic = gatekeeper; CSP after Logic; route guidance diamond for Booking/Urgent.

---

## 2. Description of AI Concepts Used

Write one short subsection per module:

| Module | Concepts to explain |
|--------|---------------------|
| Input & Preprocessing | Validation, normalization, FEATURE_ORDER encoding, scaled ANN vector |
| ANN | Perceptron (7+bias, step, learning rule); MLP 7-4-3-4, ReLU, softmax, backprop |
| Logic / KB | Unification, forward/backward chaining, R1–R4, propositional truth tables |
| CSP | Variables/domains/constraints; MRV, DH, LCV, FC, AC-3; room booking + G1–G6 |
| Search | Unweighted BFS vs weighted A*/UCS; admissible scaled Euclidean heuristic (~1/3) |
| Integration | Router pipelines, rejection stages, final response templates |

---

## 3. Code Snippets

Paste key fragments (not entire files) for viva clarity:

- `config.py` — REQUEST / ROUTER / PRIORITY / LOGIC / CSP / SEARCH / FINAL templates
- `data/campus_graph.py` — nodes, edges, `heuristic_scale_factor`
- `modules/search_navigation.py` — A* / policy selector
- `modules/logic_kb.py` — unify + ask / UsesLab three-step proof
- `modules/csp_scheduler.py` — backtracking + nine viva constraints
- `modules/perceptron.py` / `mlp.py` — learning rule and architecture
- `modules/request_router.py` — pipeline stop on Logic rejection

---

## 4. Screenshots

### Sequence to run the program (for capturing screenshots)

```bash
pip install -r requirements.txt
python main.py
```

Recommended interactive path:

1. Start `python main.py` — capture main menu.
2. Menu **7** Search comparison — Hostel → AI_Lab, weighted.
3. Menu **5** Logic — view KB; query `UsesLab(DrKhan, Lab1)`; propositional demo.
4. Menu **6** CSP demo — Ali slot 2→3; G1–G6; no-solution case.
5. Menu **4** ANN — train/evaluate; show Perceptron vs MLP; critical sample high.
6. Menu **2** or **3** — sample / all demos for REQ201–REQ205, Sara rejection, roles, emergency, etc.
7. Optionally: `python tests/run_demo_scenarios.py` and `python tools/verify_all.py`.

### Screenshot checklist (every task)

**Search / Graph**

- [ ] Graph sanity: 13 nodes, 19 edges
- [ ] Heuristic scale ≈ 0.333 explanation / printout
- [ ] Hostel → AI_Lab A*: path Hostel–Cafeteria–Science_Block–AI_Lab, cost 6, steps 3
- [ ] Comparison table with all 9 algorithms
- [ ] Weighted vs unweighted Navigation_Only (REQ201 vs REQ309)

**Logic / KB**

- [ ] KB view showing R1–R4 (and extensions)
- [ ] Ali eligible / CanRequest AI_Lab_Support with proof
- [ ] Sara rejected with missing Completed(ProgrammingFundamentals) / R1
- [ ] UsesLab(DrKhan, Lab1) exact three-step explanation
- [ ] Propositional truth table demo (`~X & (Y | Z)`)
- [ ] Unauthorized role (e.g. staff + AI_Lab_Support)

**CSP**

- [ ] Nine G1–G6 constraints; solution with G4 < G3
- [ ] Heuristic stats (nodes / backtracks / pruned) with and without heuristics
- [ ] REQ203-style booking: preferred 2 → assigned slot 3 in AI_Lab
- [ ] Viva_Scheduling group request (e.g. G4)
- [ ] CSP no-solution (full room booked)

**ANN**

- [ ] Perceptron 7 weights + bias
- [ ] MLP architecture 7-4-3-4 with three bias vectors
- [ ] Training metrics / accuracy > 90%
- [ ] REQ205 final_priority = high
- [ ] Sara eligibility_claim true but Logic still rejects (ANN ran, permission denied)

**Pipelines / Integration**

- [ ] All 5 request types (Navigation, Eligibility, Booking, Urgent, Full)
- [ ] All 3 roles (student, instructor, staff)
- [ ] Emergency_Help → Medical_Center
- [ ] Route guidance on vs off for Booking/Urgent
- [ ] Logic rejection stops pipeline (no CSP/Search after)
- [ ] Final boxed APPROVED / REJECTED responses

**Validation / Safety**

- [ ] Bad role
- [ ] Unknown location
- [ ] Missing required field
- [ ] Slot 7 rejected
- [ ] Severity 15 rejected
- [ ] Search invalid node rejection
- [ ] Friendly messages, no traceback

**Verification / packaging**

- [ ] `python tests/test_modules.py` all PASS
- [ ] `python tools/verify_all.py` section-11 table all PASS
- [ ] Submission zip created: `dist/24F-3068_24F-3094_Project.zip`

**Web Interface (`python run_ui.py`)**

- [ ] Request page: REQ205 full pipeline approval with 7-stage timeline, ANN probabilities, Logic proof, CSP slot strip, and SVG route map
- [ ] Request page: REQ302 Logic_KB rejection showing ANN priority still computed but pipeline stopped at Logic_KB
- [ ] Request page: Eligibility_Check (`UsesLab(DrKhan, Lab1)`) entailed proof
- [ ] Map & Search Lab: Hostel → AI_Lab route with 9-algorithm comparison table and multi-route overlay
- [ ] Knowledge page: FOL query proof and Facts/Rules view
- [ ] Scheduler page: G1–G6 viva constraint graph and heuristics comparison table
- [ ] Responsive mobile view (390x844) with bottom navigation bar
