// Test JavaScript panels locally, against real experiments, before saving them.
//
// Loads the Comet JavaScript SDK's browser bundle the way the panel sandbox
// does (a plain script defining the global `Comet`), constructs each panel's
// MyPanel class, calls draw() with the newest experiments of a project, and
// checks what it drew:
//   - this.plot({data, layout}) -> traces must use the types the page supports
//     (scatter, bar, box, violin, parcoords), and there must be some data
//   - or HTML from this.print() / the DOM
//   - or HTML: the panel's own markup and anything its code renders
// Static checks: the class is `MyPanel extends Comet.Panel`; no Plotly.* calls
// (the page draws figures; panels cannot call Plotly).
//
// HTML panels: a panel's HTML and CSS are read from files beside it
// (name.html, name.css) and its libraries from `// @resource URL` lines in its
// code, the same files javascript_panels.py saves. With jsdom installed
// (it is in package.json), every panel runs in a real DOM with its HTML, CSS
// and resources loaded; without it, a minimal stand-in DOM is used, which is
// enough for this.plot and this.print panels only.
//
// Reads with your API key (COMET_API_KEY); in Comet the panel gets a project
// token instead, which can read only its own project, so do not call
// workspaces(), projects(), get() or accountDetails() in panel code. Store
// writes (api.store) are kept in memory here: testing never writes.
//
//   npm install @comet-ml/javascript-sdk@2.0.0
//   COMET_API_KEY=... node test_panels.mjs --workspace WS --project P [--experiments 8] *.js
//   node test_panels.mjs --syntax-only *.js
//
// Docs:
//   https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/api.md
//   https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const PLOT_TYPES = new Set(["scatter", "bar", "box", "violin", "parcoords"]);

function parseArgs(argv) {
  const args = { files: [], experiments: 8, syntaxOnly: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--workspace") args.workspace = argv[++i];
    else if (a === "--project") args.project = argv[++i];
    else if (a === "--project-id") args.projectId = argv[++i];
    else if (a === "--experiments") args.experiments = Number(argv[++i]);
    else if (a === "--bundle") args.bundle = argv[++i];
    else if (a === "--syntax-only") args.syntaxOnly = true;
    else args.files.push(a);
  }
  return args;
}

function findBundle(explicit) {
  if (explicit) return explicit;
  if (process.env.COMET_JS_SDK_BUNDLE) return process.env.COMET_JS_SDK_BUNDLE;
  for (const base of [process.cwd(), path.dirname(new URL(import.meta.url).pathname)]) {
    try {
      return createRequire(path.join(base, "noop.js")).resolve(
        "@comet-ml/javascript-sdk/build/comet-javascript-sdk.js");
    } catch {}
  }
  throw new Error("Comet JS SDK bundle not found: npm install @comet-ml/javascript-sdk@2.0.0");
}

// Just enough DOM for Comet.Panel's print(), select() and clear().
function makeDocument() {
  const nodes = {};
  const makeNode = (tagName) => {
    const node = {
      tagName, children: [], innerHTML: "", textContent: "", className: "", value: "",
      parentElement: null, listeners: {},
      get firstChild() { return this.children[0] || null; },
      appendChild(child) { child.parentElement = this; this.children.push(child); return child; },
      insertBefore(child) { child.parentElement = this; this.children.unshift(child); return child; },
      addEventListener(type, fn) { this.listeners[type] = fn; },
    };
    return node;
  };
  const root = makeNode("body");
  return {
    nodes,
    createElement: makeNode,
    getElementById: (id) => {
      if (!nodes[id]) nodes[id] = root.appendChild(makeNode("div"));
      return nodes[id];
    },
    html() {
      const walk = (n) => n.innerHTML + n.textContent + n.children.map(walk).join("");
      return walk(root);
    },
  };
}

// The panel's HTML, CSS and resource URLs, as javascript_panels.py saves them.
export function panelParts(file) {
  const code = fs.readFileSync(file, "utf8");
  const base = file.replace(/\.js$/, "");
  const read = (ext) => (fs.existsSync(base + ext) ? fs.readFileSync(base + ext, "utf8") : null);
  const resources = [...code.matchAll(/^\s*\/\/\s*@resource\s+(\S+)/gm)].map((m) => m[1]);
  return { code, html: read(".html") ?? '<div id="chart-mount"></div>', css: read(".css") ?? "", resources };
}

function loadJsdom() {
  for (const base of [process.cwd(), path.dirname(new URL(import.meta.url).pathname)]) {
    try {
      return createRequire(path.join(base, "noop.js"))("jsdom");
    } catch {}
  }
  return null;
}

const resourceCache = {};
async function fetchResource(url) {
  if (!(url in resourceCache)) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`resource ${url}: HTTP ${response.status}`);
    resourceCache[url] = await response.text();
  }
  return resourceCache[url];
}

