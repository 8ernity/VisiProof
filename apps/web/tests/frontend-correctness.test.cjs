const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

// Render actual components offline. Effects do not run during server rendering;
// the fixture supplies the component's persisted-data state in declaration order.
function renderComponent(name, state, props, options = {}) {
  let index = 0, refIndex = 0;
  const fixtureReact = { ...React, useState: () => {
    const slot = index++;
    return [state[slot], value => { state[slot] = typeof value === 'function' ? value(state[slot]) : value; }];
  }, useEffect: effect => options.effects?.push(effect), useMemo: fn => fn(),
  useCallback: fn => fn, useRef: initial => options.refs?.[refIndex++] ?? { current: initial } };
  const filename = path.resolve(__dirname, options.page ? '../app/page.tsx' : `../components/${name}.tsx`);
  const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText;
  const mod = { exports: {} };
  const localRequire = spec => spec === 'react' ? fixtureReact : spec === 'framer-motion' ? { motion: { div: 'div' }, AnimatePresence: React.Fragment } : spec.startsWith('../components/') ? options.components[spec.split('/').at(-1)] : spec === 'lucide-react' ? new Proxy({}, { get: () => () => null }) : spec === '../lib/metrics' ? loadMetrics() : spec === '../lib/api' ? {
    getTaskImageUrl: (runId, taskId) => `/images/${runId}/${taskId}.png`,
    getTaskMaskUrl: (runId, taskId) => `/review/${runId}/${taskId}/mask`,
    ...options.api,
  } : require(spec);
  vm.runInNewContext(compiled, { module: mod, exports: mod.exports, require: localRequire, sessionStorage: options.storage, URL: options.URL, fetch: options.fetch, ...options.globals }, { filename });
  if (options.tree) return mod.exports.default(props);
  return renderToStaticMarkup(React.createElement(mod.exports.default, props));
}

function findNode(tree, predicate) {
  if (!tree || typeof tree !== 'object') return null;
  if (predicate(tree)) return tree;
  for (const child of React.Children.toArray(tree.props?.children)) {
    const found = findNode(child, predicate);
    if (found) return found;
  }
  return null;
}

function loadMetrics() {
  const filename = path.resolve(__dirname, '../lib/metrics.ts');
  const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const mod = { exports: {} };
  vm.runInNewContext(compiled, { module: mod, exports: mod.exports }, { filename });
  return mod.exports;
}

function textBetween(html, start, end) {
  const from = html.indexOf(start);
  assert.notEqual(from, -1, `Missing rendered section: ${start}`);
  const to = html.indexOf(end, from);
  assert.notEqual(to, -1, `Missing rendered section end: ${end}`);
  return html.slice(from, to).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
}

const evaluation = {
  evaluation_id: 'eval_one', run_id: 'run_one', model_id: 'mock_vision_v1', is_mock: true,
  provider_id: 'mock', evaluation_mode: 'simulated', status: 'completed',
  total_tasks: 6, evaluated_tasks: 6, successful_requests: 6, failed_requests: 0,
  correct_count: 1, accuracy: 1 / 6, created_at: '2026-11-24T00:00:00Z',
  difficulty_breakdown: {
    'Level 1': { total: 2, correct: 0, failed: 0, accuracy: 0 },
    'Level 2': { total: 2, correct: 1, failed: 0, accuracy: 0.5 },
    'Level 3': { total: 2, correct: 0, failed: 0, accuracy: 0 },
  },
  task_type_breakdown: {},
  predictions: Array.from({ length: 6 }, (_, i) => ({ task_id: `task_${i}`, model_id: 'mock_vision_v1', response_text: '2', parsed_answer: '2', status: 'succeeded', correct: i === 2, latency_ms: 10 })),
};

function renderResults(value = evaluation, filter = 'all') {
  return renderComponent('ResultsView', [[value], value, false, false, null, filter, ''], {
    selectedRunId: value.run_id, activeEvaluationId: value.evaluation_id,
    onSelectEvaluationId() {}, onOpenEvaluation() {},
  });
}

test('results render persisted L1–L3 breakdown; absent L4/L5 have no invented accuracy', () => {
  const chart = textBetween(renderResults(), 'Cognitive Difficulty Drop-off', 'Direct Scale (L1)');
  assert.match(chart, /0%.*L1.*50%.*L2.*0%.*L3.*N\/A.*L4.*N\/A.*L5/);
});

test('an evaluation with no successful samples renders N/A for every difficulty', () => {
  const chart = textBetween(renderResults({ ...evaluation, predictions: [], difficulty_breakdown: {}, accuracy: null, successful_requests: 0 }), 'Cognitive Difficulty Drop-off', 'Direct Scale (L1)');
  assert.equal((chart.match(/N\/A/g) || []).length, 5);
  assert.doesNotMatch(chart, /\d+%/);
});

