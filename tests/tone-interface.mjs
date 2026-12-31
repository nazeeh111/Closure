// Exercise the exported, offline controller without a browser dependency.
// A small event harness checks text, data and decisions. It cannot verify layout.
import fs from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const html = fs.readFileSync("docs/tones.html", "utf8");
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)].map((m) => m[2]);
assert.equal(scripts.length, 4);
const handlers = new Map(),
  elements = new Map();
const rects = [];
function element(id) {
  if (!elements.has(id)) {
    elements.set(id, {
      id,
      innerHTML: "",
      textContent: "",
      dataset: {},
      style: {},
      hidden: false,
      clientHeight: 218,
      clientWidth: 480,
      classList: { toggle() {} },
      focus() {},
      showModal() {
        this.open = true;
      },
      close() {
        this.open = false;
      },
      addEventListener(name, fn) {
        this[name + "Event"] = fn;
      },
      setAttribute(k, v) {
        this[k] = v;
      },
      removeAttribute(k) {
        delete this[k];
      },
      getContext() {
        return new Proxy(
          {
            fillRect(...args) {
              assert.ok(args.every(Number.isFinite));
              rects.push(args);
            },
          },
          { get: (o, p) => o[p] ?? (() => {}) },
        );
      },
    });
  }
  return elements.get(id);
}
element("seed").textContent = scripts[0];
element("licenses").textContent = scripts[1];
const pages = ["change", "paths", "timing", "fit", "details"].map((tab) => ({
  ...element(tab),
  dataset: { tab },
}));
let saved;
const document = {
  getElementById: element,
  querySelectorAll: (selector) => (selector === "[data-tab]" ? pages : []),
  querySelector: () => null,
  createElement: () => ({ click() {} }),
  addEventListener(name, fn) {
    handlers.set(name, fn);
  },
};
const drawing = {
  location: { hash: "#w2naf", pathname: "/tones.html", search: "" },
  history: { replaceState() {} },
  window: { scrollTo() {}, addEventListener() {} },
  document,
  devicePixelRatio: 1,
  Blob,
  URL: {
    createObjectURL(data) {
      saved = data;
      return "blob:test";
    },
    revokeObjectURL() {},
  },
  setTimeout() {},
};
const context = vm.createContext(drawing);
for (const s of scripts.slice(2)) vm.runInContext(s, context);
const display = () => element("pane").innerHTML.replaceAll(/\s+/g, " ");
const press = (dataset) => handlers.get("click")({ target: { closest: () => ({ dataset }) } });
const change = (id, value) => handlers.get("change")({ target: { id, value } });
assert.match(display(), /6\.429/);
assert.match(display(), /31\.443°/);
assert.match(display(), /1 of the first five/);
press({ act: "tone", i: "-2000" });
assert.match(display(), /4\.846/);
press({ act: "tone", i: "3000" });
assert.match(display(), /4\.796/);
press({ act: "reset" });
change("guard", "3");
assert.match(display(), /2\.934/);
press({ act: "reset" });
change("auto", "1");
assert.match(display(), /6\.417/);
assert.match(display(), /2 of the first five/);
press({ act: "level", i: "9" });
assert.match(display(), /Insufficient data/);
press({ tab: "timing" });
assert.equal(rects.length, 1089);
assert.match(element("scenario").innerHTML, /1 \/ 5/);
press({ act: "jump" });
assert.equal(element("shift").value, 9);
assert.match(element("scenario").innerHTML, /2 \/ 5/);
change("metric", "3");
press({ act: "jump" });
assert.equal(element("shift").value, -57);
assert.match(element("scenario").innerHTML, /0 \/ 5/);
press({ tab: "fit" });
assert.match(display(), /46\.08–46\.09%/);
assert.match(display(), /23\.33–23\.34%/);
press({ act: "load", i: "1" });
assert.match(display(), /0\.240/);
press({ act: "load", i: "2" });
assert.match(display(), /One overall gain can fit/);
assert.equal(element("timingTab").hidden, true);
press({ act: "load", i: "0" });
press({ tab: "paths" });
assert.match(display(), /1\.778×/);
assert.match(display(), /5\.607×/);
assert.doesNotMatch(display(), /19\.356/);
press({ act: "channel", i: "-5" });
assert.match(display(), /Equal amplitudes fit/);
press({ act: "reveal" });
assert.match(display(), /0\.453/);
press({ act: "channel", i: "0" });
assert.match(display(), /19\.356/);
assert.match(display(), /9\.285×/);
assert.match(display(), /Only one omission works/);
assert.match(display(), /13\.566×/);
press({ act: "budget", i: "750" });
assert.match(display(), /No single omission works/);
press({ act: "budget", i: "1000" });
assert.match(display(), /Several omissions work/);
press({ act: "unit", i: "1" });
assert.match(display(), /Only one omission works/);
press({ act: "omit", i: "2" });
assert.match(display(), /1\.1943–1\.1944/);
element("save").onclick();
const outcome = JSON.parse(await saved.text()).path_exercise;
assert.equal(outcome.measurements.length, 3);
assert.equal(outcome.basis, "guard");
assert.equal(outcome.omission_results.single.find((r) => r.k === 0).state, "Fits");
press({ act: "load", i: "1" });
assert.equal(element("pathsTab").hidden, true);
press({ act: "load", i: "0" });
press({ tab: "details" });
assert.match(display(), /744931 to 748981/);
element("save").onclick();
const q = JSON.parse(await saved.text());
assert.equal(q.report.rows[0].result.gain.spread_mdb, 6429);
assert.equal(q.source, "w2naf");
assert.equal(q.measurement.steps.length, 10);
console.log(
  "PASS exported controller, omissions, guards, automatic alignment, two reversals, limits, reference and save",
);
