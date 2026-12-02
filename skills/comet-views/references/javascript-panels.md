# JavaScript panels

A JavaScript panel is code that runs in the browser, inside a view, with the
[Comet JavaScript SDK](https://github.com/comet-ml/comet-javascript-sdk)
loaded as the global `Comet`. The SDK's own
[panel guide](https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/panels.md)
covers the same contract from the SDK side; this file adds the Python-side
workflow and the tested examples. Use one when no built-in panel shows what is
needed. Its code is stored in the view itself, so an agent can write one from
nothing with `comet_ml.views.javascript_panel(code)`.

Tested examples (each a `.js` file, a local test harness, and the script that
saves them):
[examples/views/javascript/](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript/test_panels.mjs)
and
[examples/views/javascript_panels.py](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript_panels.py).

## The workflow

1. **Know the data.** Get the project's metric and parameter names first
   (comet-mcp `get_project_logged_item_names`, or the newest runs'
   `get_metrics_summary()`); never guess `val_loss` vs `validation_loss`.
2. **Write the panel as a `.js` file**: `class MyPanel extends Comet.Panel`.
3. **Test it locally against real experiments** with
   `examples/views/javascript/test_panels.mjs` (Node 18+,
   `npm install @comet-ml/javascript-sdk@2.0.0`):

   ```bash
   COMET_API_KEY=... node test_panels.mjs --workspace WS --project P my_panel.js
   node test_panels.mjs --syntax-only my_panel.js      # no server
   ```

   It loads the SDK the way the panel sandbox does (in jsdom, with the
   panel's own HTML, CSS and resources), runs `draw()` on the project's
   newest experiments, and fails on: a class not named `MyPanel`,
   direct `Plotly.*` calls, trace types the page cannot draw, calls a panel's
   token is refused, and panels that draw nothing.
4. **Save it into a view** with `javascript_panel(code, name=...)`, creating
   the view once and updating it in place afterwards (see the SKILL).
5. **Ask the user to open the view** and confirm it renders. The local test
   checks data and structure, not the final look.

## The contract

```javascript
class MyPanel extends Comet.Panel {      // the name must be MyPanel
  setup() {                              // runs once; set defaults here
    this.options = { metric: "val_loss" };
  }
  async draw(experimentKeys, projectId) {   // runs for the view's experiments
    this.plot({ data: [], layout: {} });    // empty while loading
    const results = await this.api.experimentMetricsForChart(
      experimentKeys, [this.options.metric]);
    // ... build Plotly traces ...
    this.plot({ data, layout: {} });
  }
}
```

- `draw()` gets the keys of the experiments shown on the view (after its
  filters) and the project id. It runs again when the selection changes.
- Output is one of two things:
  - `this.plot({data, layout})`: a Plotly figure that the page draws like its
    built-in charts. Only `scatter` (lines and markers), `bar`, `box`,
    `violin` and `parcoords` traces work, and `Plotly` itself cannot be
    called. The layout already has the dashboard's look, with no title or
    legend; add `showlegend: true` when needed.
  - Your own HTML: a panel that never calls `this.plot` shows its HTML (by
    default `<div id="chart-mount"></div>`). `this.print(html)` appends to
    it; `this.clear()` empties it. Libraries such as d3 can be loaded with
    `javascript_panel(..., resources=["https://cdn.jsdelivr.net/npm/d3@7.9.0"])`;
    pin exact versions.

## HTML panels

A panel can skip `this.plot` and render its own page: its own markup
(`html=`), stylesheet (`css=`), JavaScript that works the DOM, and libraries
loaded through `resources=`. Use this for tables, controls, small multiples,
or charts the page's trace types can't draw.

```python
javascript_panel(code, html=html, css=css,
                 resources=["https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"],
                 name="My HTML panel")
```

- The HTML is the panel's whole page. Keep a `<div id="chart-mount"></div>`
  in it if the code uses `this.print`, `this.clear` or `this.select`, which
  work on that element.
- Build elements with DOM APIs (`createElement`, `textContent`,
  `createElementNS` for SVG) rather than HTML strings: server data then
  needs no escaping. If you must use `innerHTML` or `this.print`, escape it.
- Wire your own controls with `addEventListener` and redraw from data
  already fetched, not by calling the API again.
- `resources` load in order before the code runs; use an exact version in
  every URL, from a CDN that serves npm packages (such as jsDelivr).
- Size from the element (`clientWidth`), with a fallback for the first layout
  pass, and clear the mount before redrawing.
- Keep a panel's files together: in the examples, `name.js` holds the code,
  `name.html` and `name.css` sit beside it, and libraries are `// @resource
  URL` lines at the top of the code. The test harness and the save script
  both read that layout.

Examples: [`html_sparklines.js`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript/html_sparklines.js) (own markup, CSS and
DOM code, a metric picker and SVG sparklines) and
[`d3_scatter.js`](https://github.com/comet-ml/comet-python-sdk/blob/main/examples/views/javascript/d3_scatter.js) (d3 from a pinned resource). The test
harness runs panels in jsdom with their HTML, CSS and resources loaded, so
both are tested against real data.

## Panel helpers (from `Comet.Panel`)

| Helper | Does |
| --- | --- |
| `this.api` | The SDK client, authenticated with the panel's project token |
| `this.options`, `this.getOption(path, default)` | The panel's settings, from `setup()` |
| `this.getColor(experimentKey)` | The experiment's color on the dashboard: use it so colors match other panels |
| `this.print(html, newLine=true)` | Append HTML (innerHTML: escape server data) |
| `this.clear()` | Empty the panel's HTML |
| `this.select(label, options, parentId, format)` | Add a dropdown; choosing calls `this.drawOne(value)` |
| `this.drawOne(experimentKey)` | Override for one-experiment-at-a-time panels |
| `this.id`, `this.projectId`, `this.instanceId` | The mount element id, project and panel instance |

`Comet.ProjectPanel` is a ready-made one-experiment-at-a-time panel: it adds
the experiment selector and calls your `drawOne(experimentKey)`.

## What the panel's token can read

Panels get a **project token**, not the user's API key. It reads the panel's
own project and its experiments, and the panel's store. These need a user API
key and are **refused in panels** (they work in local tests, so the harness
flags them): `workspaces()`, `projects()`, `get()`, `accountDetails()`,
`experimentStop()`.

Most useful calls (all return Promises; full list in the
[API reference](https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/api.md)):

| Need | Call | Returns |
| --- | --- | --- |
| Curves for many runs, in one request | `experimentMetricsForChart(keys, metrics, params, independent=true, full=false)` | `{key: {experimentName, metrics: [{metricName, values, steps, epochs, timestamps, durations}], params: {name: value}, empty}}` |
| A run's final/min/max of a metric | `experimentMetricsSummary(key, name)` | `{valueCurrent, valueMin, valueMax, ...}`: values are **strings** |
| Parameters | `experimentParameters(key, [name])` | list of `{name, valueCurrent, ...}`: strings |
| Other (log_other) values | `experimentOther(key, [name])` | |
| Name, tags, URL | `experimentName(key, maxLength)`, `experimentTags(key)`, `experimentURL(key)` | `experimentURL` is synchronous |
| Every run in the project | `experimentsByProjectId(projectId)` | `[{experimentKey, experimentName, startTimeMillis, ...}]` |
| Project columns and metadata | `projectColumns(projectId)`, `projectMetadata(projectId)` | |
| A logged file | `experimentAssetByName(key, fileName, "raw" \| "json")` | text (CSV, ...) or parsed JSON |
| Assets, images, curves | `experimentAssets(key, type)`, `experimentImages(key)`, `experimentCurves(key)` | |
| Panel state that persists | `store(key, value)`, `getFromStore(key)`, `getStore()` | per panel instance |

`experimentMetricsForChart` returns about 500 sampled points per metric;
pass `fetchFull=true` (5th argument) for up to 15,000 only when needed.

## Best practices

- **One request for many experiments** when possible
  (`experimentMetricsForChart`); otherwise run per-experiment requests in
  parallel with `Promise.all`, never one after another.
- **Draw an empty plot first** (`this.plot({data: [], layout: {}})`) so the
  panel shows a chart frame while loading.
- **Parse numbers**: summaries and parameters are strings (`"1.0E-4"`);
  use `parseFloat` and skip non-finite values.
- **Skip missing data, don't draw zeros**: not every run logs every metric.
- **Escape server data in HTML**: experiment names, tags and parameters are
  user input and `print` uses innerHTML.
- **Use `this.getColor(key)`** for per-experiment colors, and the experiment
  name (with the key as fallback) for labels.
- **Make it configurable** through `this.options` (metric names, limits), so
  the same code serves several panels.
- **Handle zero experiments** (an empty view or a filter that matches
  nothing) with a short message.
- **Remember user choices** (a selected experiment or metric) with
  `api.store`, and don't block drawing on the write.
- **No secrets in panel code**: it is stored in the view and visible to
  everyone who can see the project.
- **Pin resource versions** in `resources` URLs.
- **Debug** in the browser's developer console, where the panel's errors
  and `console.log` output appear.

## Reading and editing existing panels

- `api.get_views(ws, project)` then the panel dict:
  `panel["code"]` is `{code, html, css, resources}`.
- The comet-mcp server has `list_views`, `get_javascript_panel`,
  `create_javascript_panel` and `update_javascript_panel` for the same jobs.
- `custom_panel(instance_id)` places a Panel library JavaScript panel that is
  already on a view; its ids cannot be invented (see
  `examples/views/harvest_panels.py`).

## Other code panels

- **Python panels (Experiment Management)** are Streamlit apps run on a
  Comet server: see [panels.md](panels.md).
- **MPM Python panels** run in the browser with Pyodide and follow different
  rules; none of this file or panels.md applies to them.

## Documentation

- [Comet JavaScript SDK (source and README)](https://github.com/comet-ml/comet-javascript-sdk)
- [Writing JavaScript panels (JS SDK guide)](https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/panels.md)
- [JavaScript SDK API reference](https://github.com/comet-ml/comet-javascript-sdk/blob/master/docs/api.md)
- [JavaScript SDK overview](https://www.comet.com/docs/v2/api-and-sdk/javascript-sdk/overview/)
- [JavaScript panels](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/#javascript-panels)
- [Views and panels with the Python SDK](https://www.comet.com/docs/v2/guides/comet-ui/experiment-management/visualizations/python-sdk-views-and-panels/)
- [Comet Panel Gallery](https://www.comet.com/demo/gallery/view/new/panels)