test('L1-only accuracy excludes failed requests and shows correct/scored counts', () => {
  const value = { ...evaluation, difficulty_breakdown: {
    'Level 1': { total: 3, correct: 1, failed: 1, accuracy: 0.5 },
  } };
  const chart = textBetween(renderResults(value), 'Cognitive Difficulty Drop-off', 'Direct Scale (L1)');
  assert.match(chart, /50%.*1\s*\/\s*2.*L1.*N\/A.*L2.*N\/A.*L3.*N\/A.*L4.*N\/A.*L5/);
});

test('unequal difficulty samples use their own denominators; all-failed levels show N/A', () => {
  const value = { ...evaluation, difficulty_breakdown: {
    'Level 1': { total: 5, correct: 3, failed: 0, accuracy: 0.6 },
    'Level 2': { total: 1, correct: 0, failed: 0, accuracy: 0 },
    'Level 3': { total: 4, correct: 0, failed: 4, accuracy: null },
  } };
  const chart = textBetween(renderResults(value), 'Cognitive Difficulty Drop-off', 'Direct Scale (L1)');
  assert.match(chart, /60%.*3\s*\/\s*5.*L1.*0%.*0\s*\/\s*1.*L2.*N\/A.*L3/);
});

test('a missing middle level stays N/A rather than receiving another level predictions', () => {
  const value = { ...evaluation, difficulty_breakdown: {
    'Level 1': { total: 1, correct: 1, failed: 0, accuracy: 1 },
    'Level 3': { total: 4, correct: 1, failed: 0, accuracy: 0.25 },
  } };
  const chart = textBetween(renderResults(value), 'Cognitive Difficulty Drop-off', 'Direct Scale (L1)');
  assert.match(chart, /100%.*L1.*N\/A.*L2.*25%.*L3.*N\/A.*L4.*N\/A.*L5/);
});

test('the request-error filter includes backend failed predictions', () => {
  const failed = { ...evaluation, predictions: [{ task_id: 'failed_task', status: 'failed', correct: null, response_text: '', parsed_answer: null, latency_ms: 30, error_message: 'Request timed out' }] };
  const html = renderResults(failed, 'error');
  assert.match(html, /failed_task/);
});

function makeRun(id, accepted = 2) {
  return { run_id: id, family: 'manufacturing_defects', status: 'completed', total_generated: accepted + 1,
    total_accepted: accepted, total_rejected: 1, created_at: '2026-11-24T00:00:00Z',
    config: { difficulty_levels: [1, 2, 3, 4, 5], output_format: 'jsonl' }, artifacts: {},
    difficulty_distribution: { '1': { generated: accepted, accepted, rejected: 0 }, '2': { generated: 1, accepted: 0, rejected: 1 }, '3': { generated: 0, accepted: 0, rejected: 0 }, '4': { generated: 0, accepted: 0, rejected: 0 }, '5': { generated: 0, accepted: 0, rejected: 0 } } };
}

function renderDashboard(runs, selectedRunId, evaluations = []) {
  return renderComponent('DashboardView', [evaluations, false, false, null], {
    runs, selectedRunId, onSelectRunId() {}, onNavigate() {}, onRefreshRuns() {}, reviewerKey: '',
  });
}

test('dashboard difficulty counts come from actual accepted task rows', () => {
  const chart = textBetween(renderDashboard([makeRun('one')], 'one'), 'Difficulty Spread', 'Perception (L1)');
  assert.match(chart, /2\s+L1.*0\s+L2.*0\s+L3.*0\s+L4.*0\s+L5/);
});

test('zero accepted tasks never become invented difficulty counts', () => {
  const chart = textBetween(renderDashboard([makeRun('rejected', 0)], 'rejected'), 'Difficulty Spread', 'Perception (L1)');
  assert.match(chart, /0\s+L1.*0\s+L2.*0\s+L3.*0\s+L4.*0\s+L5/);
});

test('dashboard active run uses the same selected ID as the header, across three runs', () => {
  const runs = ['newest', 'middle', 'selected'].map(id => makeRun(id));
  const active = textBetween(renderDashboard(runs, 'selected'), 'Active Run Stats', 'Recent Runs');
  assert.match(active, /Run ID: selected/);
  assert.doesNotMatch(active, /Run ID: newest/);
});

