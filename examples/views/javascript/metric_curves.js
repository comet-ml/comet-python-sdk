// Metric curves: one line per experiment and metric, in each experiment's
// dashboard color.
//
// Patterns: options with defaults in setup(); an empty plot while loading;
// one batched request for all experiments (experimentMetricsForChart);
// this.getColor(key) so colors match the rest of the view.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = {
      metrics: ["train_loss", "val_loss"],
      xAxis: "steps", // or "epochs", "timestamps", "durations"
    };
  }

  async draw(experimentKeys, projectId) {
    this.plot({ data: [], layout: {} }); // empty while loading
    if (experimentKeys.length === 0) return;

    const results = await this.api.experimentMetricsForChart(
      experimentKeys,
      this.options.metrics
    );
    const data = [];
    for (const key of experimentKeys) {
      const result = results[key];
      if (!result || result.empty) continue;
      for (const metric of result.metrics || []) {
        data.push({
          type: "scatter",
          mode: "lines",
          name: `${result.experimentName || key.slice(0, 9)} ${metric.metricName}`,
          x: metric[this.options.xAxis],
          y: metric.values,
          line: {
            color: this.getColor(key),
            dash: metric.metricName.startsWith("val") ? "solid" : "dot",
          },
        });
      }
    }
    this.plot({
      data,
      layout: {
        showlegend: true,
        xaxis: { title: { text: this.options.xAxis } },
        yaxis: { title: { text: this.options.metrics.join(", ") } },
      },
    });
  }
}
