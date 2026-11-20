# Graph Verification — Campus Map

Course: AL2002 Artificial Intelligence Lab, Fall 2026  
Authors: Azka (24F-3068), Noor (24F-3094)

Source images: `reference/Campus Weighted Graph.png`, `reference/Campus UnWeighted Graph.png`.  
Authority: diagram images first, then brief PDF, then prompt.

## Nodes (13) — confirmed from Weighted Graph coordinates

| Node | Coordinates (x, y) | Confirmed from |
|------|--------------------|----------------|
| Main_Gate | (0, 4) | Weighted Graph |
| Parking | (2, 4) | Weighted Graph |
| Admin_Block | (3, 5) | Weighted Graph |
| Student_Services | (6, 5) | Weighted Graph |
| Exam_Hall | (8, 5) | Weighted Graph |
| Seminar_Room | (10, 4) | Weighted Graph |
| Library | (6, 2) | Weighted Graph |
| AI_Lab | (9, 2) | Weighted Graph |
| Science_Block | (7, 1) | Weighted Graph |
| Cafeteria | (4, 1) | Weighted Graph |
| Hostel | (2, 0) | Weighted Graph |
| Medical_Center | (1, 1) | Weighted Graph |
| Bus_Stop | (0, 1) | Weighted Graph |

All 13 names also appear on the Unweighted Graph image.

## Edges (19) — undirected

| # | Edge | Weight | Weighted image | Unweighted image |
|---|------|--------|----------------|------------------|
| 1 | Main_Gate — Bus_Stop | 1 | yes | yes |
| 2 | Main_Gate — Parking | 2 | yes | yes |
| 3 | Main_Gate — Admin_Block | 4 | yes | yes |
| 4 | Main_Gate — Hostel | 5 | yes | yes |
| 5 | Bus_Stop — Parking | 2 | yes | yes |
| 6 | Bus_Stop — Medical_Center | 2 | yes | yes |
| 7 | Medical_Center — Hostel | 3 | yes | yes |
| 8 | Hostel — Cafeteria | 2 | yes | yes |
| 9 | Parking — Science_Block | 3 | yes | yes |
| 10 | Exam_Hall — Seminar_Room | 1 | yes | yes |
| 11 | Exam_Hall — Science_Block | 3 | yes | yes |
| 12 | Seminar_Room — Science_Block | 2 | yes | yes |
| 13 | Student_Services — Library | 2 | yes | yes |
| 14 | Library — AI_Lab | 3 | yes | yes |
| 15 | Library — Cafeteria | 2 | yes | yes |
| 16 | AI_Lab — Science_Block | 1 | yes | yes |
| 17 | Cafeteria — Science_Block | 3 | yes | yes |
| 18 | Admin_Block — Student_Services | 1 | yes | yes |
| 19 | Admin_Block — Exam_Hall | 2 | yes | yes |

## Notes on image agreement

- The weighted image labels every edge weight; those weights match the prompt list exactly.
- The unweighted image shows the same campus adjacency without numeric labels. Node set matches.
- Visual proximity of Cafeteria and AI_Lab on the unweighted drawing can look like a direct link; the weighted diagram and the prompt both omit Cafeteria–AI_Lab. Code uses the confirmed 19-edge set (no Cafeteria–AI_Lab).
- Required check: Hostel → AI_Lab via A* is Hostel → Cafeteria → Science_Block → AI_Lab, cost 6, steps 3.

## Heuristic scale

Plain Euclidean distance is inadmissible (e.g. Bus_Stop–Main_Gate Euclidean ≈ 3 but cost 1).  
Minimum ratio of (edge cost / Euclidean length) over all edges ≈ 1/3.  
A* uses `h(n) = scale * euclidean(n, goal)` with that scale so the heuristic stays admissible and consistent.
