"use client";

import { useEffect, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { Chart } from "@/components/Chart";
import { MODEL_COLORS, COLORS, axis, legend, tooltip } from "@/lib/chartTheme";
import { metricsFile, raceIndex } from "@/lib/data";
import type { MetricsFile, RaceIndexEntry } from "@/lib/data";
import {
  ablationTable,
  cliffTotals,
  modelAccuracy,
  stintBucketAccuracy,
  stintMedian,
} from "@/lib/aggregate";

type Tab = "accuracy" | "curves" | "cliffs" | "gradients";

const TABS: { id: Tab; label: string }[] = [
  { id: "accuracy", label: "Accuracy" },
  { id: "curves", label: "Curves & ablations" },
  { id: "cliffs", label: "Cliff detection" },
  { id: "gradients", label: "Gradients" },
];

function accuracyBar(rows: { model: string; mae: number; rmse: number }[]): EChartsOption {
  const sorted = [...rows].sort((a, b) => a.mae - b.mae);
  return {
    backgroundColor: "transparent",
    tooltip: { ...tooltip, trigger: "axis", axisPointer: { type: "shadow" } },
    legend: {
      ...legend,
      data: [
        { name: "MAE", itemStyle: { color: COLORS.blue } },
        { name: "RMSE", itemStyle: { color: "#3a4152" } },
      ],
    },
    grid: { left: 150, right: 60, top: 30, bottom: 30 },
    xAxis: { type: "value", name: "seconds", ...axis },
    yAxis: {
      type: "category",
      data: sorted.map((row) => row.model),
      ...axis,
      axisLabel: { ...axis.axisLabel, fontSize: 12 },
    },
    series: [
      {
        name: "MAE",
        type: "bar",
        data: sorted.map((row) => ({
          value: row.mae,
          itemStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue },
        })),
        label: {
          show: true,
          position: "right",
          color: COLORS.muted,
          fontSize: 11,
          formatter: (params) => Number(params.value).toFixed(3),
        },
      },
      {
        name: "RMSE",
        type: "bar",
        data: sorted.map((row) => ({
          value: row.rmse,
          itemStyle: { color: "#3a4152" },
        })),
      },
    ],
  };
}