test('a simulated result cannot lead the live model leaderboard', () => {
  const live = { ...evaluation, evaluation_id: 'eval_live', model_id: 'live_model', is_mock: false, provider_id: 'openrouter', evaluation_mode: 'live', accuracy: 0.1 };
  const dashboard = renderDashboard([makeRun('one')], 'one', [{ ...evaluation, accuracy: 1 }, live]);
  const spotlight = textBetween(dashboard, 'LEADERBOARD SPOTLIGHT', 'Active Run Stats');
  assert.match(spotlight, /live_model/);
  assert.doesNotMatch(spotlight, /Mock Vision Evaluator/);
});

test('unknown historical provenance cannot enter a live comparison', () => {
  const { evaluationMode, liveEvaluations } = loadMetrics();
  const historical = { ...evaluation, model_id: 'historical_model', is_mock: null, provider_id: 'unknown', evaluation_mode: 'unverified' };
  assert.equal(evaluationMode(historical), 'UNVERIFIED');
  assert.equal(liveEvaluations([historical, evaluation]).length, 0);
  assert.equal(evaluationMode({ ...historical, is_mock: false, evaluation_mode: 'live' }), 'UNVERIFIED');
});

test('dashboard reports missing persisted difficulty data as unavailable', () => {
  const run = makeRun('legacy');
  delete run.difficulty_distribution;
  const chart = textBetween(renderDashboard([run], 'legacy'), 'Difficulty Spread', 'Perception (L1)');
  assert.equal((chart.match(/N\/A/g) || []).length, 5);
});

test('dashboard loads evaluation history for every run, including runs beyond the first eight', async () => {
  const runs = Array.from({ length: 10 }, (_, i) => makeRun(`run_${i}`));
  const effects = [], requested = [], state = [[], false, false, null];
  renderComponent('DashboardView', state, { runs }, { effects, api: {
    fetchRunEvaluations: async runId => { requested.push(runId); return [{ ...evaluation, run_id: runId }]; },
  } });
  const cleanup = effects[0]();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(requested.length, 10);
  assert.equal(state[0].length, 10);
  cleanup();
});

test('partial evaluation history failure is unavailable rather than a misleading partial total', async () => {
  const effects = [], state = [[], false, false, null];
  renderComponent('DashboardView', state, { runs: [makeRun('one'), makeRun('two')] }, { effects, api: {
    fetchRunEvaluations: async runId => { if (runId === 'two') throw new Error('offline'); return [evaluation]; },
  } });
  const cleanup = effects[0]();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(state[0], null);
  cleanup();
});

for (const [mode, provenance] of [
  ['SIMULATED', { is_mock: true, provider_id: 'mock', evaluation_mode: 'simulated' }],
  ['LIVE', { is_mock: false, provider_id: 'openrouter', evaluation_mode: 'live' }],
  ['UNVERIFIED', { is_mock: null, provider_id: 'unknown', evaluation_mode: 'unverified' }],
]) {
  test(`${mode} provenance is visible in results, history and dashboard activity`, () => {
    const value = { ...evaluation, ...provenance, model_id: 'fixture_model' };
    assert.match(renderResults(value), new RegExp(mode));
    const history = renderComponent('EvaluationView', ['mock_vision_v1', 2, '', false, '', 0, null, [value], false], {
      selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '',
    });
    const historyText = history.slice(history.indexOf('Historical Evaluations')).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
    assert.match(historyText, new RegExp(`${mode}.*Provider:`));
    const dashboard = renderDashboard([makeRun('run_one')], 'run_one', [value]);
    const activity = dashboard.slice(dashboard.indexOf('Evaluation activity')).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
    assert.match(activity, new RegExp(mode));
    assert.match(activity, /6 scored.*0 failed requests/);
  });
}

test('failed-only persisted history stays unverified and has no measured accuracy', () => {
  const failed = { ...evaluation, model_id: 'fixture_model', is_mock: false, provider_id: 'openrouter', evaluation_mode: 'live', successful_requests: 0, failed_requests: 3, correct_count: 0, accuracy: 0.9 };
  const history = renderComponent('EvaluationView', ['mock_vision_v1', 2, '', false, '', 0, null, [failed], false], {
    selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '',
  });
  const text = history.slice(history.indexOf('Historical Evaluations')).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
  assert.match(text, /UNVERIFIED.*N\/A.*0 scored \/ 3 failed/);
  assert.doesNotMatch(text, /90\.0%/);
});

const reviewerTask = { task_id: 'fixture_task', run_id: 'fixture_run', difficulty: 1, question: 'Inspect the visible defect' };
const reviewerData = { task: reviewerTask, validation: { checks: [{ name: 'geometry', passed: true }] },
  reviewer_answer_key: { reference_answer: 'PRIVATE_FIXTURE_ANSWER', oracle_inputs: {} },
  scene_annotation: { instances: [{ instance_id: 'one', class: 'dent', bbox_xywh: [268, 338, 55, 55] }] } };

