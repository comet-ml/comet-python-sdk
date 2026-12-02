// An HTML leaderboard instead of a chart.
//
// Patterns: a panel that never calls this.plot shows its own HTML;
// this.print(html) appends to the panel; escape every value that comes from
// the server (experiment names are user input, and this is innerHTML); link
// each row to its experiment with api.experimentURL.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = {
      metric: "val_accuracy",
      lowerIsBetter: false,
      parameters: ["alpha", "epochs", "penalty"],
      limit: 10,
    };
  }

  escape(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async draw(experimentKeys, projectId) {
    this.clear();
    const { metric, lowerIsBetter, parameters, limit } = this.options;
    if (experimentKeys.length === 0) {
      this.print("<p>No experiments selected.</p>");
      return;
    }

    const results = await this.api.experimentMetricsForChart(experimentKeys, [metric], parameters);
    const rows = [];
    for (const key of experimentKeys) {
      const result = results[key];
      const series = result && (result.metrics || []).find((m) => m.metricName === metric);
      if (!series || series.values.length === 0) continue;
      rows.push({
        key,
        name: result.experimentName || key.slice(0, 9),
        value: series.values[series.values.length - 1],
        params: result.params || {},
      });
    }
    rows.sort((a, b) => (lowerIsBetter ? a.value - b.value : b.value - a.value));

    const header = ["#", "experiment", `final ${metric}`, ...parameters]
      .map((h) => `<th style="text-align:left;padding:2px 8px">${this.escape(h)}</th>`)
      .join("");
    const body = rows
      .slice(0, limit)
      .map((row, index) => {
        const cells = [
          index + 1,
          `<a href="${this.escape(this.api.experimentURL(row.key))}" target="_blank">` +
            `${this.escape(row.name)}</a>`,
          Number(row.value).toFixed(4),
          ...parameters.map((p) => this.escape(row.params[p] ?? "-")),
        ];
        return `<tr>${cells.map((c) => `<td style="padding:2px 8px">${c}</td>`).join("")}</tr>`;
      })
      .join("");
    this.print(`<table style="border-collapse:collapse;font-size:13px">` +
               `<tr>${header}</tr>${body}</table>`);
  }
}
