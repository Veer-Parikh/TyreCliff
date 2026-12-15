"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import type { EChartsOption } from "echarts";
import { Chart } from "@/components/Chart";
import { MODEL_COLORS, COLORS, axis, legend, tooltip } from "@/lib/chartTheme";
import { lapChartOption } from "@/lib/lapChart";
import {
  caseFile,
  meta,
  metricsFile,
  raceFile,
  raceIndex,
} from "@/lib/data";
import type {
  Case,
  Meta,
  MetricsFile,
  RaceFile,
  RaceIndexEntry,
} from "@/lib/data";
import { cliffTotals, modelAccuracy } from "@/lib/aggregate";
import { forecast, planFor, recommended, remainingSeconds, simulate } from "@/lib/simulator";

interface HeroData {
  race: RaceFile | null;
  driver: number | null;
  cliffLaps: number[];
  raceId: string | null;
}

function maeBar(rows: { model: string; mae: number }[]): EChartsOption {
  const sorted = [...rows].sort((a, b) => a.mae - b.mae);
  return {
    backgroundColor: "transparent",
    tooltip: { ...tooltip, trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { left: 150, right: 40, top: 10, bottom: 30 },
    xAxis: { type: "value", name: "MAE (s)", ...axis },
    yAxis: {
      type: "category",
      data: sorted.map((row) => row.model),
      ...axis,
      axisLabel: { ...axis.axisLabel, fontSize: 12 },
    },
    series: [
      {
        type: "bar",
        data: sorted.map((row) => ({
          value: row.mae,
          itemStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue },
        })),
        label: { show: true, position: "right", color: COLORS.muted, fontSize: 11 },
        barWidth: "62%",
      },
    ],
  };
}

function gradientLine(rows: MetricsFile["input_gradients"]): EChartsOption {
  return {
    backgroundColor: "transparent",
    tooltip,
    legend,
    grid: { left: 55, right: 25, top: 34, bottom: 40 },
    xAxis: {
      type: "category",
      data: rows[0]?.lap_offsets.map(String) ?? [],
      name: "lap offset (0 = most recent)",
      ...axis,
    },
    yAxis: { type: "value", name: "mean |∂pred/∂input|", ...axis },
    series: rows.map((row) => ({
      name: row.model,
      type: "line",
      data: row.mean_absolute_gradient,
      lineStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue, width: 2 },
      itemStyle: { color: MODEL_COLORS[row.model] ?? COLORS.blue },
    })),
  };
}


