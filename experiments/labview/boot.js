const routes = {
  hunt: renderHunt,
  clock: renderClock,
  array: renderNetwork,
  clips: renderKeep,
  radar: renderRadar,
  log: renderLog,
};
function navigate() {
  const id = location.hash.slice(1);
  if (id === "content" && active) {
    by("content").focus();
    return;
  }
  const target = Object.hasOwn(routes, id) ? id : "hunt";
  if (active === target) return;
  const prior = active;
  silence();
  dispose();
  dispose = () => {};
  redraw = () => {};
  if (by("modal").open) by("modal").close();
  active = target;
  for (const a of document.querySelectorAll("[data-view]")) {
    if (a.dataset.view === active) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  routes[active]();
  if (prior) {
    window.scrollTo({ top: 0, behavior: "instant" });
    by("content").focus({ preventScroll: true });
  }
}
put(
  "tabs",
  Object.entries(tabs)
    .map(([k, name]) => `<a href="#${k}" data-view="${k}">${name}</a>`)
    .join(""),
);
put(
  "tools",
  Object.entries(tabs)
    .map(
      ([k, name]) =>
        `<a href="#${k}" data-view="${k}" title="${name}" aria-label="${name}">${icon(k, 21)}<span>${{ hunt: "Find time", clock: "Clock", array: "Array", clips: "Clips", radar: "Radars", log: "Notes" }[k]}</span></a>`,
    )
    .join(""),
);
put(
  "utilities",
  `<a href="${repo}" aria-label="Read the open-source repository" title="Open source">${icon("docs", 20)}</a><button id="readHelp" aria-label="Experiment guide" title="Guide">${icon("help", 20)}</button>`,
);
listen("readHelp", guide);
listen("dismiss", () => by("modal").close());
listen("credits", () =>
  dialog(
    "Data and software",
    `<p>Closure is an independent open-source project built with <a href="https://github.com/nazeeh111/QuartzLab">QuartzLab</a>. All computations in this view run in your tab. You can keep a downloaded copy and open it offline.</p>
 <h3>Real recordings</h3>
 <p>Credit the <a href="https://github.com/HamSCI/grape_analysis_demo/tree/9fccf34e76ebc1dea72dcf0b26b7c2fe6aaf0041">HamSCI Grape archive</a>, Kristina Collins and the Personal Space Weather Station volunteers. The May displays use <a href="https://github.com/HamSCI/HamSCI_DRF_Plot/tree/39f1fe733f0c5327c5d260680f7445c46582596c">HamSCI Digital RF Plot</a>, W2NAF and the Grape and WSPRDaemon teams. Thanks to the WWV, CHU and SuperDARN operators.</p>
 <p>The clip study uses <a href="https://github.com/jj1bdx/hamsci-202112-freqdata/tree/5c9d5be72f7a0df2a1b4e65dfe0a6d04396529a5">Tokyo Grape 1 measurements</a> by Kenji Rikitake, JJ1BDX (CC0). Relative strength is rounded to 0.2 dB. The five frequency scores are retained at published precision.</p>
 <p>The radar comparisons adapt the <a href="https://doi.org/10.5281/zenodo.22697960">SuperDARN MSTID index dataset</a> by N. A. Frissell (2026), under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. The selected measurement rows are rounded and paired by date. See the <a href="https://doi.org/10.1002/2015JA022168">methods paper</a> and <a href="https://github.com/nazeeh111/Closure/blob/main/NOTICE.md#radar-data">operator acknowledgments</a>.</p>
 <details><summary>SuperDARN acknowledgment</summary><p>${esc(data.credit)}</p></details>
 <h3>Models and maps</h3>
 <p>Map data from <a href="https://www.naturalearthdata.com/">Natural Earth</a>, public domain. The diagrams use grid centres and idealized paths. The solar estimate follows <a href="https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF">NOAA</a>. The wave map shows competing hypotheses.</p>
 <p>${source("NOTICE.md", "Data providers and acknowledgments ↗")} · ${source("LICENSE", "GPL v3 or later ↗")} · ${source("experiments/lab.py", "Build this page ↗")}</p>
 <details><summary>Geist font license</summary><pre>${by("font-license").innerHTML}</pre></details>`,
  ),
);
window.addEventListener("hashchange", navigate);
window.addEventListener("resize", () => {
  cancelAnimationFrame(timer);
  timer = requestAnimationFrame(() => redraw());
});
window.addEventListener("pagehide", () => {
  silence();
  if (active === "array" && networkState.running) by("animate").click();
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) silence();
});
navigate();
document.fonts.ready.then(redrawSoon);
