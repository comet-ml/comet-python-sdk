// @resource https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js
//
// An HTML panel that draws with a library loaded through `resources` (d3):
// final val_loss against a hyperparameter, log-scaled, one dot per
// experiment, with a hover title.
//
// Patterns: declare each library as a resource with an exact version (the
// `@resource` line above is read by javascript_panels.py and the test
// harness); draw into #chart-mount; clear before redrawing; size from the
// element, with a fallback for the first layout pass.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = { metric: "val_loss", parameter: "alpha", logX: true };
  }

  async draw(experimentKeys, projectId) {
    const mount = document.getElementById("chart-mount");
    mount.replaceChildren();
    const { metric, parameter, logX } = this.options;

    const results = await this.api.experimentMetricsForChart(experimentKeys, [metric], [parameter]);
    const points = [];
    for (const key of experimentKeys) {
      const result = results[key];
      const series = result && (result.metrics || []).find((m) => m.metricName === metric);
      const x = parseFloat((result && result.params || {})[parameter]);
      if (!series || series.values.length === 0 || !Number.isFinite(x) || (logX && x <= 0)) continue;
      points.push({ key, x, y: series.values[series.values.length - 1],
                    name: result.experimentName || key.slice(0, 9) });
    }
    if (points.length === 0) {
      mount.textContent = `No experiments have both ${metric} and ${parameter}.`;
      return;
    }

    const width = mount.clientWidth || 480;
    const height = mount.clientHeight || 300;
    const margin = { top: 10, right: 16, bottom: 36, left: 52 };
    const x = (logX ? d3.scaleLog() : d3.scaleLinear())
      .domain(d3.extent(points, (p) => p.x)).nice()
      .range([margin.left, width - margin.right]);
    const y = d3.scaleLinear()
      .domain(d3.extent(points, (p) => p.y)).nice()
      .range([height - margin.bottom, margin.top]);

    const svg = d3.select(mount).append("svg").attr("width", width).attr("height", height);
    svg.append("g").attr("transform", `translate(0,${height - margin.bottom})`)
      .call(d3.axisBottom(x).ticks(5, logX ? "~e" : undefined));
    svg.append("g").attr("transform", `translate(${margin.left},0)`).call(d3.axisLeft(y).ticks(5));
    svg.append("text").attr("x", width / 2).attr("y", height - 4)
      .attr("text-anchor", "middle").attr("font-size", 12).text(parameter);
    svg.append("text").attr("transform", "rotate(-90)").attr("x", -height / 2).attr("y", 14)
      .attr("text-anchor", "middle").attr("font-size", 12).text(`final ${metric}`);
    svg.append("g").selectAll("circle").data(points).join("circle")
      .attr("cx", (p) => x(p.x)).attr("cy", (p) => y(p.y)).attr("r", 5)
      .attr("fill", (p) => this.getColor(p.key))
      .append("title").text((p) => `${p.name}\n${parameter}=${p.x}\n${metric}=${p.y.toFixed(4)}`);
  }
}
