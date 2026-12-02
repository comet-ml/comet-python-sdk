// Distribution of a metric's final value, grouped by a hyperparameter
// (one box per value, e.g. per penalty).
//
// Patterns: experimentMetricsForChart fetches metrics and parameters in one
// request (result.params is {name: value}); a box trace per group; the
// legend shows how many runs each group has.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = { metric: "val_loss", parameter: "penalty" };
  }

  async draw(experimentKeys, projectId) {
    this.plot({ data: [], layout: {} });
    const { metric, parameter } = this.options;

    const results = await this.api.experimentMetricsForChart(
      experimentKeys,
      [metric],
      [parameter]
    );
    const groups = {};
    for (const key of experimentKeys) {
      const result = results[key];
      const series = result && (result.metrics || []).find((m) => m.metricName === metric);
      if (!series || series.values.length === 0) continue;
      const group = String((result.params || {})[parameter] ?? "(not set)");
      (groups[group] = groups[group] || []).push(series.values[series.values.length - 1]);
    }

    const data = Object.keys(groups)
      .sort()
      .map((group) => ({
        type: "box",
        name: `${parameter}=${group} (${groups[group].length})`,
        y: groups[group],
        boxpoints: "all",
      }));
    this.plot({
      data,
      layout: { yaxis: { title: { text: `final ${metric}` } }, showlegend: false },
    });
  }
}
