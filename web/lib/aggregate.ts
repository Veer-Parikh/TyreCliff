/** Weighted aggregations mirroring the Python report tables. */

import type { CliffRow, CurveRow, MetricRow } from "./data";

export interface ModelAccuracy {
  model: string;
  windows: number;
  mae: number;
  rmse: number;
}

/** Weighted MAE/RMSE per model over the compound × horizon rows of one split. */
export function modelAccuracy(rows: MetricRow[], split: string): ModelAccuracy[] {
  const totals = new Map<string, { mae: number; se: number; n: number }>();
  for (const row of rows) {
    if (row.split !== split || row.stint_laps !== null) continue;
    const acc = totals.get(row.model) ?? { mae: 0, se: 0, n: 0 };
    acc.mae += row.mae_seconds * row.n;
    acc.se += row.rmse_seconds ** 2 * row.n;
    acc.n += row.n;
    totals.set(row.model, acc);
  }
  return [...totals.entries()]
    .map(([model, { mae, se, n }]) => ({
      model,
      windows: n,
      mae: mae / n,
      rmse: Math.sqrt(se / n),
    }))
    .sort((a, b) => a.mae - b.mae);
}

export interface BucketAccuracy extends ModelAccuracy {
  bucket: "short" | "long";
}

export function stintMedian(stintSizes: number[][]): number {
  const sorted = stintSizes.flat().sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

/** Bucket exact-stint-length rows around the split's median stint size. */
export function stintBucketAccuracy(
  rows: MetricRow[],
  split: string,
  median: number,
): BucketAccuracy[] {
  const totals = new Map<string, { mae: number; se: number; n: number }>();
  for (const row of rows) {
    if (row.split !== split || row.stint_laps === null) continue;
    const bucket = row.stint_laps <= median ? "short" : "long";
    const key = `${row.model}|${bucket}`;
    const acc = totals.get(key) ?? { mae: 0, se: 0, n: 0 };
    acc.mae += row.mae_seconds * row.n;
    acc.se += row.rmse_seconds ** 2 * row.n;
    acc.n += row.n;
    totals.set(key, acc);
  }
  return [...totals.entries()].map(([key, { mae, se, n }]) => {
    const [model, bucket] = key.split("|") as [string, "short" | "long"];
    return { model, bucket, windows: n, mae: mae / n, rmse: Math.sqrt(se / n) };
  });
}

export interface CliffTotals {
  model: string;
  observed: number;
  matched: number;
  missed: number;
  falseAlarm: number;
  onsetMae: number | null;
}

/** Cliff classification per model, summed over compounds. */
export function cliffTotals(rows: CliffRow[], split: string): CliffTotals[] {
  const totals = new Map<string, CliffTotals & { onsetSum: number; matchedForOnset: number }>();
  for (const row of rows) {
    if (row.split !== split) continue;
    const acc = totals.get(row.model) ?? {
      model: row.model,
      observed: 0,
      matched: 0,
      missed: 0,
      falseAlarm: 0,
      onsetMae: null,
      onsetSum: 0,
      matchedForOnset: 0,
    };
    acc.observed += row.observed;
    acc.matched += row.matched;
    acc.missed += row.missed;
    acc.falseAlarm += row.false_alarm;
    if (row.onset_mae_laps !== null && row.matched > 0) {
      acc.onsetSum += row.onset_mae_laps * row.matched;
      acc.matchedForOnset += row.matched;
    }
    totals.set(row.model, acc);
  }
  return [...totals.values()]
    .map(({ onsetSum, matchedForOnset, ...rest }) => ({
      ...rest,
      onsetMae: matchedForOnset > 0 ? onsetSum / matchedForOnset : null,
    }))
    .sort((a, b) => a.falseAlarm - b.falseAlarm);
}

export interface AblationRow {
  variant: string;
  values: Record<string, number | null>;
}

/** Final-epoch validation RMSE per model and variant. */
export function ablationTable(curves: CurveRow[], ablations: CurveRow[]): AblationRow[] {
  const all = [...curves, ...ablations];
  const keyOf = (row: CurveRow) => `${row.model}|${row.variant ?? "base"}`;
  const finals = new Map<string, number>();
  for (const row of all) {
    finals.set(keyOf(row), Math.max(finals.get(keyOf(row)) ?? 0, row.epoch));
  }
  const latest = new Map<string, number[]>();
  for (const row of all) {
    if (row.epoch === finals.get(keyOf(row))) {
      const key = keyOf(row);
      latest.set(key, [...(latest.get(key) ?? []), row.validation_rmse_seconds]);
    }
  }
  const models = [...new Set(all.map((row) => row.model))].sort();
  const variants = [...new Set(all.map((row) => row.variant ?? "base"))].sort();
  return variants.map((variant) => ({
    variant,
    values: Object.fromEntries(
      models.map((model) => {
        const values = latest.get(`${model}|${variant}`);
        return [
          model,
          values && values.length
            ? values.reduce((total, value) => total + value, 0) / values.length
            : null,
        ];
      }),
    ),
  }));
}