/**
 * TypeScript port of tyrecliff.strategy.simulator and the ADR 0005 forecast
 * adapter, kept in lockstep with Python. Parity fixtures live in
 * tests/fixtures/simulator_parity.json and are generated from the Python code.
 */

export interface Plan {
  stopLap: number | null;
  currentTyreSeconds: number;
  freshTyreSeconds: number;
  pitLossSeconds: number;
}

export interface Replay {
  stayOut: Plan;
  stops: Plan[];
}

export interface FreshTyre {
  firstLapSeconds: number;
  degradationSecondsPerLap: number;
}

export function remainingSeconds(plan: Plan): number {
  return plan.currentTyreSeconds + plan.freshTyreSeconds + plan.pitLossSeconds;
}

/** Per-stint OLS trend evaluated at the cutoff + horizon, as in baselines.py. */
export function linearTrend(history: number[], horizon: number): number {
  if (history.length === 0) {
    throw new Error("History must not be empty");
  }
  const center = (history.length - 1) / 2;
  const average = history.reduce((total, value) => total + value, 0) / history.length;
  let numerator = 0;
  let denominator = 0;
  history.forEach((value, index) => {
    const position = index - center;
    numerator += position * (value - average);
    denominator += position * position;
  });
  return average + (numerator / denominator) * (center + horizon);
}

export function lastValue(history: number[]): number {
  return history[history.length - 1];
}

function prefixSums(values: number[]): number[] {
  const totals = [0];
  for (const value of values) {
    totals.push(totals[totals.length - 1] + value);
  }
  return totals;
}

export interface SimulateOptions {
  cutoffLap: number;
  raceLaps: number;
  currentForecast: number[];
  freshTyre: FreshTyre;
  pitLossSeconds: number;
  currentDegradationSecondsPerLap?: number;
  trafficSeconds?: number[];
  rejoinPenaltySeconds?: number;
  rejoinWindow?: number;
}

/** One-stop counterfactuals from one fixed lap-end forecast. */
export function simulate(options: SimulateOptions): Replay {
  const {
    cutoffLap,
    raceLaps,
    currentForecast,
    freshTyre,
    pitLossSeconds,
    currentDegradationSecondsPerLap,
    trafficSeconds,
    rejoinPenaltySeconds,
    rejoinWindow,
  } = options;
  if (
    !Number.isInteger(cutoffLap) ||
    !Number.isInteger(raceLaps) ||
    !(cutoffLap > 0 && cutoffLap < raceLaps)
  ) {
    throw new Error("Cutoff and scheduled distance must be integer laps with laps remaining");
  }
  if (
    currentForecast.length === 0 ||
    currentForecast.some((seconds) => !Number.isFinite(seconds) || seconds <= 0)
  ) {
    throw new Error("Current-tyre forecast must contain positive, finite lap times");
  }
  if (
    !Number.isFinite(freshTyre.firstLapSeconds) ||
    freshTyre.firstLapSeconds <= 0
  ) {
    throw new Error("Fresh-tyre first-lap pace must be positive and finite");
  }
  const degradation = freshTyre.degradationSecondsPerLap;
  if (!Number.isFinite(degradation) || degradation < 0) {
    throw new Error("Fresh-tyre degradation must be finite and nonnegative");
  }
  if (!Number.isFinite(pitLossSeconds) || pitLossSeconds < 0) {
    throw new Error("Pit loss must be finite and nonnegative");
  }
  const currentDegradation = currentDegradationSecondsPerLap ?? 0;
  if (!Number.isFinite(currentDegradation) || currentDegradation < 0) {
    throw new Error("Current-tyre degradation must be finite and nonnegative");
  }
  const rejoinPenalty = rejoinPenaltySeconds ?? 0;
  if (!Number.isFinite(rejoinPenalty) || rejoinPenalty < 0) {
    throw new Error("Rejoin penalty must be finite and nonnegative");
  }
  const rejoinLaps = rejoinWindow ?? 0;
  if (!Number.isInteger(rejoinLaps) || rejoinLaps < 0) {
    throw new Error("Rejoin window must be a nonnegative integer");
  }
  let traffic: number[] | null = null;
  if (trafficSeconds !== undefined) {
    traffic = trafficSeconds;
    if (
      traffic.length !== raceLaps - cutoffLap ||
      traffic.some((value) => !Number.isFinite(value) || value < 0)
    ) {
      throw new Error(
        "Traffic penalties must cover the remaining laps, finite and nonnegative",
      );
    }
  }

  const remaining = raceLaps - cutoffLap;
  const current = currentForecast.slice(0, remaining);
  while (current.length < remaining) {
    current.push(current[current.length - 1] + currentDegradation);
  }
  const currentTotals = prefixSums(
    current.map((seconds, index) => seconds + (traffic ? traffic[index] : 0)),
  );
  const freshTotals = prefixSums(
    Array.from({ length: remaining - 1 }, (_, age) => freshTyre.firstLapSeconds + age * degradation),
  );
  const trafficAfter: number[] = [];
  if (traffic) {
    let suffix = 0;
    for (let index = remaining - 1; index >= 0; index -= 1) {
      suffix += traffic[index];
      trafficAfter[index] = suffix;
    }
  }
  const stayOut: Plan = {
    stopLap: null,
    currentTyreSeconds: currentTotals[remaining],
    freshTyreSeconds: 0,
    pitLossSeconds: 0,
  };
  const stops: Plan[] = [];
  for (let beforeStop = 1; beforeStop < remaining; beforeStop += 1) {
    stops.push({
      stopLap: cutoffLap + beforeStop,
      currentTyreSeconds: currentTotals[beforeStop],
      freshTyreSeconds:
        freshTotals[remaining - beforeStop] +
        (traffic ? trafficAfter[beforeStop] : 0) +
        rejoinPenalty * Math.min(rejoinLaps, remaining - beforeStop),
      pitLossSeconds,
    });
  }
  return { stayOut, stops };
}

/** A tie favors staying out, then the earliest stop — matching Python's min(). */
export function recommended(replay: Replay): Plan {
  let best = replay.stayOut;
  for (const plan of replay.stops) {
    if (remainingSeconds(plan) < remainingSeconds(best)) {
      best = plan;
    }
  }
  return best;
}

export function planFor(replay: Replay, stopLap: number): Plan {
  for (const plan of replay.stops) {
    if (plan.stopLap === stopLap) {
      return plan;
    }
  }
  throw new Error(`Reference stop lap ${stopLap} is outside the simulated range`);
}

export type Forecaster = "linear" | "last";

export function forecast(history: number[], horizon: number, forecaster: Forecaster): number[] {
  const values: number[] = [];
  for (let lead = 1; lead <= horizon; lead += 1) {
    values.push(forecaster === "linear" ? linearTrend(history, lead) : lastValue(history));
  }
  return values;
}