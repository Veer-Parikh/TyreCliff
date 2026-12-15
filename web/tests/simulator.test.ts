import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  lastValue,
  linearTrend,
  planFor,
  recommended,
  remainingSeconds,
  simulate,
} from "../lib/simulator.ts";

type TrendFixture = [history: number[], horizon: number, expected: number];

interface SimFixture {
  cutoff: number;
  race_laps: number;
  forecast: number[];
  fresh_first: number;
  degradation: number;
  pit_loss: number;
  stay_out: number;
  stops: [number, number][];
  recommended_stop: number | null;
  last_value: number;
  current_degradation?: number;
  traffic?: number[];
  rejoin_penalty?: number;
  rejoin_window?: number;
}

interface Fixtures {
  linear_trend: TrendFixture[];
  simulate: SimFixture[];
}

const fixtures: Fixtures = JSON.parse(
  readFileSync(new URL("./fixtures/simulator_parity.json", import.meta.url), "utf-8"),
);

const EPS = 1e-9;

test("linearTrend matches the Python baseline", () => {
  for (const [history, horizon, expected] of fixtures.linear_trend) {
    const actual = linearTrend(history, horizon);
    assert.ok(
      Math.abs(actual - expected) < EPS,
      `history=${history} horizon=${horizon}: ${actual} != ${expected}`,
    );
  }
});

test("lastValue matches the Python baseline", () => {
  for (const scenario of fixtures.simulate) {
    assert.ok(
      Math.abs(lastValue(scenario.forecast) - scenario.last_value) < EPS,
      `forecast=${scenario.forecast}`,
    );
  }
});

test("simulate matches the Python simulator", () => {
  for (const scenario of fixtures.simulate) {
    const replay = simulate({
      cutoffLap: scenario.cutoff,
      raceLaps: scenario.race_laps,
      currentForecast: scenario.forecast,
      freshTyre: {
        firstLapSeconds: scenario.fresh_first,
        degradationSecondsPerLap: scenario.degradation,
      },
      pitLossSeconds: scenario.pit_loss,
      currentDegradationSecondsPerLap: scenario.current_degradation ?? 0,
      trafficSeconds: scenario.traffic,
      rejoinPenaltySeconds: scenario.rejoin_penalty ?? 0,
      rejoinWindow: scenario.rejoin_window ?? 0,
    });
    assert.ok(
      Math.abs(remainingSeconds(replay.stayOut) - scenario.stay_out) < EPS,
      `stay out at cutoff ${scenario.cutoff}`,
    );
    for (const [stopLap, remaining] of scenario.stops) {
      const plan = planFor(replay, stopLap);
      assert.ok(
        Math.abs(remainingSeconds(plan) - remaining) < EPS,
        `stop ${stopLap} at cutoff ${scenario.cutoff}`,
      );
    }
    assert.equal(
      recommended(replay).stopLap,
      scenario.recommended_stop,
      `recommended at cutoff ${scenario.cutoff}`,
    );
  }
});