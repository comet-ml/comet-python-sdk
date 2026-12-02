// One experiment at a time: pick a run, show its per_class_metrics.csv asset.
//
// Patterns: this.select(label, options, parentId, format) adds a dropdown
// that calls drawOne(value); draw() builds the selector and drawOne() does
// the work; read a logged asset with experimentAssetByName; remember the
// user's choice in the panel's store (api.store / api.getFromStore), which
// persists per panel; handle a run that lacks the asset.
class MyPanel extends Comet.Panel {
  setup() {
    this.options = { asset: "per_class_metrics.csv" };
  }

  escape(value) {
    return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  async draw(experimentKeys, projectId) {
    if (experimentKeys.length === 0) {
      this.print("<p>No experiments selected.</p>");
      return;
    }
    const names = Object.fromEntries(
      await Promise.all(experimentKeys.map(async (key) => [key, await this.api.experimentName(key, 50)]))
    );
    let selected = await this.api.getFromStore("selected").catch(() => null);
    if (!experimentKeys.includes(selected)) selected = experimentKeys[0];

    const select = this.select("Experiment: ", experimentKeys, null, (key) => names[key]);
    select.value = selected;
    await this.drawOne(selected);
  }

  async drawOne(experimentKey) {
    this.clear();
    this.api.store("selected", experimentKey).catch(() => {}); // remember, don't block on it

    let csv;
    try {
      csv = await this.api.experimentAssetByName(experimentKey, this.options.asset);
    } catch (error) {
      csv = null;
    }
    if (typeof csv !== "string" || csv.trim() === "") {
      this.print(`<p>This experiment has no ${this.escape(this.options.asset)}.</p>`);
      return;
    }

    const [header, ...lines] = csv.trim().split("\n").map((line) => line.split(","));
    const th = header.map((h) => `<th style="text-align:left;padding:2px 8px">${this.escape(h)}</th>`);
    const rows = lines.map(
      (cells) => `<tr>${cells.map((c) => `<td style="padding:2px 8px">${this.escape(c)}</td>`).join("")}</tr>`
    );
    this.print(`<table style="border-collapse:collapse;font-size:13px"><tr>${th.join("")}</tr>` +
               `${rows.join("")}</table>`);
  }
}
