# Smart Campus UI Notes

## Design Tokens (`ui/static/css/tokens.css`)
- **Surface & Text**: `--bg-page` (`#EEF0F3`), `--bg-surface` (`#FFFFFF`), `--bg-subtle` (`#F7F8FA`), `--border` (`#DDE1E6`), `--text` (`#1B2430`), `--text-muted` (`#535E6D`).
- **Brand & Route**: `--primary` (`#0B5CA8`), `--primary-hover` (`#094A87`), `--primary-soft` (`#E6F0FA`), `--route` (`#F0525A`), `--route-text` (`#B82E36`).
- **Status**: `--success` (`#187735`), `--warning` (`#995800`), `--danger` (`#C62828`) with matching soft tints.
- **Typography & Spacing**: System font stack (`12, 14, 16, 20, 24, 32px`), tabular numerals (`.tabular`), `4px` spacing grid (`4, 8, 12, 16, 24, 32, 48px`), `8px` / `12px` / pill radii.

## Component Inventory (`ui/static/js/components/` & `ui/static/js/map/`)
- `campusMap.js`: Pure-SVG schematic 13-node / 19-edge campus map with pan/zoom, keyboard navigation, non-overlapping label placement, cumulative cost pills, and multi-algorithm comparison overlays.
- `pipelineTimeline.js`: 7-stage accessible ordered list (`Preprocessing`, `Router`, `ANN`, `Logic_KB`, `CSP`, `Search`, `Final`).
- `resultView.js`: Shared pipeline result view with decision banner, module cards, copy-as-text, and JSON download.
- `stepper.js`, `segmented.js`, `modal.js`, `toast.js`: Reusable form and feedback controls.

## API Endpoints (`ui/api.py` & `ui/server.py`)
- `GET /api/meta`, `GET /api/graph`, `GET /api/kb`, `GET /api/scheduler/state`, `GET /api/ann/report`, `GET /api/scenarios`
- `POST /api/request`, `POST /api/route`, `POST /api/route/compare`, `POST /api/kb/query`, `POST /api/kb/fact`, `POST /api/kb/reset`, `POST /api/kb/truth-table`, `POST /api/scheduler/viva`, `POST /api/scheduler/compare`, `POST /api/ann/predict`, `POST /api/scenarios/run`

## Accessibility Measures
- Semantic landmarks (`header`, `nav`, `main`, `section`), skip link, `aria-live` result banners, focus-trapping modal dialogs, keyboard-navigable SVG map nodes (Tab, Enter/Space, Arrow keys, Escape), WCAG 2.2 AA contrast, and `prefers-reduced-motion` support.

## Recommended Screenshots (`docs/ui_screenshots/`)
1. `request-req205-desktop.png` (1440x900) — Full pipeline approval result for REQ205
2. `request-req302-rejection.png` (1440x900) — Logic_KB rejection after ANN priority prediction
3. `map-compare-overlay.png` (1440x900) — Map & Search Lab with multi-algorithm overlay
4. `knowledge-proof.png` (1440x900) — FOL query proof view
5. `scheduler-viva-graph.png` (1440x900) — G1–G6 viva constraint graph and heuristics comparison
6. `mobile-map-390.png` (390x844) — Responsive mobile layout with bottom navigation
