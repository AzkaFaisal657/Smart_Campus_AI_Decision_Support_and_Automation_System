# Diagram Notes — Smart Campus AI Decision Support and Automation System

Course: AL2002 Artificial Intelligence Lab, Fall 2026  
Authors: Azka (24F-3068), Noor (24F-3094)

This document summarizes each file in `reference/` and how the code implements it.

## Master AI Diagram.png

Shows the end-to-end lifecycle: User Request → Input & Preprocessing → Request Router → AI modules → Final Response / Reject.

Pipelines visible in the diagram:
- Navigation_Only → Search → Final Response
- Eligibility_Check → Logic / KB → Final Response
- Booking_or_Scheduling → Logic → Eligible? → CSP → Route guidance? → Search (optional)
- Urgent_Service_Request → ANN → Logic → Eligible? → CSP → Route guidance? (optional Search)
- Full_Service_Request → ANN → Logic → Eligible? → CSP → Search always

Hard rules reflected in code (`modules/request_router.py`, `modules/ann_priority.py`, `modules/logic_kb.py`):
- ANN predicts priority only; never approves or rejects.
- Logic / KB is the gatekeeper; rejection stops the pipeline.
- CSP never runs before Logic approval.

Note: image text may appear as "AHP" / "Perception"; the brief and prompt mean ANN / Perceptron.

## Binnary Classifier.png (Perceptron)

Single-layer binary classifier:
- Inputs (fixed order): Role, RequestType, Severity, TimeSensitivity, CrowdLevel, Distance, Eligibility
- Seven weights w1–w7 plus bias b
- Weighted sum + step activation → Urgent? {0,1}

Implemented in `modules/perceptron.py`.

## MTP Classifier.png (MLP)

Feedforward network 7 → 4 → 3 → 4:
- Hidden layer 1: 4 neurons with bias_h1
- Hidden layer 2: 3 neurons with bias_h2
- Output: Urgent, High, Normal, Low with bias_out

Implemented in `modules/mlp.py`. Feature order in code follows `FEATURE_ORDER` in `config.py` (Role … Eligibility), matching the Perceptron diagram and the prompt.

## FoL.png

First-order rules and facts:
- R1: Student(x) ∧ Completed(x, ProgrammingFundamentals) ⇒ Eligible(x, AI)
- R2: Teaches(x, AI) ⇒ Instructor(x, AI)
- R3: Enrolled(x, AI) ⇒ UsesLab(x, Lab1)
- R4: Instructor(x, AI) ⇒ UsesLab(x, Lab1)

Initial facts: Teaches(DrKhan, AI), Enrolled(Ali, AI), Student(Sara), Student(Ali), Completed(Ali, ProgrammingFundamentals).

Derived: Instructor(DrKhan, AI), UsesLab(DrKhan, Lab1), UsesLab(Ali, Lab1), Eligible(Ali, AI). Sara has no Completed fact → rejection demo.

Implemented in `data/knowledge_base.json` and `modules/logic_kb.py`.

## CSP Rules.png

Six viva groups G1–G6 with nine constraints:
- ≠ : G1-G2, G1-G4, G2-G4, G3-G5, G3-G6, G5-G6
- ≠ examiner clash: G1-G3
- ≠ supervisor clash: G2-G5
- precedence: G4 < G3 (G4 earlier than G3)

Implemented in `modules/csp_scheduler.py` Scenario B and `data/csp_scenarios.json`.

## Campus Weighted Graph.png

13 nodes with (x, y) coordinates and 19 weighted undirected edges. Used for UCS / A* / Greedy / RBFS and distance features. See `docs/GRAPH_VERIFICATION.md` and `data/campus_graph.py`.

## Campus UnWeighted Graph.png

Same 13 campus locations; edges used as unit-cost hop graph for BFS (and comparison demos). Same adjacency as the weighted graph (19 edges). See `docs/GRAPH_VERIFICATION.md`.

## Screenshot 2026-11-18 013209.png

Student work division plan (Search, Logic+CSP, ANN → Final Integration). Informational only; the integrated CLI covers all modules.

## Smart_Campus_AI_Decision_Support_and_Automation_System_Fall2026_SE.pdf

Official brief: objectives, module roles, rubrics (100 marks), roles (student / instructor / staff optional), request types, routing philosophy, submission format. Staff is fully implemented per the prompt.
