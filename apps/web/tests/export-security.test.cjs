const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const ts = require("typescript");
const React = require("react");

function explorer(reviewerKey, exportError = null, options = {}) {
  let stateIndex = 0, refIndex = 0, effectIndex = 0;
  const states = [], refs = [], effects = [];
  let pendingEffects = [];
  const calls = [];
  const reviewCalls = [], taskCalls = [];
  const fixtureTasks = options.tasks ?? [{ task_id: "run_t1", run_id: "run", task_type: "counting", difficulty: 1, question: "How many?", family: "manufacturing_defects", validation_status: "accepted" }];
  const Drawer = () => null;
  const react = {
    ...React,
    useState(initial) {
      const index = stateIndex++;
      if (!(index in states)) states[index] = index === 0
        ? fixtureTasks
        : initial;
      return [states[index], value => { states[index] = typeof value === "function" ? value(states[index]) : value; }];
    },
    useRef(initial) {
      const index = refIndex++;
      return refs[index] ||= { current: initial };
    },
    useEffect(callback, dependencies) {
      if (!options.effects) return;
      const index = effectIndex++;
      const previous = effects[index];
      if (!previous || dependencies.some((value, position) => value !== previous.dependencies[position])) {
        pendingEffects.push(() => {
          previous?.cleanup?.();
          effects[index] = { dependencies, cleanup: callback() };
        });
      }
    },
    useMemo: (calculate) => calculate(),
  };
  const filename = path.resolve(__dirname, "../components/ExplorerView.tsx");
  const compiled = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText;
  const loaded = { exports: {} };
  const load = (name) => {
    if (name === "react") return react;
    if (name === "lucide-react") return new Proxy({}, { get: () => () => null });
    if (name === "./ReviewerDrawer") return { __esModule: true, default: Drawer };
    if (name === "../lib/api") return {
      fetchRunTasks: async (...args) => { taskCalls.push(args); return options.loadTasks ? options.loadTasks(...args) : fixtureTasks; },
      fetchTaskReview: async (...args) => {
        reviewCalls.push(args);
        if (options.reviewError) throw options.reviewError;
        return options.review ? options.review(...args) : {};
      },
      getTaskImageUrl: () => "/fixture.png",
      downloadDatasetExport: async (...args) => {
        calls.push(args);
        if (exportError) throw exportError;
      },
    };
    return require(name);
  };
  new Function("require", "module", "exports", compiled)(
    load, loaded, loaded.exports,
  );
  let props = {
    selectedRunId: "run", reviewerKey, onOpenGenerator() {}, onUpdateReviewerKey() {},
  };
  const view = { calls, reviewCalls, taskCalls, buttons: [], dialogs: [], alerts: [], nodes: [], cards: [], statuses: [] };
  view.flush = async () => { await new Promise(resolve => setImmediate(resolve)); return view.render(); };
  view.render = (updatedProps = {}) => {
    props = { ...props, ...updatedProps };
    stateIndex = refIndex = effectIndex = 0;
    pendingEffects = [];
    view.buttons = [];
    view.dialogs = [];
    view.alerts = [];
    view.nodes = []; view.cards = []; view.statuses = [];
    const visit = (node) => {
      if (Array.isArray(node)) return node.forEach(visit);
      if (!React.isValidElement(node)) return;
      view.nodes.push(node);
      if (node.type === "button") view.buttons.push(node);
      if (node.props.role === "alertdialog" || node.props.role === "dialog") view.dialogs.push(node);
      if (node.props.role === "alert") view.alerts.push(node);
      if (node.props.role === "status") view.statuses.push(node);
      if (node.props.role === "button") view.cards.push(node);
      if (node.type === Drawer) view.drawer = node.props;
      visit(node.props.children);
    };
    view.tree = loaded.exports.default(props);
    visit(view.tree);
    pendingEffects.forEach(run => run());
    return view;
  };
  return view.render();
}

function text(node) {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(text).join(" ").replace(/\s+/g, " ").trim();
  return React.isValidElement(node) ? text(node.props.children) : "";
}

