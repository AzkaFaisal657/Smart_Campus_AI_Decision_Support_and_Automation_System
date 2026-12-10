import { fetchGraph, fetchMeta, onServerConnectivityChange } from "./api.js";
import { icon } from "./icons.js";
import { renderAnnPage } from "./pages/ann.js";
import { renderArchitecturePage } from "./pages/architecture.js";
import { renderKnowledgePage } from "./pages/knowledge.js";
import { renderMapPage } from "./pages/map.js";
import { renderRequestPage } from "./pages/request.js";
import { renderScenariosPage } from "./pages/scenarios.js";
import { renderSchedulerPage } from "./pages/scheduler.js";
import { store } from "./store.js";

const ROUTES = [
  { id: "request", label: "Request", icon: "user", render: renderRequestPage },
  { id: "map", label: "Map", icon: "map-pin", render: renderMapPage },
  { id: "knowledge", label: "Knowledge", icon: "book", render: renderKnowledgePage },
  { id: "scheduler", label: "Scheduler", icon: "calendar-grid", render: renderSchedulerPage },
  { id: "ann", label: "ANN", icon: "network", render: renderAnnPage },
  { id: "scenarios", label: "Scenarios", icon: "play", render: renderScenariosPage },
  { id: "architecture", label: "Architecture", icon: "layers", render: renderArchitecturePage },
];

let cleanupCurrentPage = null;

/** Parse the active route id from window.location.hash. */
function getActiveRouteId() {
  const raw = (window.location.hash || "#/request").replace(/^#\/?/, "");
  const routeId = raw.split("?")[0] || "request";
  return ROUTES.some((r) => r.id === routeId) ? routeId : "request";
}

/** Render the top navigation bar and mobile bottom bar. */
function renderNav(activeId) {
  const topNav = document.getElementById("top-nav");
  const bottomNav = document.getElementById("bottom-nav");

  topNav.innerHTML = ROUTES.map(
    (r) => `
      <a class="nav-tab" href="#/${r.id}" aria-current="${r.id === activeId ? "page" : "false"}">
        ${icon(r.icon, 16)}
        <span>${r.label}</span>
      </a>
    `
  ).join("");

  const primaryMobile = ROUTES.slice(0, 4);
  const extraMobile = ROUTES.slice(4);
  const inExtra = extraMobile.some((r) => r.id === activeId);

  bottomNav.innerHTML =
    primaryMobile
      .map(
        (r) => `
      <a class="bottom-nav-item" href="#/${r.id}" aria-current="${r.id === activeId ? "page" : "false"}">
        ${icon(r.icon, 18)}
        <span>${r.label}</span>
      </a>
    `
      )
      .join("") +
    `<button type="button" class="bottom-nav-item ${inExtra ? "is-active" : ""}" id="mobile-more-btn" aria-expanded="false">
      ${icon("more", 18)}
      <span>More</span>
    </button>`;

  document.getElementById("mobile-more-btn")?.addEventListener("click", () => {
    const modalRoot = document.getElementById("modal-root");
    modalRoot.innerHTML = `
      <div class="more-menu-backdrop" id="more-backdrop">
        <div class="more-menu-sheet" role="dialog" aria-label="More pages">
          ${extraMobile
            .map(
              (r) => `
            <a class="more-menu-item" href="#/${r.id}" aria-current="${r.id === activeId ? "page" : "false"}">
              ${icon(r.icon, 18)}
              <span>${r.label}</span>
            </a>
          `
            )
            .join("")}
        </div>
      </div>
    `;
    modalRoot.querySelector("#more-backdrop")?.addEventListener("click", () => {
      modalRoot.innerHTML = "";
    });
  });
}

/** Render the active route into #main-content. */
function renderRoute() {
  const activeId = getActiveRouteId();
  renderNav(activeId);

  if (typeof cleanupCurrentPage === "function") {
    cleanupCurrentPage();
    cleanupCurrentPage = null;
  }

  const mainEl = document.getElementById("main-content");
  const route = ROUTES.find((r) => r.id === activeId) || ROUTES[0];
  cleanupCurrentPage = route.render(mainEl) || null;
}

/** Bootstrap the application by loading /api/meta and /api/graph. */
async function bootstrap() {
  const brandIcon = document.getElementById("brand-icon");
  if (brandIcon) brandIcon.innerHTML = icon("building", 22);

  onServerConnectivityChange((offline) => {
    const slot = document.getElementById("server-banner-slot");
    if (!slot) return;
    if (offline) {
      slot.style.display = "block";
      slot.innerHTML = `
        <div class="banner banner-danger" role="alert">
          <span>Cannot reach the server. Check that <code>run_ui.py</code> is still running.</span>
        </div>
      `;
    } else {
      slot.style.display = "none";
      slot.innerHTML = "";
    }
  });

  try {
    const [meta, graph] = await Promise.all([fetchMeta(), fetchGraph()]);
    store.meta = meta;
    store.graph = graph;
    if (!window.location.hash) {
      window.location.hash = "#/request";
    }
    window.addEventListener("hashchange", renderRoute);
    renderRoute();
  } catch (err) {
    const mainEl = document.getElementById("main-content");
    mainEl.innerHTML = `
      <div class="banner banner-danger" role="alert">
        <span>${err.message}</span>
      </div>
    `;
  }
}

bootstrap();