function renderReviewer(overrides = {}, options = {}) {
  const state = options.state || [reviewerData, false, null, '', false, true, true, 0.5, 'blob:fixture', false, true, { width: 512, height: 512 }, true, false, false];
  return renderComponent('ReviewerDrawer', state, {
    isOpen: true, runId: 'fixture_run', task: reviewerTask, reviewerKey: 'fixture-access', onClose() {}, onUpdateReviewerKey() {}, ...overrides,
  }, { refs: [{ current: 'fixture-access' }], ...options });
}

test('reviewer image, SVG and mask are direct children of the same unpadded specimen container', () => {
  const tree = renderReviewer({}, { tree: true });
  const specimen = findNode(tree, node => node.props?.['data-testid'] === 'reviewer-specimen');
  assert.ok(specimen);
  const children = React.Children.toArray(specimen.props.children);
  for (const id of ['reviewer-challenge-image', 'reviewer-box-overlay', 'reviewer-mask-overlay']) {
    assert.ok(children.some(node => node.props?.['data-testid'] === id), `${id} must share the specimen positioning container`);
  }
  assert.doesNotMatch(specimen.props.className, /(?:^|\s)p(?:x|y|t|b|l|r)?-/);
  const overlay = children.find(node => node.props?.['data-testid'] === 'reviewer-box-overlay');
  assert.equal(overlay.props.viewBox, '0 0 512 512');
});

for (const [name, props] of [
  ['removed credentials', { reviewerKey: '' }], ['changed credentials', { reviewerKey: 'different-fixture-access' }],
  ['changed task', { task: { ...reviewerTask, task_id: 'another_task' } }], ['changed run', { runId: 'another_run' }],
]) {
  test(`private reviewer data is hidden immediately after ${name}`, () => {
    const html = renderReviewer(props);
    assert.doesNotMatch(html, /PRIVATE_FIXTURE_ANSWER|reviewer-mask-overlay|reviewer-box-overlay|AUTHENTICATED/);
  });
}

test('reviewer mask object URLs are revoked by effect cleanup', async () => {
  const effects = [], revoked = [], state = [reviewerData, false, null, '', false, true, true, 0.5, null, false, null, { width: 512, height: 512 }, true, false, false];
  renderReviewer({}, { effects, state, URL: { createObjectURL: () => 'blob:created-fixture', revokeObjectURL: url => revoked.push(url) },
    fetch: async () => ({ ok: true, blob: async () => ({}) }) });
  const cleanup = effects[2]();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(state[8], 'blob:created-fixture');
  cleanup();
  assert.deepEqual(revoked, ['blob:created-fixture']);
});

test('header controls have accessible names and setting a key does not claim authentication', () => {
  const html = renderComponent('Navbar', [false, ''], { activeView: 'dashboard', runs: [makeRun('one')], selectedRunId: 'one', reviewerKey: 'fixture-access', theme: 'light', onToggleTheme() {} });
  for (const label of ['Open navigation menu', 'Select active benchmark run', 'Refresh runs', 'Toggle dark mode', 'Configure reviewer key']) assert.ok(html.includes(`aria-label="${label}"`));
  assert.match(html, />SET</);
  assert.doesNotMatch(html, /AUTHENTICATED|visiproof-secret-review-key-2025/);
});

test('the main page shares one run selection, restores it and preserves it across refresh', async () => {
  const runs = ['newest', 'middle', 'selected'].map(id => makeRun(id));
  const names = ['Sidebar', 'Navbar', 'SettingsView', 'GeneratorView', 'ExplorerView', 'EvaluationView', 'ResultsView', 'DashboardView'];
  const components = Object.fromEntries(names.map(name => [name, () => null]));
  const stored = new Map([['visiproof_selected_run', 'selected']]);
  const storage = { getItem: key => stored.get(key) ?? null, setItem: (key, value) => stored.set(key, value), removeItem: key => stored.delete(key) };
  const state = ['dashboard', false, 'light', runs, null, false, 'online', '', '', 'jsonl', null];
  const effects = [];
  const options = { page: true, tree: true, components, storage, effects, api: { fetchRuns: async () => runs } };
  renderComponent('MainPage', state, {}, options);
  effects[2]();
  assert.equal(state[4], 'selected');
  const tree = renderComponent('MainPage', state, {}, { ...options, effects: [] });
  const header = findNode(tree, node => node.type === components.Navbar);
  const dashboard = findNode(tree, node => node.type === components.DashboardView);
  assert.equal(header.props.selectedRunId, 'selected');
  assert.equal(dashboard.props.selectedRunId, 'selected');
  await header.props.onRefreshRuns();
  assert.equal(state[4], 'selected');
  runs.pop();
  await header.props.onRefreshRuns();
  assert.equal(state[4], 'newest');
  runs.length = 0;
  await header.props.onRefreshRuns();
  assert.equal(state[4], null);
  assert.equal(stored.has('visiproof_selected_run'), false);
});