for (const reviewerKey of ["", "incorrect-test-key", "authorized-test-key"]) {
  for (const [label, format] of [["Sanitized JSONL", "jsonl"], ["Columnar format", "parquet"], ["Verified ZIP", "jsonl"]]) {
    test(`public ${label} stays public with ${reviewerKey ? "an active " + reviewerKey.split("-")[0] + " key" : "no key"}`, async () => {
      const view = explorer(reviewerKey);
      const button = view.buttons.find((item) => text(item).includes(label));
      assert.ok(button, `Public export action ${label} exists`);
      await button.props.onClick();
      assert.equal(view.calls.length, 1);
      assert.equal(view.calls[0][0], "run");
      assert.equal(view.calls[0][1], false, "Public actions must never request private answers");
      assert.equal(view.calls[0][2], format);
      assert.equal(view.calls[0].length, 3, "Public actions must not pass a reviewer credential");
      view.render();
      assert.equal(view.dialogs.length, 0);
    });
  }
}

for (const format of ["JSONL", "Parquet"]) {
  for (const confirmed of [false, true]) {
    test(`reviewer ${format} requires explicit confirmation (${confirmed ? "accepted" : "cancelled"})`, async () => {
      const view = explorer("authorized-test-key");
      const button = view.buttons.find((item) => new RegExp(`reviewer.*${format}`, "i").test(text(item)));
      assert.ok(button, `An explicitly labelled Reviewer ${format} action exists`);
      button.props.onClick({ currentTarget: { focus() {} } });
      view.render();
      assert.equal(view.calls.length, 0, "Opening confirmation must send no HTTP");
      assert.equal(view.dialogs.length, 1);
      const warning = text(view.dialogs[0]);
      assert.match(warning, /private|privileged/i);
      assert.match(warning, /answer keys/i);
      assert.match(warning, /masks/i);
      assert.match(warning, /annotations/i);
      assert.match(warning, /rejected/i);
      assert.match(warning, /run/);
      assert.match(warning, new RegExp(format));
      const action = view.buttons.find(item => text(item) === (confirmed ? `Download reviewer ${format}` : "Cancel"));
      assert.ok(action);
      await action.props.onClick();
      view.render();
      assert.equal(view.dialogs.length, 0);
      assert.equal(view.calls.length, confirmed ? 1 : 0);
      if (confirmed) {
        assert.deepEqual(view.calls[0], ["run", true, format.toLowerCase(), "authorized-test-key"]);
      }
    });
  }
}

test("reviewer export actions are unavailable without a reviewer key", () => {
  const view = explorer("");
  assert.equal(view.buttons.filter((item) => /reviewer.*(?:JSONL|Parquet)/i.test(text(item)) && !item.props.disabled).length, 0);
});

test("rejected reviewer authorization reports the error without a public fallback", async () => {
  const view = explorer("incorrect-test-key", new Error("HTTP 403: Reviewer authorization required"));
  const button = view.buttons.find((item) => /reviewer.*JSONL/i.test(text(item)));
  button.props.onClick({ currentTarget: { focus() {} } });
  view.render();
  assert.equal(view.calls.length, 0);
  await view.buttons.find(item => text(item) === "Download reviewer JSONL").props.onClick();
  view.render();
  assert.deepEqual(view.calls, [["run", true, "jsonl", "incorrect-test-key"]]);
  assert.equal(view.alerts.length, 1);
  assert.match(text(view.alerts[0]), /403/);
});

test("opening sends no HTTP and confirmation preserves the displayed run and format", async () => {
  const view = explorer("authorized-test-key");
  view.buttons.find(item => text(item) === "Reviewer Parquet").props.onClick({ currentTarget: { focus() {} } });
  view.render({ selectedRunId: "different-run" });
  assert.equal(view.calls.length, 0);
  assert.equal(view.dialogs.length, 1);
  assert.match(text(view.dialogs[0]), /Run run Format Parquet/);
  assert.doesNotMatch(text(view.dialogs[0]), /different-run/);
  await view.buttons.find(item => text(item) === "Download reviewer Parquet").props.onClick();
  assert.deepEqual(view.calls, [["run", true, "parquet", "authorized-test-key"]]);
});