export default function ResultsPage() {
  const [data, setData] = useState<MetricsFile | null>(null);
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [tab, setTab] = useState<Tab>("accuracy");
  const [split, setSplit] = useState<"validation" | "test">("test");
  const [curveModels, setCurveModels] = useState<string[]>([]);
  const [variant, setVariant] = useState("base");

  useEffect(() => {
    metricsFile().then(setData).catch(() => setData(null));
    raceIndex().then(setIndex).catch(() => setIndex(null));
  }, []);

  const variants = useMemo(() => {
    if (!data) return ["base"];
    const set = new Set<string>(["base"]);
    for (const row of data.ablation_curves) set.add(row.variant ?? "base");
    return [...set].sort();
  }, [data]);

  useEffect(() => {
    if (!data || curveModels.length > 0) return;
    const models = [...new Set(data.curves.map((row) => row.model))].sort();
    setCurveModels(models);
  }, [data, curveModels]);

  if (!data || !index) return <p className="loading">Loading results…</p>;

  const accuracy = modelAccuracy(data.metrics, split);
  const splitRaces = index.filter((entry) => entry.split === split);
  const median = stintMedian(splitRaces.map((entry) => entry.stint_sizes));
  const buckets = stintBucketAccuracy(data.metrics, split, median);
  const cliffs = cliffTotals(data.cliffs, split);
  const ablations = ablationTable(data.curves, data.ablation_curves);
  const curveRows = [...data.curves, ...data.ablation_curves].filter(
    (row) => (row.variant ?? "base") === variant && curveModels.includes(row.model),
  );

  const curveChart: EChartsOption = {
    backgroundColor: "transparent",
    tooltip,
    legend,
    grid: { left: 55, right: 25, top: 34, bottom: 34 },
    xAxis: { type: "value", name: "epoch", ...axis, min: 1 },
    yAxis: { type: "value", name: "validation RMSE (s)", scale: true, ...axis },
    series: curveModels.map((model) => {
      const byEpoch = new Map<number, number[]>();
      for (const row of curveRows.filter((entry) => entry.model === model)) {
        byEpoch.set(row.epoch, [...(byEpoch.get(row.epoch) ?? []), row.validation_rmse_seconds]);
      }
      const points = [...byEpoch.entries()]
        .sort((a, b) => a[0] - b[0])
        .map(([epoch, values]) => [
          epoch,
          values.reduce((total, value) => total + value, 0) / values.length,
        ]);
      return {
        name: model,
        type: "line",
        data: points,
        showSymbol: points.length < 30,
        lineStyle: { color: MODEL_COLORS[model] ?? COLORS.blue, width: 2 },
        itemStyle: { color: MODEL_COLORS[model] ?? COLORS.blue },
      };
    }),
  };

  const gradientChart: EChartsOption = {
    backgroundColor: "transparent",
    tooltip,
    legend,
    grid: { left: 55, right: 25, top: 34, bottom: 40 },
    xAxis: {
      type: "category",
      data: data.input_gradients[0]?.lap_offsets.map(String) ?? [],
      name: "lap offset (0 = most recent)",
      ...axis,
    },
    yAxis: { type: "value", name: "mean |∂pred/∂input|", ...axis },
    series: data.input_gradients.map((row) => ({
      name: `${row.model} (${row.stint_laps}-lap stints, n=${row.n})`,
      type: "line",
      data: row.mean_absolute_gradient,
      lineStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue, width: 2 },
      itemStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue },
    })),
  };

  return (
    <div>
      <h1>Results</h1>
      <p className="lede">
        The eight-model comparison on identical held-out windows, straight from the
        comparison artifact. Every number here is reproducible with{" "}
        <code>python -m tyrecliff compare --ablations</code>.
      </p>

      <div className="tabs">
        {TABS.map(({ id, label }) => (
          <button
            key={id}
            className={`tab ${tab === id ? "active" : ""}`}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "accuracy" && (
        <>
          <div className="controls">
            <div className="control">
              <label htmlFor="split">Split</label>
              <select
                id="split"
                value={split}
                onChange={(event) => setSplit(event.target.value as typeof split)}
              >
                <option value="validation">Validation (2024)</option>
                <option value="test">Test (2025)</option>
              </select>
            </div>
          </div>
          <div className="panel">
            <Chart option={accuracyBar(accuracy)} height={340} />
          </div>
          <div className="panel" style={{ marginTop: 16, overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th className="num">Windows</th>
                  <th className="num">MAE (s)</th>
                  <th className="num">RMSE (s)</th>
                </tr>
              </thead>
              <tbody>
                {accuracy.map((row) => (
                  <tr key={row.model}>
                    <td>{row.model}</td>
                    <td className="num">{row.windows.toLocaleString()}</td>
                    <td className="num">{row.mae.toFixed(3)}</td>
                    <td className="num">{row.rmse.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2>Short vs long stints</h2>
          <p className="small muted">
            Boundary: median stint length {median} laps across {splitRaces.length} {split}{" "}
            races. Errors pool all horizons.
          </p>
          <div className="panel" style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Bucket</th>
                  <th className="num">Windows</th>
                  <th className="num">MAE (s)</th>
                  <th className="num">RMSE (s)</th>
                </tr>
              </thead>
              <tbody>
                {buckets
                  .sort((a, b) =>
                    a.bucket === b.bucket ? a.mae - b.mae : a.bucket.localeCompare(b.bucket),
                  )
                  .map((row) => (
                    <tr key={`${row.model}-${row.bucket}`}>
                      <td>{row.model}</td>
                      <td>
                        <span className={`badge ${row.bucket}`}>{row.bucket}</span>
                      </td>
                      <td className="num">{row.windows.toLocaleString()}</td>
                      <td className="num">{row.mae.toFixed(3)}</td>
                      <td className="num">{row.rmse.toFixed(3)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "curves" && (
        <>
          <div className="controls">
            <div className="control" style={{ minWidth: 320 }}>
              <label htmlFor="variant">Variant</label>
              <select id="variant" value={variant} onChange={(e) => setVariant(e.target.value)}>
                {variants.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="panel">
            <Chart option={curveChart} height={380} />
          </div>
          <h2>Ablation summary — final-epoch validation RMSE (s)</h2>
          <div className="panel" style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Variant</th>
                  {Object.keys(ablations[0]?.values ?? {}).map((model) => (
                    <th className="num" key={model}>
                      {model}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {ablations.map((row) => (
                  <tr key={row.variant}>
                    <td>{row.variant}</td>
                    {Object.values(row.values).map((value, i) => (
                      <td className="num" key={i}>
                        {value === null ? "—" : value.toFixed(3)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="small muted" style={{ marginTop: 8 }}>
            Variants average seeds 42–44 at the final epoch; the base row is the single frozen
            seed-42 fit. Fixed 20 epochs, no early stopping; differences below ~0.1 s are
            within seed noise. Baselines are not retrained per variant.
          </p>
        </>
      )}

      {tab === "cliffs" && (
        <>
          <div className="controls">
            <div className="control">
              <label htmlFor="cliff-split">Split</label>
              <select
                id="cliff-split"
                value={split}
                onChange={(event) => setSplit(event.target.value as typeof split)}
              >
                <option value="validation">Validation</option>
                <option value="test">Test</option>
              </select>
            </div>
          </div>
          <div className="panel" style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th className="num">Observed</th>
                  <th className="num">Matched</th>
                  <th className="num">Missed</th>
                  <th className="num">False alarms</th>
                  <th className="num">Onset MAE (laps)</th>
                </tr>
              </thead>
              <tbody>
                {cliffs.map((row) => (
                  <tr key={row.model}>
                    <td>{row.model}</td>
                    <td className="num">{row.observed}</td>
                    <td className="num">{row.matched}</td>
                    <td className="num">{row.missed}</td>
                    <td className="num">{row.falseAlarm.toLocaleString()}</td>
                    <td className="num">{row.onsetMae === null ? "—" : row.onsetMae.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="small muted" style={{ marginTop: 8 }}>
            Censored windows are excluded from classification. Two regimes: conservative
            detectors (few false alarms, low recall) versus trend extrapolators that fire on
            stable stints. Counts use the original cliff label; 49% of test events recover on
            the same tyres within five laps — persistent-only re-scoring shrinks every match
            count (correction audit, 2026-12-15).
          </p>
        </>
      )}

      {tab === "gradients" && (
        <>
          <div className="panel">
            <Chart option={gradientChart} height={380} />
          </div>
          <p className="small muted" style={{ marginTop: 8 }}>
            Mean absolute gradient of the one-lap forecast with respect to each input lap, on
            the longest validation stints. Recency dominates every model — the mechanism
            behind last value&apos;s accuracy lead.
          </p>
        </>
      )}
    </div>
  );
}