test('results category accuracy uses persisted category counts rather than response wording', () => {
  const value = { ...evaluation, task_type_breakdown: { counting: { total: 5, correct: 2, failed: 1, accuracy: 0.5 } },
    predictions: [{ task_id: 'wording', status: 'succeeded', correct: false, response_text: 'quadrant count wrong words', latency_ms: 120 }] };
  const category = textBetween(renderResults(value), 'Accuracy by question category', 'Model Comparison');
  assert.match(category, /counting.*50\.0% \(2\/4\).*2.*1/);
  assert.doesNotMatch(category, /Misclassification|Spatial Localization|Hallucination \/ Timeout/);
});

function generationState(overrides = {}) {
  const state = [[{ id: 'manufacturing_defects', name: 'Manufacturing', task_types: ['counting'], difficulty_range: [1, 5], status: 'ready' }], false, 'manufacturing_defects', ['counting'], [1], 3, 42, 'jsonl', 'none', 'ceramic_tile', 'dim', false, '', null, false, null, null, 0];
  for (const [slot, value] of Object.entries(overrides)) state[Number(slot)] = value;
  return state;
}

test('generator submits explicit native clean controls and reports actual saved counts', async () => {
  const calls = [], state = generationState();
  const response = { run_id: 'new_run', status: 'completed', manifest: { total_generated: 3, total_accepted: 2, total_rejected: 1, pipeline_version: '2.0', config: { seed: 42 } } };
  const props = { defaultFormat: 'jsonl', onRefreshRuns: async () => {}, onSuccess() {}, onNavigateToExplorer() {} };
  const tree = renderComponent('GeneratorView', state, props, { tree: true, api: { createGenerationRun: async spec => { calls.push(spec); return response; } } });
  await findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].seed, 42);
  assert.equal(calls[0].defect_options.surface, 'ceramic_tile');
  assert.equal(calls[0].defect_options.lighting, 'dim');
  assert.equal(calls[0].defect_options.classes[0], 'none');
  assert.equal(calls[0].defect_options.min_instances, 0);
  assert.equal(calls[0].defect_options.max_instances, 0);
  const html = renderComponent('GeneratorView', state, props).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
  assert.match(html, /3 generated.*2 accepted.*1 rejected/);
  assert.match(html, /Seed 42.*new_run.*Pipeline v2\.0/);
});

test('generation and evaluation progress report elapsed time without fabricated percentages', () => {
  const generation = renderComponent('GeneratorView', generationState({ 11: true, 12: 'Generating tasks', 17: 12 }), { defaultFormat: 'jsonl' });
  assert.match(generation, /12s elapsed/);
  assert.match(generation, /indeterminate/);
  const evaluationHtml = renderComponent('EvaluationView', ['mock_vision_v1', 2, '', true, 'Evaluating', 12, null, [], false, null, null], {
    selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '',
  });
  assert.match(evaluationHtml, /12s elapsed/);
  assert.match(evaluationHtml, /indeterminate/);
  assert.doesNotMatch(evaluationHtml, /\d+%/);
});

test('evaluation refuses a run with zero accepted tasks, even when generated tasks exist', async () => {
  let calls = 0;
  const tree = renderComponent('EvaluationView', ['mock_vision_v1', 0, '', false, '', 0, null, [], false, null, null], {
    selectedRunId: 'run_one', runs: [makeRun('run_one', 0)], apiKeyOverride: '', reviewerKey: '',
  }, { tree: true, api: { startEvaluation: async () => { calls++; } } });
  await findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  assert.equal(calls, 0);
  const submit = findNode(tree, node => node.type === 'button' && node.props.type === 'submit');
  assert.equal(submit.props.disabled, true);
});

