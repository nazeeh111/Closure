// A controller harness for the real published file and optional local report files.
import fs from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";
function session(file, hash = "") {
  const text = fs.readFileSync(file, "utf8");
  assert.equal(text.match(/<script/g).length, 4);
  assert.match(text, /connect-src 'none'/);
  assert.doesNotMatch(text, /(?:<script[^>]+src=|<iframe|fetch\(|XMLHttpRequest|import\s*\()/);
  const blocks = [...text.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  const elements = new Map(),
    events = {};
  const element = (id) => {
    if (!elements.has(id))
      elements.set(id, {
        id,
        hidden: false,
        open: false,
        innerHTML: "",
        textContent: "",
        dataset: {},
        classList: { toggle() {} },
        setAttribute() {},
        removeAttribute() {},
        select() {},
        focus() {},
        close() {
          this.open = false;
        },
        showModal() {
          this.open = true;
        },
      });
    return elements.get(id);
  };
  element("seed").textContent = blocks[0];
  element("licenses").textContent = blocks[1];
  const document = {
    getElementById: element,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener(name, fn) {
      events[name] = fn;
    },
  };
  vm.runInNewContext(
    blocks[2] + "\n" + blocks[3],
    { document, location: { hash } },
    { timeout: 8000 },
  );
  const click = (dataset) =>
    events.click({
      target: {
        closest() {
          return { dataset };
        },
      },
    });
  return {
    data: JSON.parse(blocks[0]),
    get: element,
    pane: () => element("pane").innerHTML,
    click: (act, i) => click({ act, i: i === undefined ? i : String(i) }),
    tab: (tab) => click({ tab }),
    change: (target) => events.change({ target: { dataset: {}, ...target } }),
  };
}
const view = session("docs/trace.html");
assert.match(view.pane(), /73 signs/);
assert.match(view.pane(), /Shorter range/);
assert.doesNotMatch(view.pane(), /10 km shorter/);
view.click("reveal");
assert.match(view.pane(), /10 km shorter/);
assert.match(view.pane(), /Correct/);
view.click("mode", "weight");
assert.match(view.pane(), /Favors longer/);
view.click("proof");
assert.match(view.get("dialogBody").innerHTML, /21 of 73/);
view.click("forward");
assert.doesNotMatch(view.pane(), /Hide measurement/);
view.tab("results");
assert.match(view.pane(), /241\/341/);
view.tab("recover");
assert.match(view.pane(), /61\/100/);
view.click("preset", "swap");
assert.match(view.pane(), /60\/100/);
assert.match(view.pane(), /Pass/);
view.click("preset", "all");
assert.match(view.pane(), /66\/102/);
view.change({ dataset: { slot: "150" }, checked: false });
assert.match(view.pane(), /65\/101/);
view.tab("results");
assert.match(view.pane(), /58\/89/);
view.click("inspectday", 3);
assert.match(view.pane(), /7 Apr/);
view.tab("sweep");
assert.match(view.pane(), /23 of 32/);
view.click("measure", 1);
assert.match(view.pane(), /24 of 32/);
view.click("absent");
assert.match(view.pane(), /24 of 31/);
view.click("undo");
assert.match(view.pane(), /24 of 32/);
view.change({ id: "wrong", value: "2" });
view.click("witness", 1);
assert.match(view.pane(), /32 of 32/);
view.click("undo");
assert.match(view.pane(), /<option selected>2/);
view.click("import");
view.get("paste").value = "frequency_hz,sign\n4,?\n4,+1";
view.click("accept");
assert.match(view.get("feedback").textContent, /Repeated/);
view.get("paste").value = fs.readFileSync("examples/sweeps/partial.csv", "utf8");
view.click("accept");
assert.match(view.pane(), /Pasted sweep/);
assert.match(session("docs/trace.html", "#tromso").pane(), /04:00 UTC/);
assert.match(session("docs/trace.html", "#recover").pane(), /61\/100/);
for (const path of process.argv.slice(2)) {
  const local = session(path);
  assert.ok(local.get("recoverTab").hidden);
  const c = local.data.cases[0];
  assert.equal(local.data.cases.length, 1);
  assert.ok(!c.registered);
  local.click("reveal");
  local.tab("results");
  assert.match(local.pane(), /Local replay/);
  if (c.code === "TR169") assert.match(local.pane(), /58\/89/);
  if (c.code === "DEMO1") assert.match(local.pane(), /2\/2/);
}
console.log(
  "PASS single-file sweep controls, teaching examples, gap swaps and",
  process.argv.slice(2).length,
  "local report(s)",
);