test("Escape cancellation sends no HTTP and removes the confirmation", () => {
  const view = explorer("authorized-test-key");
  view.buttons.find(item => text(item) === "Reviewer JSONL").props.onClick({ currentTarget: { focus() {} } });
  view.render();
  view.dialogs[0].props.onCancel();
  view.render();
  assert.equal(view.dialogs.length, 0);
  assert.equal(view.calls.length, 0);
});

test("double confirmation sends exactly one authorized request", async () => {
  const view = explorer("authorized-test-key");
  view.buttons.find(item => text(item) === "Reviewer JSONL").props.onClick({ currentTarget: { focus() {} } });
  view.render();
  const confirm = view.buttons.find(item => text(item) === "Download reviewer JSONL");
  await Promise.all([confirm.props.onClick(), confirm.props.onClick()]);
  assert.deepEqual(view.calls, [["run", true, "jsonl", "authorized-test-key"]]);
});

test("clearing the reviewer key before confirmation prevents a private request", async () => {
  const view = explorer("authorized-test-key");
  view.buttons.find(item => text(item) === "Reviewer JSONL").props.onClick({ currentTarget: { focus() {} } });
  view.render({ reviewerKey: "" });
  const confirm = view.buttons.find(item => text(item) === "Download reviewer JSONL");
  assert.equal(confirm.props.disabled, true);
  await confirm.props.onClick();
  assert.equal(view.calls.length, 0);
});

test("changing the reviewer key before confirmation only uses the current private credential", async () => {
  const view = explorer("authorized-test-key");
  view.buttons.find(item => text(item) === "Reviewer JSONL").props.onClick({ currentTarget: { focus() {} } });
  view.render({ reviewerKey: "replacement-test-key" });
  await view.buttons.find(item => text(item) === "Download reviewer JSONL").props.onClick();
  assert.deepEqual(view.calls, [["run", true, "jsonl", "replacement-test-key"]]);
});

test("public download errors appear inline without a credential or private fallback", async () => {
  const view = explorer("authorized-test-key", new Error("HTTP 500: Export unavailable"));
  await view.buttons.find(item => text(item).includes("Sanitized JSONL")).props.onClick();
  view.render();
  assert.deepEqual(view.calls, [["run", false, "jsonl"]]);
  assert.equal(view.alerts.length, 1);
  assert.match(text(view.alerts[0]), /500/);
});

const workflowTasks = [
  { task_id: "accepted-1", run_id: "run", task_type: "counting", difficulty: 1, question: "How many marks?", family: "manufacturing_defects", validation_status: "accepted",
    validation_summary: { accepted: true, checks_passed: 3, checks_total: 3, rejection_codes: [], details: "PRIVATE-CANARY" } },
  { task_id: "rejected-5", run_id: "run", task_type: "spatial", difficulty: 5, question: "Which region?", family: "manufacturing_defects", validation_status: "rejected",
    validation_summary: { accepted: false, checks_passed: 2, checks_total: 3, rejection_codes: ["contrast"], oracle_inputs: "PRIVATE-CANARY" } },
];

test("status filters show persisted counts, safe summaries, and preserve export scope", async () => {
  const view = explorer("authorized-test-key", null, { tasks: workflowTasks });
  assert.equal(view.cards.length, 2);
  assert.match(text(view.cards[0]), /Accepted Validation: 3\s*\/\s*3 checks passed/);
  assert.match(text(view.cards[1]), /Rejected Validation: 2\s*\/\s*3 checks passed\. Failed checks: contrast/);
  assert.doesNotMatch(text(view.tree), /PRIVATE-CANARY|oracle_inputs|reference_answer/);
  view.buttons.find(item => /^Rejected\s*\(\s*1\s*\)$/.test(text(item))).props.onClick();
  view.render();
  assert.equal(view.cards.length, 1);
  assert.match(text(view.cards[0]), /rejected-5/);
  await view.buttons.find(item => text(item).includes("Sanitized JSONL")).props.onClick();
  assert.deepEqual(view.calls, [["run", false, "jsonl"]]);
  view.buttons.find(item => /^Accepted\s*\(\s*1\s*\)$/.test(text(item))).props.onClick();
  view.render();
  assert.equal(view.cards.length, 1);
  assert.match(text(view.cards[0]), /accepted-1/);
});