test('failed-request retry requires confirmation and sends only the failed-parent reference', async () => {
  const target = { ...evaluation, failed_requests: 2 };
  const calls = [], state = ['mock_vision_v1', 2, '', false, '', 0, null, [target], false, target, null];
  const props = { selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '' };
  const options = { tree: true, api: { fetchRunEvaluations: async () => [], startEvaluation: async (id, payload) => { calls.push({ id, payload }); return { evaluation_id: 'retried', status: 'completed', summary: { run_id: 'run_one', successful_requests: 2, failed_requests: 0 } }; } } };
  let tree = renderComponent('EvaluationView', state, props, options);
  findNode(tree, node => node.type === 'button' && node.props.children === 'Cancel retry').props.onClick();
  assert.equal(calls.length, 0);
  assert.equal(state[9], null);
  state[9] = target;
  tree = renderComponent('EvaluationView', state, props, options);
  await findNode(tree, node => node.type === 'button' && React.Children.toArray(node.props.children).join('') === 'Confirm 2 requests').props.onClick();
  assert.equal(calls.length, 1);
  assert.equal(calls[0].payload.retry_failed_from, target.evaluation_id);
  assert.equal(calls[0].payload.provider, 'mock');
  assert.equal(calls[0].payload.sample_size, undefined);
});

test('a completed old-run request cannot populate results or navigate after selection changes', async () => {
  let resolve;
  const deferred = new Promise(done => { resolve = done; });
  const navigated = [], state = ['mock_vision_v1', 2, '', false, '', 0, null, [], false, null, null];
  const refs = [{ current: 0 }, { current: 'run_one' }];
  const options = { tree: true, refs, api: { startEvaluation: () => deferred, fetchRunEvaluations: async () => [] } };
  const props = { selectedRunId: 'run_one', runs: [makeRun('run_one'), makeRun('run_two')], apiKeyOverride: '', reviewerKey: '', onNavigateToResults: id => navigated.push(id) };
  const tree = renderComponent('EvaluationView', state, props, options);
  const pending = findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  const effects = [];
  renderComponent('EvaluationView', state, { ...props, selectedRunId: 'run_two' }, { ...options, effects });
  effects[3]();
  resolve({ evaluation_id: 'old_run_result', status: 'completed', summary: { run_id: 'run_one', successful_requests: 2, failed_requests: 0 } });
  await pending;
  assert.equal(state[10], null);
  assert.equal(state[6], null);
  assert.deepEqual(navigated, []);
});

test('authorized rejected review can load without a successful public-detail request', async () => {
  const effects = [], state = [null, false, null, '', false, false, false, 0.5, null, false, null, { width: 512, height: 512 }, false, false, false];
  let publicCalls = 0;
  renderReviewer({}, { effects, state, api: { fetchTaskReview: async () => reviewerData, fetchPublicTaskDetails: async () => { publicCalls++; throw new Error('unavailable'); } } });
  effects[1]();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(state[0], reviewerData);
  assert.equal(publicCalls, 0);
});

for (const action of ['initial submission', 'confirmed retry']) {
  test(`two immediate ${action} actions make only one transport request`, async () => {
    let resolve, calls = 0;
    const pendingResponse = new Promise(done => { resolve = done; });
    const target = { ...evaluation, failed_requests: 2 };
    const state = ['mock_vision_v1', 2, '', false, '', 0, null, [target], false, action === 'confirmed retry' ? target : null, null];
    const tree = renderComponent('EvaluationView', state, {
      selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '',
    }, { tree: true, api: { startEvaluation: () => { calls++; return pendingResponse; }, fetchRunEvaluations: async () => [] } });
    const trigger = action === 'initial submission'
      ? () => findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} })
      : () => findNode(tree, node => node.type === 'button' && React.Children.toArray(node.props.children).join('') === 'Confirm 2 requests').props.onClick();
    const first = trigger();
    const second = trigger();
    assert.equal(calls, 1);
    resolve({ evaluation_id: 'saved', status: 'partial', summary: { run_id: 'run_one', successful_requests: 1, failed_requests: 1 } });
    await Promise.all([first, second]);
    assert.equal(state[3], false);
  });
}

test('retry uses a native modal, focuses Cancel and Escape cancels without a request', () => {
  const target = { ...evaluation, failed_requests: 2 };
  const state = ['mock_vision_v1', 2, '', false, '', 0, null, [target], false, target, null];
  const calls = [], effects = [];
  const modal = { showModal: () => calls.push('open'), close: () => calls.push('close') };
  const trigger = { focus: () => calls.push('restore-focus') };
  const tree = renderComponent('EvaluationView', state, {
    selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '',
  }, { tree: true, effects, refs: [{ current: 0 }, { current: 'run_one' }, { current: false }, { current: modal }, { current: trigger }],
    api: { startEvaluation: () => calls.push('transport') } });
  const dialog = findNode(tree, node => node.type === 'dialog');
  assert.ok(dialog);
  const cancel = findNode(dialog, node => node.type === 'button' && node.props.children === 'Cancel retry');
  assert.equal(cancel.props.autoFocus, true);
  const cleanup = effects[4]();
  dialog.props.onCancel();
  assert.equal(state[9], null);
  cleanup();
  assert.deepEqual(calls, ['open', 'close', 'restore-focus']);
});

