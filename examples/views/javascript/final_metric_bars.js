// Final value of one metric per experiment, as sorted bars.
//
// Patterns: per-experiment requests run in parallel with Promise.all;
// summary values arrive as strings, so parse them; experiments without the
// metric are skipped, not drawn as zero; "best" depends on the metric.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = { metric: "val_accuracy", lowerIsBetter: false };
  }

  async draw(experimentKeys, projectId) {
    this.plot({ data: [], layout: {} });
    const { metric, lowerIsBetter } = this.options;

    const rows = await Promise.all(
      experimentKeys.map(async (key) => {
        const [summary, name] = await Promise.all([
          this.api.experimentMetricsSummary(key, metric),
          this.api.experimentName(key, 40),
        ]);
        const value = summary ? parseFloat(summary.valueCurrent) : NaN;
        return { key, name, value };
      })
    );
    const present = rows.filter((row) => Number.isFinite(row.value));
    present.sort((a, b) => (lowerIsBetter ? a.value - b.value : b.value - a.value));

    this.plot({
      data: [
        {
          type: "bar",
          x: present.map((row) => row.name),
          y: present.map((row) => row.value),
          marker: { color: present.map((row) => this.getColor(row.key)) },
        },
      ],
      layout: {
        yaxis: { title: { text: `final ${metric}` } },
        xaxis: { automargin: true },
      },
    });
  }
}
