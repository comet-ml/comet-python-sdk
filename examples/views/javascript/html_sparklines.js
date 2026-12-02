// An HTML panel with its own markup, CSS and JavaScript: a metric picker and
// a table of experiments with an inline SVG sparkline each. No this.plot.
//
// Files: html_sparklines.html (the markup, saved as the panel's HTML) and
// html_sparklines.css (its stylesheet).
//
// Patterns: build the page with DOM APIs (createElement, textContent) rather
// than HTML strings, so server data never needs escaping; wire your own
// controls with addEventListener and redraw from cached data; size from the
// element, with a fallback.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = {
      metrics: ["val_loss", "val_accuracy", "train_loss"],
      width: 160,
      height: 28,
    };
  }

  async draw(experimentKeys, projectId) {
    const picker = document.getElementById("metric-picker");
    const status = document.getElementById("status");
    if (!picker.options.length) {
      for (const metric of this.options.metrics) {
        picker.appendChild(new Option(metric, metric));
      }
      picker.addEventListener("change", () => this.render(picker.value));
    }
    if (experimentKeys.length === 0) {
      status.textContent = "No experiments selected.";
      return;
    }
    status.textContent = "Loading...";
    this.keys = experimentKeys;
    this.results = await this.api.experimentMetricsForChart(experimentKeys, this.options.metrics);
    status.textContent = "";
    this.render(picker.value || this.options.metrics[0]);
  }

  render(metricName) {
    const body = document.getElementById("runs");
    body.replaceChildren();
    for (const key of this.keys) {
      const result = this.results[key];
      const series = result && (result.metrics || []).find((m) => m.metricName === metricName);
      if (!series || series.values.length === 0) continue;

      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.textContent = result.experimentName || key.slice(0, 9);
      name.style.borderLeft = `4px solid ${this.getColor(key)}`;
      const last = document.createElement("td");
      last.className = "value";
      last.textContent = Number(series.values[series.values.length - 1]).toFixed(4);
      const spark = document.createElement("td");
      spark.appendChild(this.sparkline(series.values, this.getColor(key)));
      row.append(name, last, spark);
      body.appendChild(row);
    }
  }

  sparkline(values, color) {
    const { width, height } = this.options;
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;
    const points = values
      .map((v, i) => {
        const x = (i / Math.max(values.length - 1, 1)) * (width - 2) + 1;
        const y = height - 1 - ((v - min) / span) * (height - 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    const line = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    line.setAttribute("points", points);
    line.setAttribute("fill", "none");
    line.setAttribute("stroke", color);
    line.setAttribute("stroke-width", "1.5");
    svg.appendChild(line);
    return svg;
  }
}