test('evaluation elapsed status advances with actual clock time and cleans up its timer', () => {
  let now = 10000, tick, cleared = null;
  const effects = [], state = ['mock_vision_v1', 2, '', true, 'Evaluating', 0, null, [], false, null, null];
  renderComponent('EvaluationView', state, { selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: '', reviewerKey: '' }, {
    effects, globals: { Date: { now: () => now }, setInterval: callback => { tick = callback; return 7; }, clearInterval: timer => { cleared = timer; } },
  });
  const cleanup = effects[0]();
  now = 13700;
  tick();
  assert.equal(state[5], 3);
  cleanup();
  assert.equal(cleared, 7);
});

const liveModels = [
  { provider: 'openrouter', model: 'google/gemini-2.5-flash' },
  { provider: 'openai', model: 'gpt-6-luna' },
];
function evaluationFixture(model, options = {}) {
  const state = options.state || [model, 2, 'fixture-openrouter-override', false, '', 0, null, [], false, null, null, null];
  const props = { selectedRunId: 'run_one', runs: [makeRun('run_one')], apiKeyOverride: 'fixture-openrouter-override', reviewerKey: 'fixture-reviewer', ...options.props };
  const refs = [{ current: 0 }, { current: props.selectedRunId }, { current: false }, { current: null }, { current: null }];
  const config = { tree: true, refs, ...options };
  return { state, props, config, render: () => renderComponent('EvaluationView', state, props, config) };
}
function confirmEvaluation(tree) {
  return findNode(tree, node => node.type === 'button' && React.Children.toArray(node.props.children).join('') === 'Confirm 2 requests');
}

test('evaluation offers exactly mock, OpenRouter Gemini and direct OpenAI with neutral availability copy', () => {
  const fixture = evaluationFixture('mock_vision_v1');
  const tree = fixture.render();
  const choices = [];
  for (const id of ['mock_vision_v1', 'google/gemini-2.5-flash', 'gpt-6-luna']) {
    const option = findNode(tree, node => node.type === 'button' && node.props['aria-pressed'] !== undefined && renderToStaticMarkup(node).includes(id));
    assert.ok(option, id);
    choices.push(option);
  }
  choices[2].props.onClick();
  assert.equal(fixture.state[0], 'gpt-6-luna');
  const html = renderToStaticMarkup(tree);
  assert.match(html, /3 evaluation options/);
  assert.doesNotMatch(html, /Models Ready|GPT-4o|Claude|SOTA|Frontier Vision|gemini-pro-1\.5/);
});

for (const { provider, model } of liveModels) {
  test(`${provider} initial live evaluation captures consent and double confirmation sends one isolated request`, async () => {
    let resolve;
    const calls = [], pendingResponse = new Promise(done => { resolve = done; });
    const fixture = evaluationFixture(model, { api: { fetchRunEvaluations: async () => [], startEvaluation: (id, payload, reviewer) => {
      calls.push({ id, payload, reviewer }); return pendingResponse;
    } } });
    let tree = fixture.render();
    await findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} });
    assert.equal(calls.length, 0);
    assert.equal(fixture.state[11].model.id, model);
    fixture.state[0] = 'mock_vision_v1';
    fixture.state[1] = 1;
    tree = fixture.render();
    const modal = findNode(tree, node => node.type === 'dialog');
    const text = renderToStaticMarkup(modal).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
    assert.ok(text.includes(`2 requests to ${model} through ${provider}`));
    assert.match(text, /public question\/options.*without answer keys or masks/);
    assert.match(text, /Provider charges may apply/);
    assert.match(text, /Run: run_one/);
    const first = confirmEvaluation(tree).props.onClick();
    const second = confirmEvaluation(tree).props.onClick();
    assert.equal(calls.length, 1);
    assert.equal(calls[0].id, 'run_one');
    assert.equal(calls[0].payload.model_id, model);
    assert.equal(calls[0].payload.provider, provider);
    assert.equal(calls[0].payload.sample_size, 2);
    assert.equal(calls[0].payload.api_key, provider === 'openrouter' ? 'fixture-openrouter-override' : undefined);
    assert.equal(calls[0].reviewer, 'fixture-reviewer');
    resolve({ evaluation_id: 'saved', status: 'partial', summary: { run_id: 'run_one', successful_requests: 1, failed_requests: 1 } });
    await Promise.all([first, second]);
  });

  test(`${provider} consent Cancel and Escape both send zero requests`, async () => {
    let calls = 0;
    const fixture = evaluationFixture(model, { api: { startEvaluation: async () => { calls++; } } });
    for (const cancelWithEscape of [false, true]) {
      let tree = fixture.render();
      await findNode(tree, node => node.type === 'form').props.onSubmit({ preventDefault() {} });
      tree = fixture.render();
      const modal = findNode(tree, node => node.type === 'dialog');
      const cancel = findNode(modal, node => node.type === 'button' && node.props.children === 'Cancel evaluation');
      assert.equal(cancel.props.autoFocus, true);
      if (cancelWithEscape) modal.props.onCancel();
      else cancel.props.onClick();
      assert.equal(fixture.state[11], null);
    }
    assert.equal(calls, 0);
  });

  test(`${provider} failed-only retry keeps provider credentials isolated`, async () => {
    const target = { ...evaluation, model_id: model, provider_id: provider, is_mock: false, failed_requests: 2 };
    const calls = [];
    const fixture = evaluationFixture(model, { state: [model, 2, 'fixture-openrouter-override', false, '', 0, null, [target], false, target, null, null],
      api: { fetchRunEvaluations: async () => [], startEvaluation: async (id, payload) => {
        calls.push({ id, payload }); return { evaluation_id: 'retried', status: 'partial', summary: { run_id: 'run_one', successful_requests: 1, failed_requests: 1 } };
      } } });
    await confirmEvaluation(fixture.render()).props.onClick();
    assert.equal(calls.length, 1);
    assert.equal(calls[0].payload.provider, provider);
    assert.equal(calls[0].payload.model_id, model);
    assert.equal(calls[0].payload.retry_failed_from, target.evaluation_id);
    assert.equal(calls[0].payload.sample_size, undefined);
    assert.equal(calls[0].payload.api_key, provider === 'openrouter' ? 'fixture-openrouter-override' : undefined);
  });
}