test("category, difficulty, search and reset combine without inventing matches", () => {
  const view = explorer("", null, { tasks: workflowTasks });
  view.nodes.find(item => item.props["aria-label"] === "Question category").props.onChange({ target: { value: "spatial" } });
  view.render();
  assert.equal(view.cards.length, 1);
  view.buttons.find(item => item.props["aria-label"] === "Difficulty level 1").props.onClick();
  view.render();
  assert.equal(view.cards.length, 0);
  assert.match(text(view.tree), /No tasks match these filters/);
  view.buttons.find(item => text(item) === "Reset filters").props.onClick();
  view.render();
  assert.equal(view.cards.length, 2);
  view.nodes.find(item => item.props["aria-label"] === "Search tasks").props.onChange({ target: { value: "  REJECTED-5  " } });
  view.render();
  assert.equal(view.cards.length, 1);
  assert.match(text(view.cards[0]), /rejected-5/);
});

test("missing validation records show unavailable rather than fabricated checks", () => {
  const view = explorer("");
  assert.match(text(view.cards[0]), /Validation summary unavailable/);
});

test("empty and all-rejected runs explain public export availability", () => {
  const empty = explorer("authorized-test-key", null, { tasks: [] });
  assert.match(text(empty.tree), /No tasks in this run yet/);
  const rejected = explorer("authorized-test-key", null, { tasks: [workflowTasks[1]] });
  assert.equal(rejected.buttons.find(item => text(item).includes("Sanitized JSONL")).props.disabled, true);
  assert.equal(rejected.buttons.find(item => text(item) === "Reviewer JSONL").props.disabled, false);
  assert.match(text(rejected.tree), /No accepted tasks are available for public download/);
});

for (const reviewerKey of ["", "wrong-key", "authorized-test-key"]) {
  test(`public rejected inspection stays available with ${reviewerKey || "no key"}`, () => {
    const view = explorer(reviewerKey, null, { tasks: workflowTasks });
    view.cards.find(item => /rejected-5/.test(item.props["aria-label"])).props.onClick();
    view.render();
    assert.equal(view.drawer.isOpen, true);
    assert.equal(view.drawer.task.task_id, "rejected-5");
    assert.equal(view.reviewCalls.length, 0, "Explorer must not make a duplicate private request");
  });
}

test("switching runs immediately hides stale cards and inspection", () => {
  const view = explorer("authorized-test-key", null, { tasks: workflowTasks });
  view.cards.find(item => /rejected-5/.test(item.props["aria-label"])).props.onClick();
  view.render();
  assert.equal(view.drawer.isOpen, true);
  view.render({ selectedRunId: "different-run" });
  assert.equal(view.drawer.isOpen, false);
  assert.equal(view.cards.length, 0);
  assert.match(text(view.tree), /Loading challenge tasks/);
});

test("retry clears a load error after a successful guarded fetch", async () => {
  let attempts = 0;
  const view = explorer("", null, { effects: true, loadTasks: async () => {
    if (++attempts === 1) throw new Error("Offline fixture unavailable");
    return workflowTasks;
  } });
  view.render();
  assert.match(text(view.statuses[0]), /Loading challenge tasks/);
  await view.flush();
  assert.match(text(view.alerts[0]), /Offline fixture unavailable/);
  view.buttons.find(item => text(item) === "Retry Fetch").props.onClick();
  view.render();
  await view.flush();
  assert.equal(view.alerts.length, 0);
  assert.equal(view.cards.length, 2);
  assert.deepEqual(view.taskCalls, [["run", 100, 0, false], ["run", 100, 0, false]]);
});

test("successful public export gives explicit accepted-only feedback", async () => {
  const view = explorer("authorized-test-key");
  await view.buttons.find(item => text(item).includes("Columnar format")).props.onClick();
  view.render();
  assert.ok(view.statuses.some(item => /Public Parquet download prepared for run\. Accepted tasks only/.test(text(item))));
});
