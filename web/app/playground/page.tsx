"use client";

import { useEffect, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { Chart } from "@/components/Chart";
import { Slider } from "@/components/Slider";
import { COLORS, axis, legend, tooltip } from "@/lib/chartTheme";
import { FLAGS, caseFile, raceFile, raceIndex } from "@/lib/data";
import type { Case, RaceFile, RaceIndexEntry } from "@/lib/data";
import {
  forecast,
  planFor,
  recommended,
  remainingSeconds,
  simulate,
  type Forecaster,
  type Plan,
} from "@/lib/simulator";

const SWEEP_LOSSES = Array.from({ length: 71 }, (_, i) => 5 + i * 0.5);

function stintEnds(race: RaceFile, driver: number): number[] {
  const byStint = new Map<number, number>();
  race.laps.driver.forEach((d, i) => {
    if (d !== driver || race.laps.flags[i] !== FLAGS.eligible) return;
    const stint = race.laps.stint[i];
    if (stint === null) return;
    byStint.set(stint, Math.max(byStint.get(stint) ?? 0, race.laps.lap[i]));
  });
  return [...byStint.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([, end]) => end);
}

function recordedStop(
  ends: number[],
  cutoff: number,
  distance: number,
): number | null {
  const stops = ends.slice(0, -1).filter((end) => cutoff < end && end <= distance);
  return stops.length > 0 ? stops[0] : null;
}

function stopCurveChart(
  stops: Plan[],
  stayOut: Plan,
  recorded: Plan | null,
  best: Plan | null,
): EChartsOption {
  const series: EChartsOption["series"] = [
    {
      name: "One stop at lap",
      type: "line",
      data: stops.map((plan) => [plan.stopLap, remainingSeconds(plan)]),
      lineStyle: { color: COLORS.blue, width: 2 },
      itemStyle: { color: COLORS.blue },
      symbolSize: 5,
    },
    {
      name: "Stay out",
      type: "line",
      data: [
        [stops[0]?.stopLap ?? 1, remainingSeconds(stayOut)],
        [stops[stops.length - 1]?.stopLap ?? 2, remainingSeconds(stayOut)],
      ],
      lineStyle: { color: COLORS.muted, type: "dotted", width: 2 },
      symbol: "none",
    },
  ];
  if (best) {
    series.push({
      name: "Best stop",
      type: "scatter",
      symbolSize: 16,
      symbol: "pin",
      itemStyle: { color: COLORS.green },
      data: [[best.stopLap, remainingSeconds(best)]],
    });
  }
  if (recorded?.stopLap !== null && recorded !== null) {
    series.push({
      name: "Recorded stop",
      type: "scatter",
      symbolSize: 14,
      symbol: "diamond",
      itemStyle: { color: COLORS.accent },
      data: [[recorded.stopLap, remainingSeconds(recorded)]],
    });
  }
  return {
    backgroundColor: "transparent",
    tooltip,
    legend,
    grid: { left: 60, right: 25, top: 34, bottom: 36 },
    xAxis: { type: "value", name: "pit-in lap", ...axis, minInterval: 1 },
    yAxis: { type: "value", name: "remaining race time (s)", scale: true, ...axis },
    series,
  };
}

function sweepChart(
  stayOutSeconds: number,
  bestTotals: (number | null)[],
  crossover: number | null,
): EChartsOption {
  const series: EChartsOption["series"] = [
    {
      name: "Stay out",
      type: "line",
      data: SWEEP_LOSSES.map((loss) => [loss, stayOutSeconds]),
      lineStyle: { color: COLORS.muted, type: "dotted", width: 2 },
      symbol: "none",
    },
    {
      name: "Best one stop",
      type: "line",
      data: SWEEP_LOSSES.map((loss, i) => [loss, bestTotals[i]]),
      lineStyle: { color: COLORS.blue, width: 2 },
      itemStyle: { color: COLORS.blue },
      symbol: "none",
    },
  ];
  return {
    backgroundColor: "transparent",
    tooltip,
    legend,
    grid: { left: 60, right: 25, top: 34, bottom: 36 },
    xAxis: { type: "value", name: "pit loss (s)", ...axis },
    yAxis: { type: "value", name: "remaining race time (s)", scale: true, ...axis },
    series: crossover === null ? series : [
      ...series,
      {
        name: "break-even",
        type: "line",
        markLine: {
          symbol: "none",
          lineStyle: { color: COLORS.accent, type: "dashed" },
          label: {
            color: COLORS.accent,
            formatter: `flip ≈ ${crossover.toFixed(1)} s`,
          },
          data: [{ xAxis: crossover }],
        },
        data: [],
      },
    ],
  };
}

export default function PlaygroundPage() {
  const [cases, setCases] = useState<Case[] | null>(null);
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [source, setSource] = useState<"frozen" | "custom">("frozen");
  const [caseName, setCaseName] = useState<string | null>(null);
  const [raceId, setRaceId] = useState<string | null>(null);
  const [race, setRace] = useState<RaceFile | null>(null);
  const [driver, setDriver] = useState<number | null>(null);
  const [cutoff, setCutoff] = useState<number | null>(null);

  const [fresh, setFresh] = useState(80);
  const [degradation, setDegradation] = useState(0.03);
  const [loss, setLoss] = useState(23);
  const [oldDeg, setOldDeg] = useState(0);
  const [forecaster, setForecaster] = useState<Forecaster>("linear");

  useEffect(() => {
    caseFile().then((file) => {
      setCases(file.cases);
      setCaseName(file.cases[0]?.name ?? null);
    });
    raceIndex().then(setIndex);
  }, []);

  const frozenCase = useMemo(
    () => cases?.find((item) => item.name === caseName) ?? null,
    [cases, caseName],
  );

  useEffect(() => {
    if (source !== "frozen" || !frozenCase) return;
    setRaceId(frozenCase.race_id);
  }, [source, frozenCase]);

  useEffect(() => {
    if (!raceId) return;
    setRace(null);
    raceFile(raceId).then(setRace).catch(() => setRace(null));
  }, [raceId]);

  const windows = useMemo(() => {
    if (!race) return [];
    return race.windows.filter((w) => Number(w.driver) === (driver ?? Number.NaN));
  }, [race, driver]);

  const drivers = useMemo(() => {
    if (!race) return [];
    const set = new Set(race.windows.map((w) => Number(w.driver)));
    return [...set].sort((a, b) => a - b);
  }, [race]);

  useEffect(() => {
    if (source !== "custom" || !race || drivers.length === 0) return;
    if (driver === null || !drivers.includes(driver)) setDriver(drivers[0]);
  }, [source, race, drivers, driver]);

  useEffect(() => {
    if (source !== "custom") return;
    if (cutoff === null || !windows.some((w) => w.cutoff === cutoff)) {
      setCutoff(windows[0]?.cutoff ?? null);
    }
  }, [source, windows, cutoff]);

  const active = useMemo(() => {
    if (source === "frozen" && frozenCase) {
      return {
        raceId: frozenCase.race_id,
        driver: Number(frozenCase.driver),
        cutoff: frozenCase.cutoff_lap,
        distance: frozenCase.scheduled_laps,
        actualStop: frozenCase.actual_stop_lap,
        defaultFresh: frozenCase.fresh_tyre.first_lap_seconds,
        defaultDeg: frozenCase.fresh_tyre.degradation_seconds_per_lap,
        caseLosses: frozenCase.pit_loss_seconds,
        name: frozenCase.name,
      };
    }
    if (race && driver !== null && cutoff !== null) {
      const window = race.windows.find((w) => w.cutoff === cutoff && Number(w.driver) === driver);
      if (!window) return null;
      return {
        raceId: race.id,
        driver,
        cutoff,
        distance: race.distance,
        actualStop: recordedStop(stintEnds(race, driver), cutoff, race.distance),
        defaultFresh: window.hist[window.hist.length - 1],
        defaultDeg: 0.03,
        caseLosses: [20, 23, 26],
        name: `${race.event} · driver ${driver} · lap ${cutoff}`,
      };
    }
    return null;
  }, [source, frozenCase, race, driver, cutoff]);

  const windowData = useMemo(() => {
    if (!race || !active) return null;
    return (
      race.windows.find(
        (w) => w.cutoff === active.cutoff && Number(w.driver) === active.driver,
      ) ?? null
    );
  }, [race, active]);

  const caseKey = `${source}:${active?.raceId}:${active?.driver}:${active?.cutoff}`;
  const [appliedKey, setAppliedKey] = useState<string | null>(null);
  useEffect(() => {
    if (!active || appliedKey === caseKey) return;
    setAppliedKey(caseKey);
    setFresh(active.defaultFresh);
    setDegradation(active.defaultDeg);
    setLoss(active.caseLosses[Math.floor(active.caseLosses.length / 2)] ?? 23);
  }, [active, appliedKey, caseKey]);

  const result = useMemo(() => {
    if (!windowData || !active) return null;
    const horizon = 3;
    const values = forecast(windowData.hist, horizon, forecaster);
    const replay = simulate({
      cutoffLap: active.cutoff,
      raceLaps: active.distance,
      currentForecast: values,
      freshTyre: { firstLapSeconds: fresh, degradationSecondsPerLap: degradation },
      pitLossSeconds: loss,
      currentDegradationSecondsPerLap: oldDeg,
    });
    const best = replay.stops.length
      ? replay.stops.reduce((a, b) =>
          remainingSeconds(a) <= remainingSeconds(b) ? a : b,
        )
      : null;
    let recorded: Plan | null = null;
    if (active.actualStop !== null) {
      try {
        recorded = planFor(replay, active.actualStop);
      } catch {
        recorded = null;
      }
    }
    const sweep = SWEEP_LOSSES.map((sweepLoss) => {
      const sweepReplay = simulate({
        cutoffLap: active.cutoff,
        raceLaps: active.distance,
        currentForecast: values,
        freshTyre: { firstLapSeconds: fresh, degradationSecondsPerLap: degradation },
        pitLossSeconds: sweepLoss,
        currentDegradationSecondsPerLap: oldDeg,
      });
      return sweepReplay.stops.length
        ? Math.min(...sweepReplay.stops.map(remainingSeconds))
        : null;
    });
    const stayOutSeconds = remainingSeconds(replay.stayOut);
    const crossover =
      sweep.findIndex((total) => total !== null && total >= stayOutSeconds) >= 0
        ? SWEEP_LOSSES[
            sweep.findIndex((total) => total !== null && total >= stayOutSeconds)
          ]
        : null;

    let breakEven: number | null = null;
    const floor = windowData.hist[windowData.hist.length - 1] - 5;
    let pace = fresh;
    while (pace - 0.1 > floor) {
      pace -= 0.1;
      const probe = simulate({
        cutoffLap: active.cutoff,
        raceLaps: active.distance,
        currentForecast: values,
        freshTyre: { firstLapSeconds: pace, degradationSecondsPerLap: degradation },
        pitLossSeconds: loss,
        currentDegradationSecondsPerLap: oldDeg,
      });
      if (recommended(probe).stopLap !== null) {
        breakEven = pace;
        break;
      }
    }

    return {
      replay,
      best,
      recorded,
      stayOutSeconds,
      sweep,
      crossover,
      breakEven,
      selected: recommended(replay),
    };
  }, [windowData, active, forecaster, fresh, degradation, loss, oldDeg]);

  if (!cases || !index) return <p className="loading">Loading cases…</p>;

  const minFresh = active
    ? Math.min((windowData?.hist[windowData.hist.length - 1] ?? fresh) - 3, active.defaultFresh - 0.5)
    : 60;
  const maxFresh = active
    ? Math.max((windowData?.hist[windowData.hist.length - 1] ?? fresh) + 3, active.defaultFresh + 0.5)
    : 120;

  return (
    <div>
      <h1>Strategy lab</h1>
      <p className="lede">
        One-stop counterfactual replay from a single fixed-cutoff forecast. Change the
        assumptions and watch the decision move — the frozen 2025 cases keep the pre-registered
        ADR 0005 defaults, including a 0.0 s fresh-tyre gain that a 2026-12-15
        difference-in-differences measurement puts at ~1.3 s. Traffic, undercuts and
        neutralizations are outside this model.
      </p>

      <div className="controls">
        <div className="control">
          <label htmlFor="source">Case source</label>
          <select
            id="source"
            value={source}
            onChange={(event) => setSource(event.target.value as typeof source)}
          >
            <option value="frozen">Frozen 2025 cases</option>
            <option value="custom">Custom window</option>
          </select>
        </div>
        {source === "frozen" ? (
          <div className="control" style={{ minWidth: 340 }}>
            <label htmlFor="case">Case</label>
            <select
              id="case"
              value={caseName ?? ""}
              onChange={(event) => setCaseName(event.target.value)}
            >
              {cases.map((item) => (
                <option key={item.name} value={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <>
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
                {index
                  .filter((entry) => entry.split !== "train" && entry.windows > 0)
                  .map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.date} · {entry.event}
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
              <label htmlFor="cutoff">Cutoff</label>
              <select
                id="cutoff"
                value={cutoff ?? ""}
                onChange={(event) => setCutoff(Number(event.target.value))}
              >
                {windows.map((w) => (
                  <option key={w.cutoff} value={w.cutoff}>
                    Lap {w.cutoff} · {w.comp} · age {w.age}
                  </option>
                ))}
              </select>
            </div>
          </>
        )}
      </div>

      {!active || !windowData || !result ? (
        <p className="loading">Loading window…</p>
      ) : (
        <>
          <div className="controls">
            <Slider
              id="fresh"
              label="Fresh first lap (s)"
              value={fresh}
              min={Math.floor(minFresh * 20) / 20}
              max={Math.ceil(maxFresh * 20) / 20}
              step={0.05}
              format={(v) => v.toFixed(2)}
              onChange={setFresh}
            />
            <Slider
              id="deg"
              label="Degradation (s/lap)"
              value={degradation}
              min={0}
              max={0.15}
              step={0.005}
              format={(v) => v.toFixed(3)}
              onChange={setDegradation}
            />
            <Slider
              id="loss"
              label="Pit loss (s)"
              value={loss}
              min={5}
              max={40}
              step={0.5}
              format={(v) => v.toFixed(1)}
              onChange={setLoss}
            />
            <Slider
              id="old-deg"
              label="Old-tyre degradation (s/lap)"
              value={oldDeg}
              min={0}
              max={0.15}
              step={0.005}
              format={(v) => v.toFixed(3)}
              onChange={setOldDeg}
            />
            <div className="control">
              <label>Forecaster</label>
              <div className="tabs" style={{ marginBottom: 0 }}>
                <button
                  className={`tab ${forecaster === "linear" ? "active" : ""}`}
                  onClick={() => setForecaster("linear")}
                >
                  linear (ADR 0005)
                </button>
                <button
                  className={`tab ${forecaster === "last" ? "active" : ""}`}
                  onClick={() => setForecaster("last")}
                >
                  last value
                </button>
              </div>
            </div>
          </div>

          <div className="metric-grid">
            <div className="metric">
              <div className="label">Stay out</div>
              <div className="value">{result.stayOutSeconds.toFixed(0)} s</div>
            </div>
            <div className="metric">
              <div className="label">Best stop</div>
              <div className="value">
                {result.best ? `lap ${result.best.stopLap}` : "—"}
              </div>
              <div className="small muted">
                {result.best ? `${remainingSeconds(result.best).toFixed(0)} s` : "no stop wins"}
              </div>
            </div>
            <div className="metric">
              <div className="label">Selected</div>
              <div style={{ marginTop: 6 }}>
                {result.selected.stopLap === null ? (
                  <span className="decision stay">STAY OUT</span>
                ) : (
                  <span className="decision pit">PIT · LAP {result.selected.stopLap}</span>
                )}
              </div>
            </div>
            <div className="metric">
              <div className="label">Gain vs recorded</div>
              <div className="value">
                {result.recorded
                  ? `${(remainingSeconds(result.recorded) - remainingSeconds(result.selected)).toFixed(1)} s`
                  : "—"}
              </div>
              <div className="small muted">
                {active.actualStop !== null ? `recorded stop lap ${active.actualStop}` : "driver stayed out"}
              </div>
            </div>
          </div>

          <div className="panel">
            <h3 style={{ marginTop: 0 }}>One-stop totals by pit-in lap</h3>
            <Chart
              option={stopCurveChart(
                result.replay.stops,
                result.replay.stayOut,
                result.recorded,
                result.best,
              )}
              height={360}
            />
          </div>

          <div className="panel" style={{ marginTop: 16 }}>
            <h3 style={{ marginTop: 0 }}>Decision across the pit-loss range</h3>
            <Chart
              option={sweepChart(result.stayOutSeconds, result.sweep, result.crossover)}
              height={320}
            />
            {result.crossover === null ? (
              <div className="callout">
                Pitting wins across the whole 5–40 s loss range under these assumptions.
              </div>
            ) : result.crossover <= 5 ? (
              <div className="callout">
                Staying out wins across the whole 5–40 s loss range under these assumptions.
              </div>
            ) : (
              <div className="callout">
                The decision flips at ≈ {result.crossover.toFixed(1)} s pit loss.
              </div>
            )}
          </div>

          <p className="small muted" style={{ marginTop: 12 }}>
            {active.name} · cutoff {active.cutoff}/{active.distance} ·{" "}
            {result.breakEven === null
              ? `no stop beats staying out at ${loss.toFixed(1)} s loss even with the fresh first lap 5 s quicker than the last observed lap`
              : `break-even at ${loss.toFixed(1)} s loss: any stop wins once the fresh first lap is ≤ ${result.breakEven.toFixed(2)} s (current anchor ${fresh.toFixed(2)} s)`}
          </p>
        </>
      )}
    </div>
  );
}