test('an OpenRouter override does not authorize direct OpenAI initial requests or retries', async () => {
  let calls = 0;
  const fixture = evaluationFixture('gpt-6-luna', { props: { reviewerKey: '' }, api: { startEvaluation: async () => { calls++; } } });
  await findNode(fixture.render(), node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  assert.equal(fixture.state[11], null);
  assert.match(fixture.state[6], /Direct OpenAI requires reviewer authorization/);
  fixture.state[9] = { ...evaluation, provider_id: 'openai', model_id: 'gpt-6-luna', failed_requests: 2 };
  await confirmEvaluation(fixture.render()).props.onClick();
  assert.equal(fixture.state[9], null);
  assert.match(fixture.state[6], /OpenRouter override cannot be used for OpenAI/);
  assert.equal(calls, 0);
});

test('changing runs discards pending live consent and a stale confirm cannot send a request', async () => {
  let calls = 0;
  const fixture = evaluationFixture('gpt-6-luna', { api: { startEvaluation: async () => { calls++; }, fetchRunEvaluations: async () => [] } });
  await findNode(fixture.render(), node => node.type === 'form').props.onSubmit({ preventDefault() {} });
  const staleConfirm = confirmEvaluation(fixture.render()).props.onClick;
  const effects = [];
  fixture.props.selectedRunId = 'run_two';
  fixture.props.runs.push(makeRun('run_two'));
  fixture.config.effects = effects;
  const tree = fixture.render();
  assert.equal(findNode(tree, node => node.type === 'dialog'), null);
  effects[3]();
  assert.equal(fixture.state[11], null);
  await staleConfirm();
  assert.equal(calls, 0);
});

test('a proven direct OpenAI result is live and eligible for live comparisons', () => {
  const live = { ...evaluation, model_id: 'gpt-6-luna', provider_id: 'openai', is_mock: false, evaluation_mode: 'live' };
  const metrics = loadMetrics();
  assert.equal(metrics.evaluationMode(live), 'LIVE');
  assert.equal(metrics.liveEvaluations([evaluation, live]).length, 1);
  assert.match(renderResults(live), /LIVE.*Provider:.*openai/);
});

test('settings describes only an OpenRouter override and separate server OpenAI credentials', () => {
  const html = renderComponent('SettingsView', ['', false, false, 'fixture-openrouter-override', false, false], {
    reviewerKey: '', apiKeyOverride: 'fixture-openrouter-override', defaultFormat: 'jsonl', health: 'online', totalRuns: 1,
  }).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
  assert.match(html, /Used only for OpenRouter evaluations.*Direct OpenAI uses a separate server-configured OpenAI key.*never sent to OpenAI/);
  assert.doesNotMatch(html, /Frontier Model API Key|GPT-4o|Claude 3\.5/);
});