export default function StoryPage() {
  const [metaData, setMetaData] = useState<Meta | null>(null);
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [metrics, setMetrics] = useState<MetricsFile | null>(null);
  const [hero, setHero] = useState<HeroData>({ race: null, driver: null, cliffLaps: [], raceId: null });
  const [strategy, setStrategy] = useState<{
    caseData: Case | null;
    race: RaceFile | null;
    stops: { stopLap: number | null; remaining: number }[];
    stayOut: number;
    selectedStop: number | null;
    recordedGain: number | null;
    loss: number;
  } | null>(null);

  useEffect(() => {
    Promise.all([meta(), raceIndex(), metricsFile()])
      .then(([m, idx, met]) => {
        setMetaData(m);
        setIndex(idx);
        setMetrics(met);
      })
      .catch(() => undefined);
  }, []);

  // Hero chart: the test race with the most observed cliffs, most-affected driver.
  useEffect(() => {
    if (!index) return;
    const candidates = index.filter((entry) => entry.split === "test" && entry.cliffs > 0);
    if (candidates.length === 0) return;
    const best = candidates.reduce((a, b) => (b.cliffs > a.cliffs ? b : a));
    raceFile(best.id)
      .then((race) => {
        const counts = new Map<number, number>();
        for (const w of race.windows) {
          if (w.cliff !== "observed") continue;
          const d = Number(w.driver);
          counts.set(d, (counts.get(d) ?? 0) + 1);
        }
        let driver: number | null = null;
        let most = 0;
        for (const [d, count] of counts) {
          if (count > most) {
            most = count;
            driver = d;
          }
        }
        setHero({
          race,
          driver,
          raceId: race.id,
          cliffLaps: race.windows
            .filter((w) => w.cliff === "observed" && Number(w.driver) === driver)
            .map((w) => w.cutoff),
        });
      })
      .catch(() => undefined);
  }, [index]);

  // Strategy vignette: the first frozen case under the pre-registered forecaster.
  useEffect(() => {
    caseFile()
      .then(async (file) => {
        const caseData = file.cases[0];
        if (!caseData) return;
        const race = await raceFile(caseData.race_id);
        const window = race.windows.find(
          (w) => w.cutoff === caseData.cutoff_lap && Number(w.driver) === Number(caseData.driver),
        );
        if (!window) return;
        const loss = caseData.pit_loss_seconds[Math.floor(caseData.pit_loss_seconds.length / 2)] ?? 23;
        const values = forecast(window.hist, 3, "linear");
        const replay = simulate({
          cutoffLap: caseData.cutoff_lap,
          raceLaps: caseData.scheduled_laps,
          currentForecast: values,
          freshTyre: {
            firstLapSeconds: caseData.fresh_tyre.first_lap_seconds,
            degradationSecondsPerLap: caseData.fresh_tyre.degradation_seconds_per_lap,
          },
          pitLossSeconds: loss,
        });
        let recordedGain: number | null = null;
        if (caseData.actual_stop_lap !== null) {
          try {
            const recorded = planFor(replay, caseData.actual_stop_lap);
            recordedGain =
              remainingSeconds(recorded) - remainingSeconds(recommended(replay));
          } catch {
            recordedGain = null;
          }
        }
        setStrategy({
          caseData,
          race,
          stops: replay.stops.map((plan) => ({
            stopLap: plan.stopLap,
            remaining: remainingSeconds(plan),
          })),
          stayOut: remainingSeconds(replay.stayOut),
          selectedStop: recommended(replay).stopLap,
          recordedGain,
          loss,
        });
      })
      .catch(() => undefined);
  }, []);

  const accuracy = useMemo(
    () => (metrics ? modelAccuracy(metrics.metrics, "test") : []),
    [metrics],
  );
  const cliffs = useMemo(
    () => (metrics ? cliffTotals(metrics.cliffs, "test") : []),
    [metrics],
  );

  if (!metaData || !index || !metrics) {
    return <p className="loading">Loading the story…</p>;
  }

  return (
    <div>
      <div className="hero">
        <div className="kicker">2023–2025 · 70 real races · 8 forecasters</div>
        <h1>
          Can you read the tyre cliff{" "}
          <span className="gradient-text no-wrap">early enough</span> to act on it?
        </h1>
        <p className="lede">
          TyreCliff forecasts F1 lap times from five laps of same-stint history at every lap-end
          cutoff, asks whether degradation cliffs are detectable ahead of time, and replays
          one-stop pit strategies on real races — under assumptions frozen before anyone looked
          at the outcomes.
        </p>
        <div className="metric-grid">
          <div className="metric">
            <div className="label">Races</div>
            <div className="value">{metaData.counts.races}</div>
          </div>
          <div className="metric">
            <div className="label">Laps</div>
            <div className="value">{metaData.counts.laps.toLocaleString()}</div>
          </div>
          <div className="metric">
            <div className="label">Windows</div>
            <div className="value">{metaData.counts.windows.toLocaleString()}</div>
          </div>
          <div className="metric">
            <div className="label">Paired predictions</div>
            <div className="value">{metaData.counts.predictions.toLocaleString()}</div>
          </div>
          <div className="metric">
            <div className="label">Forecasters</div>
            <div className="value">{metaData.models.length}</div>
          </div>
        </div>
      </div>

      <div className="section">
        <div className="kicker">01</div>
        <h2>The decision</h2>
        <p>
          A driver&apos;s laps are getting slower. Pitting restores pace but costs pit-lane time —
          there has to be enough race left to earn it back. Every number on this site comes from
          one protocol: predict at the end of an observed lap using only what was visible then,
          score eight forecasters on identical windows, and keep races intact in chronological
          folds (2023 train, 2024 validation, 2025 test).
        </p>
      </div>

      <div className="section">
        <div className="kicker">02</div>
        <h2>The data</h2>
        <p>
          Formula 1 moved live timing behind an F1TV subscription in October 2026; the original
          FastF1 collector died with HTTP 401s. The project pivoted to the free OpenF1 API and
          collected {metaData.counts.races} races across {metaData.counts.laps.toLocaleString()}{" "}
          laps with zero failures. Below: one real race, colored by compound, with pit and
          caution laps marked and observed cliff cutoffs dashed.
        </p>
        {hero.race && hero.driver !== null ? (
          <div className="panel">
            <p className="small muted" style={{ marginBottom: 8 }}>
              {hero.race.event} · {hero.race.date} · driver #{hero.driver} ·{" "}
              {hero.cliffLaps.length} observed cliff cutoffs
            </p>
            <Chart
              option={lapChartOption(hero.race, hero.driver, hero.cliffLaps)}
              height={420}
            />
          </div>
        ) : (
          <p className="muted">Loading the hero race…</p>
        )}
        <p className="small muted" style={{ marginTop: 8 }}>
          Explore every race in the <Link href="/explorer">Race explorer</Link>.
        </p>
      </div>

      <div className="section">
        <div className="kicker">03</div>
        <h2>The forecast — and the upset</h2>
        <p>
          Eight forecasters, {accuracy[0]?.windows.toLocaleString()} held-out test windows each.
          On absolute-pace framing the winner is the simplest: <strong>last value</strong> beats
          every learner on MAE, and lap times are mean-reverting — 80–90% of the next-lap
          sensitivity sits on the most recent lap. But the ranking is a framing artefact: the
          learners fit against a 2023-fitted pace offset while last value predicts absolute
          seconds. Re-framed to predict the delta from the last lap, boosted lag features win on
          both splits (test MAE 0.436 s vs 0.441 s). The recency dominance is real; &ldquo;simplest
          wins&rdquo; was not.
        </p>
        <div className="grid-2">
          <div className="panel">
            <Chart option={maeBar(accuracy.slice(0, 8))} height={320} />
          </div>
          <div className="panel">
            <Chart option={gradientLine(metrics.input_gradients)} height={320} />
          </div>
        </div>
        <div className="callout">
          The PyTorch LSTM owns validation RMSE (1.12 s) — and does not hold the edge on test
          (1.14 s vs last value&apos;s 1.07 s). Held-out seasons exist to catch exactly this.
          Sequence models have not been retrained under the delta framing yet.
        </div>
      </div>

      <div className="section">
        <div className="kicker">04</div>
        <h2>The cliff — two detector regimes</h2>
        <p>
          A cliff is a persistent 1-second slowdown relative to recent pace. The table below uses
          the original label: 448 test events. A 2026-12-15 recovery audit showed 219 of them
          return to pace within five laps on the same tyres — traffic and mistakes, not tyre
          cliffs — leaving 229 persistent events, on which every match count shrinks (PyTorch GRU
          45 → 26) and miss rates reach 72–91%. The two detector regimes survive the correction:
          PyTorch models conservative, trend extrapolators firing constantly on stable stints.
        </p>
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
                  <td className="num">
                    {row.onsetMae === null ? "—" : row.onsetMae.toFixed(3)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small muted" style={{ marginTop: 8 }}>
          Original-label counts (recovered events counted as detections). Persistent-only
          re-scoring: matched 21–73, missed 156–208, false alarms 195–1,961.
        </p>
      </div>

      <div className="section">
        <div className="kicker">05</div>
        <h2>The strategy — assumptions decide</h2>
        {strategy?.caseData ? (
          <>
            <p>
              Three held-out 2025 cases were frozen before any replay: structural selection
              rules, fresh-tyre pace derived from 2023 training data, and a pit-loss grid
              bracketing the 23-second median of 220 measured 2024 pit-lane durations. Under the
              frozen assumptions, <strong>staying out wins every case at every loss</strong>, and
              break-even needs roughly 1.0–1.4 s of fresh-tyre advantage. A 2026-12-15
              difference-in-differences measurement puts that gain at a median ~1.3 s — inside
              the band. With it, Spain flips to pitting at every loss (lap 37) and Canada flips
              under a last-value forecaster (lap 41) while Imola stays out; every recommended
              stop is the earliest feasible lap, because worn-tyre pace measures ≈flat. A real
              stop window needs a wear curve (phase 7). Swap in a last-value forecaster under the
              frozen assumptions and the verdict survives but the Imola margin collapses from
              +163 s to +27 s: the forecaster matters more than the pit loss.
            </p>
            <div className="panel">
              <p className="small muted" style={{ marginBottom: 8 }}>
                {strategy.caseData.name} · linear forecaster · {strategy.loss.toFixed(0)} s pit
                loss · recorded stop:{" "}
                {strategy.caseData.actual_stop_lap ?? "none"}
                {strategy.recordedGain !== null
                  ? ` (staying out modeled ${strategy.recordedGain.toFixed(0)} s faster)`
                  : ""}
              </p>
              <Chart
                option={{
                  backgroundColor: "transparent",
                  tooltip,
                  legend,
                  grid: { left: 60, right: 25, top: 30, bottom: 36 },
                  xAxis: { type: "value", name: "pit-in lap", ...axis, minInterval: 1 },
                  yAxis: { type: "value", name: "remaining (s)", scale: true, ...axis },
                  series: [
                    {
                      name: "One stop at lap",
                      type: "line",
                      data: strategy.stops.map((s) => [s.stopLap, s.remaining]),
                      lineStyle: { color: COLORS.blue, width: 2 },
                      itemStyle: { color: COLORS.blue },
                      symbolSize: 5,
                    },
                    {
                      name: "Stay out",
                      type: "line",
                      data: [
                        [strategy.stops[0]?.stopLap ?? 1, strategy.stayOut],
                        [
                          strategy.stops[strategy.stops.length - 1]?.stopLap ?? 2,
                          strategy.stayOut,
                        ],
                      ],
                      lineStyle: { color: COLORS.muted, type: "dotted", width: 2 },
                      symbol: "none",
                    },
                  ],
                }}
                height={320}
              />
            </div>
            <p style={{ marginTop: 12 }}>
              Drag the assumptions yourself in the <Link href="/playground">Strategy lab</Link>.
            </p>
          </>
        ) : (
          <p className="muted">Loading the strategy vignette…</p>
        )}
      </div>

      <div className="footnote">
        <p>
          Dataset <code>{metaData.dataset_id.slice(0, 16)}…</code> · generated{" "}
          {metaData.generated_at.slice(0, 10)} · source {metaData.source_version} · torch{" "}
          {metaData.torch_version ?? "—"}
        </p>
        <p>
          <Link href="/results">Results</Link> · <Link href="/explorer">Race explorer</Link> ·{" "}
          <Link href="/playground">Strategy lab</Link> ·{" "}
          <Link href="/predictions">Predictions</Link> ·{" "}
          <a href="https://github.com/Veer-Parikh/TyreCliff" target="_blank" rel="noreferrer">
            GitHub
          </a>
        </p>
      </div>
    </div>
  );
}