function staticProblems(code) {
  const problems = [];
  if (!/class\s+MyPanel\s+extends\s+Comet\.Panel\b/.test(code)) {
    problems.push("needs `class MyPanel extends Comet.Panel`");
  }
  for (const url of [...code.matchAll(/@resource\s+(\S+)/g)].map((m) => m[1])) {
    if (!/@\d+\.\d+\.\d+/.test(url)) problems.push(`resource without an exact version: ${url}`);
  }
  if (/\bPlotly\s*\./.test(code)) problems.push("calls Plotly directly; use this.plot({data, layout})");
  // Panels run with a project token, which cannot list workspaces or projects
  // or act as the user. These calls work in this test (API key) but fail in Comet.
  const userOnly = code.match(/\.api\.(workspaces|projects|accountDetails|experimentStop|get)\s*\(/g);
  if (userOnly) problems.push(`needs a user API key, refused in panels: ${[...new Set(userOnly)].join(", ")}`);
  return problems;
}

const PANEL_PATCHES = `
  Comet.Panel.prototype.plot = function (figure) { this.__figure = figure; };
  Comet.API.prototype.store = async function (k, v) { __store[k] = v; return { msg: "Stored" }; };
  Comet.API.prototype.getFromStore = async function (k) { return __store[k]; };
`;

async function runPanel(file, bundle, apiKey, projectId, keys, jsdom) {
  const { code, html, css, resources } = panelParts(file);
  const run = (evaluate, global) => {
    global.__store = {};
    global.__args = { apiKey, projectId, keys };
    evaluate(bundle);
    evaluate(PANEL_PATCHES);
    return global;
  };
  let evaluate, global, rendered;

  if (jsdom) {
    const dom = new jsdom.JSDOM(
      `<!doctype html><html><head><style>${css}</style></head><body>${html}</body></html>`,
      { runScripts: "outside-only", url: "https://www.comet.com/" });
    global = dom.window;
    global.fetch = fetch;
    evaluate = (source) => dom.window.eval(source);
    run(evaluate, global);
    for (const url of resources) evaluate(await fetchResource(url));
    const before = dom.window.document.body.innerHTML;
    rendered = () => {
      const body = dom.window.document.body;
      if (body.innerHTML === before) return null;
      return `${body.querySelectorAll("*").length} elements, ` +
        `${body.querySelectorAll("svg *").length} svg nodes, ${body.textContent.trim().length} chars of text`;
    };
  } else {
    if (resources.length || css || !html.includes('id="chart-mount"') || html.trim() !== '<div id="chart-mount"></div>') {
      return { ok: false, detail: "an HTML panel (own HTML, CSS or resources) needs jsdom: npm install" };
    }
    const document = makeDocument();
    const context = vm.createContext({ fetch, console, URLSearchParams, document });
    global = context;
    evaluate = (source) => vm.runInContext(source, context, { filename: file });
    run(evaluate, global);
    rendered = () => (document.html().trim() ? `${document.html().length} chars` : null);
  }

  evaluate(code + "\nglobalThis.MyPanel = MyPanel;");
  const panel = await evaluate(`(async () => {
    const p = new MyPanel(__args.apiKey, "chart-mount", __args.projectId, "local-test", {});
    await p.draw(__args.keys, __args.projectId);
    return p;
  })()`);

  const figure = panel.__figure;
  const traces = figure ? figure.data || [] : [];
  const badTypes = traces.map((t) => t.type || "scatter").filter((t) => !PLOT_TYPES.has(t));
  const points = traces.reduce((n, t) => n + ((t.y || t.values || t.dimensions || []).length || 0), 0);
  if (badTypes.length) return { ok: false, detail: `unsupported trace types: ${badTypes}` };
  if (traces.length && points) return { ok: true, detail: `plot: ${traces.length} trace(s), ${points} point(s)` };
  const html_ = rendered();
  if (html_) return { ok: true, detail: `html: ${html_}` };
  return { ok: false, detail: "drew nothing (no plotted data and no change to the panel's HTML)" };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.files.length) throw new Error("give one or more panel .js files");
  let failed = 0;

  for (const file of args.files) {
    const code = fs.readFileSync(file, "utf8");
    const problems = staticProblems(code);
    try {
      new vm.Script(code, { filename: file });
    } catch (error) {
      problems.push(`syntax: ${error.message}`);
    }
    if (problems.length) {
      console.log(`FAIL ${path.basename(file)}: ${problems.join("; ")}`);
      failed++;
    }
  }
  if (failed || args.syntaxOnly) {
    console.log(`summary: panels=${args.files.length} failed=${failed} mode=static`);
    process.exit(failed ? 1 : 0);
  }

  const apiKey = process.env.COMET_API_KEY;
  if (!apiKey) throw new Error("set COMET_API_KEY");
  const bundle = fs.readFileSync(findBundle(args.bundle), "utf8");
  const jsdom = loadJsdom();
  console.log(jsdom ? "DOM: jsdom" : "DOM: minimal stand-in (npm install for jsdom and HTML panels)");

  const context = vm.createContext({ fetch, console, URLSearchParams, document: makeDocument() });
  vm.runInContext(bundle, context);
  context.__a = { apiKey, ...args };
  const { projectId, keys } = await vm.runInContext(`(async () => {
    const api = new Comet.API(__a.apiKey);
    const projectId = __a.projectId ||
      (await api.projectMetadataByName(__a.workspace, __a.project)).projectId;
    const experiments = await api.experimentsByProjectId(projectId);
    experiments.sort((a, b) => b.startTimeMillis - a.startTimeMillis);
    return { projectId, keys: experiments.slice(0, __a.experiments).map((e) => e.experimentKey) };
  })()`, context);
  console.log(`project ${projectId}: testing with ${keys.length} experiment(s)`);

  for (const file of args.files) {
    try {
      const result = await runPanel(file, bundle, apiKey, projectId, keys, jsdom);
      console.log(`${result.ok ? "ok  " : "FAIL"} ${path.basename(file)}: ${result.detail}`);
      failed += !result.ok;
    } catch (error) {
      console.log(`FAIL ${path.basename(file)}: ${error.stack || error}`);
      failed++;
    }
  }
  console.log(`summary: panels=${args.files.length} failed=${failed} experiments=${keys.length}`);
  process.exit(failed ? 1 : 0);
}

main().catch((error) => {
  console.error(error.message || error);
  process.exit(1);
});
