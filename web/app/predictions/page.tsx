"use client";

import { useEffect, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { Chart } from "@/components/Chart";
import { MODEL_COLORS, COLORS, axis, legend, tooltip } from "@/lib/chartTheme";
import {
  meta,
  predictionsFile,
  raceFile,
  raceIndex,
} from "@/lib/data";
import type { Meta, PredictionsFile, RaceFile, RaceIndexEntry } from "@/lib/data";

const DEFAULT_MODELS = ["last_value", "torch_gru", "torch_lstm", "linear_trend"];

export default function PredictionsPage() {
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [metaData, setMetaData] = useState<Meta | null>(null);
  const [raceId, setRaceId] = useState<string | null>(null);
  const [race, setRace] = useState<RaceFile | null>(null);
  const [predictions, setPredictions] = useState<PredictionsFile | null>(null);
  const [driver, setDriver] = useState<number | null>(null);
  const [cutoff, setCutoff] = useState<number | null>(null);
  const [models, setModels] = useState<string[]>(DEFAULT_MODELS);

  useEffect(() => {
    raceIndex().then(setIndex);
    meta().then(setMetaData);
  }, []);

  const scoredRaces = useMemo(
    () => (index ?? []).filter((entry) => entry.predictions > 0),
    [index],
  );

  useEffect(() => {
    if (raceId || scoredRaces.length === 0) return;
    setRaceId(scoredRaces[0].id);
  }, [raceId, scoredRaces]);

  useEffect(() => {
    if (!raceId) return;
    setRace(null);
    setPredictions(null);
    raceFile(raceId).then(setRace).catch(() => setRace(null));
    predictionsFile(raceId).then(setPredictions).catch(() => setPredictions(null));
  }, [raceId]);

  const drivers = useMemo(() => {
    if (!predictions) return [];
    const set = new Set(predictions.rows.map((row) => Number(row[1])));
    return [...set].sort((a, b) => a - b);
  }, [predictions]);

  useEffect(() => {
    if (!predictions || drivers.length === 0) return;
    if (driver === null || !drivers.includes(driver)) setDriver(drivers[0]);
  }, [predictions, drivers, driver]);

  const cutoffs = useMemo(() => {
    if (!predictions || driver === null) return [];
    const set = new Set(
      predictions.rows.filter((row) => Number(row[1]) === driver).map((row) => row[0]),
    );
    return [...set].sort((a, b) => a - b);
  }, [predictions, driver]);

  useEffect(() => {
    if (cutoffs.length === 0) {
      setCutoff(null);
      return;
    }
    if (cutoff === null || !cutoffs.includes(cutoff)) setCutoff(cutoffs[0]);
  }, [cutoffs, cutoff]);

  const windowData = useMemo(() => {
    if (!race || driver === null || cutoff === null) return null;
    return (
      race.windows.find(
        (w) => w.cutoff === cutoff && Number(w.driver) === driver,
      ) ?? null
    );
  }, [race, driver, cutoff]);

  const rows = useMemo(() => {
    if (!predictions || driver === null || cutoff === null) return [];
    return predictions.rows.filter(
      (row) => Number(row[1]) === driver && row[0] === cutoff,
    );
  }, [predictions, driver, cutoff]);

  const byModel = useMemo(() => {
    const map = new Map<string, Map<number, { pred: number; actual: number | null }>>();
    for (const [, driverValue, modelIdx, horizon, pred] of rows) {
      const name = metaData?.models[modelIdx] ?? `model${modelIdx}`;
      const perHorizon = map.get(name) ?? new Map();
      perHorizon.set(horizon, {
        pred,
        actual: windowData?.targ[horizon - 1] ?? null,
      });
      map.set(name, perHorizon);
    }
    return map;
  }, [rows, metaData, windowData]);

  const chartOption: EChartsOption = useMemo(() => {
    if (!windowData) return {};
    const historyX = windowData.hist.map((_, i) => i - windowData.hist.length + 1);
    const series: EChartsOption["series"] = [
      {
        name: "History",
        type: "line",
        data: historyX.map((x, i) => [x, windowData.hist[i]]),
        lineStyle: { color: COLORS.white, width: 2 },
        itemStyle: { color: COLORS.white },
      },
      {
        name: "Actual",
        type: "line",
        data: windowData.targ.map((value, i) => [i + 1, value]),
        lineStyle: { color: COLORS.green, type: "dashed", width: 2 },
        itemStyle: { color: COLORS.green },
      },
    ];
    for (const name of models) {
      const perHorizon = byModel.get(name);
      if (!perHorizon) continue;
      series.push({
        name,
        type: "scatter",
        symbolSize: 9,
        itemStyle: { color: MODEL_COLORS[name] ?? COLORS.blue },
        data: [...perHorizon.entries()].map(([horizon, { pred }]) => [horizon, pred]),
      });
    }
    return {
      backgroundColor: "transparent",
      tooltip,
      legend,
      grid: { left: 55, right: 25, top: 34, bottom: 36 },
      xAxis: { type: "value", name: "laps from cutoff", ...axis, minInterval: 1 },
      yAxis: { type: "value", name: "lap time (s)", scale: true, ...axis },
      series,
    };
  }, [windowData, models, byModel]);

  if (!index || !metaData) return <p className="loading">Loading predictions…</p>;

  const allModels = metaData.models;

  return (
    <div>
      <h1>Prediction browser</h1>
      <p className="lede">
        Every model&apos;s precomputed forecast on any scored window — the same paired
        predictions behind the report tables, {index.reduce((sum, e) => sum + e.predictions, 0).toLocaleString()} rows across{" "}
        {scoredRaces.length} held-out races.
      </p>

      <div className="controls">
        <div className="control" style={{ minWidth: 260 }}>
          <label htmlFor="race">Race</label>
          <select
            id="race"
            value={raceId ?? ""}
            onChange={(event) => {
              setRaceId(event.target.value);
              setDriver(null);
              setCutoff(null);
            }}
          >
            {scoredRaces.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.date} · {entry.event} · {entry.split}
              </option>
            ))}
          </select>
        </div>
        <div className="control">
          <label htmlFor="driver">Driver</label>
          <select
            id="driver"
            value={driver ?? ""}
            onChange={(event) => {
              setDriver(Number(event.target.value));
              setCutoff(null);
            }}
          >
            {drivers.map((number) => (
              <option key={number} value={number}>
                #{number}
              </option>
            ))}
          </select>
        </div>
        <div className="control">
          <label htmlFor="cutoff">Cutoff lap</label>
          <select
            id="cutoff"
            value={cutoff ?? ""}
            onChange={(event) => setCutoff(Number(event.target.value))}
          >
            {cutoffs.map((value) => (
              <option key={value} value={value}>
                Lap {value}
                {windowData && windowData.cutoff === value
                  ? ` · ${windowData.comp} · age ${windowData.age}`
                  : ""}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!windowData || !race ? (
        <p className="loading">Loading window…</p>
      ) : (
        <>
          <p className="small muted">
            {race.event} · driver {driver} · cutoff {cutoff} · {windowData.comp} · tyre age{" "}
            {windowData.age} · split {windowData.cutoff !== null ? race.split : ""} · cliff:{" "}
            {windowData.cliff}
            {windowData.onset !== null ? ` (onset +${windowData.onset})` : ""}
          </p>

          <div className="panel">
            <Chart option={chartOption} height={360} />
            <div className="controls" style={{ marginTop: 12 }}>
              {allModels.map((name) => (
                <label key={name} className="small" style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  <input
                    type="checkbox"
                    checked={models.includes(name)}
                    onChange={(event) =>
                      setModels(
                        event.target.checked
                          ? [...models, name]
                          : models.filter((m) => m !== name),
                      )
                    }
                  />
                  {name}
                </label>
              ))}
            </div>
          </div>

          <h2>Forecasts vs actuals</h2>
          <div className="panel" style={{ overflowX: "auto" }}>
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  {[1, 2, 3].map((horizon) => (
                    <th className="num" key={horizon}>
                      h{horizon} pred
                    </th>
                  ))}
                  {[1, 2, 3].map((horizon) => (
                    <th className="num" key={`err-${horizon}`}>
                      h{horizon} err
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {allModels.map((name) => {
                  const perHorizon = byModel.get(name);
                  if (!perHorizon) return null;
                  return (
                    <tr key={name}>
                      <td>{name}</td>
                      {[1, 2, 3].map((horizon) => (
                        <td className="num" key={horizon}>
                          {perHorizon.has(horizon)
                            ? perHorizon.get(horizon)!.pred.toFixed(2)
                            : "—"}
                        </td>
                      ))}
                      {[1, 2, 3].map((horizon) => {
                        const entry = perHorizon.get(horizon);
                        if (!entry || entry.actual === null) {
                          return (
                            <td className="num" key={`err-${horizon}`}>
                              —
                            </td>
                          );
                        }
                        const error = entry.pred - entry.actual;
                        return (
                          <td
                            className="num"
                            key={`err-${horizon}`}
                            style={{
                              color:
                                Math.abs(error) < 0.5
                                  ? COLORS.green
                                  : Math.abs(error) < 1.5
                                    ? COLORS.amber
                                    : COLORS.accent,
                            }}
                          >
                            {error >= 0 ? "+" : ""}
                            {error.toFixed(2)}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          <div className="chips" style={{ marginTop: 12 }}>
            <span className="legend-chip">
              <i style={{ background: COLORS.green }} /> |error| &lt; 0.5 s
            </span>
            <span className="legend-chip">
              <i style={{ background: COLORS.amber }} /> &lt; 1.5 s
            </span>
            <span className="legend-chip">
              <i style={{ background: COLORS.accent }} /> ≥ 1.5 s
            </span>
          </div>
          </div>

          <h2>Closest model per horizon</h2>
          <div className="panel">
            <table>
              <thead>
                <tr>
                  <th>Horizon</th>
                  <th>Model</th>
                  <th className="num">Error (s)</th>
                </tr>
              </thead>
              <tbody>
                {[1, 2, 3].map((horizon) => {
                  let bestName = "—";
                  let bestError: number | null = null;
                  for (const [name, perHorizon] of byModel) {
                    const entry = perHorizon.get(horizon);
                    if (!entry || entry.actual === null) continue;
                    const error = Math.abs(entry.pred - entry.actual);
                    if (bestError === null || error < bestError) {
                      bestError = error;
                      bestName = name;
                    }
                  }
                  return (
                    <tr key={horizon}>
                      <td>h{horizon}</td>
                      <td>{bestName}</td>
                      <td className="num">
                        {bestError === null ? "—" : bestError.toFixed(2)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}