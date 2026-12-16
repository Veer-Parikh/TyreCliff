/** Typed loaders for the static export bundle in public/data. */

export interface Settings {
  history: number;
  horizon: number;
  cliff_seconds: number;
}

export interface Meta {
  schema_version: number;
  dataset_id: string;
  split_id: string;
  generated_at: string;
  source_version: string;
  settings: Settings;
  models: string[];
  model_index: Record<string, number>;
  counts: {
    races: number;
    laps: number;
    windows: number;
    predictions: number;
  };
  normalization: { center: number; scale: number } | null;
  comparison_settings: Record<string, unknown> | null;
  torch_version: string | null;
}

export interface MetricRow {
  model: string;
  split: string;
  compound: string;
  horizon: number;
  stint_laps: number | null;
  n: number;
  mae_seconds: number;
  rmse_seconds: number;
}

export interface CliffRow {
  model: string;
  split: string;
  compound: string;
  observed: number;
  negative: number;
  censored: number;
  matched: number;
  missed: number;
  false_alarm: number;
  onset_mae_laps: number | null;
}

export interface CurveRow {
  model: string;
  epoch: number;
  validation_rmse_seconds: number;
  variant?: string;
  history?: number;
  width?: number;
  seed?: number;
}

export interface GradientRow {
  model: string;
  split: string;
  stint_laps: number;
  n: number;
  lap_offsets: number[];
  mean_absolute_gradient: number[];
}

export interface MetricsFile {
  metrics: MetricRow[];
  cliffs: CliffRow[];
  curves: CurveRow[];
  ablation_curves: CurveRow[];
  input_gradients: GradientRow[];
}

export interface RaceIndexEntry {
  id: string;
  event: string;
  date: string;
  split: string | null;
  distance: number;
  laps: number;
  windows: number;
  cliffs: number;
  predictions: number;
  stint_sizes: number[];
}

export interface Window {
  cutoff: number;
  driver: string;
  comp: string;
  age: number;
  stint: number | null;
  hist: number[];
  targ: number[];
  cliff: string;
  onset: number | null;
  off: number;
  temp: (number | null)[];
}

export interface RaceLaps {
  driver: number[];
  lap: number[];
  sec: (number | null)[];
  comp: string[];
  stint: (number | null)[];
  age: (number | null)[];
  temp: (number | null)[];
  flags: number[];
}

export interface RaceFile {
  id: string;
  event: string;
  date: string;
  split: string | null;
  distance: number;
  laps: RaceLaps;
  windows: Window[];
}

export type PredictionRow = [number, string, number, number, number];

export interface PredictionsFile {
  race: string;
  rows: PredictionRow[];
}

export interface Case {
  name: string;
  race_id: string;
  driver: string;
  cutoff_lap: number;
  scheduled_laps: number;
  actual_stop_lap: number | null;
  fresh_tyre: { first_lap_seconds: number; degradation_seconds_per_lap: number };
  pit_loss_seconds: number[];
}

export interface CaseFile {
  schema_version: number;
  dataset_id: string;
  split_id: string;
  frozen_assumptions: Record<string, string>;
  cases: Case[];
}

/** Lap flag codes written by the Python export. */
export const FLAGS = {
  eligible: 0,
  pit: 1,
  caution: 2,
  other: 3,
  nullTime: 4,
} as const;

const cache = new Map<string, Promise<unknown>>();

async function fetchJSON<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`Failed to load ${path}: HTTP ${response.status}`);
  }
  return (await response.json()) as T;
}

/** Load once per session; responses are read-only downstream. */
export function loadJSON<T>(path: string): Promise<T> {
  let entry = cache.get(path);
  if (!entry) {
    entry = fetchJSON<T>(path);
    cache.set(path, entry);
  }
  return entry as Promise<T>;
}

export const raceFileName = (id: string) => `races/${id.replace("/", "-")}.json`;
export const predictionFileName = (id: string) =>
  `predictions/${id.replace("/", "-")}.json`;

export const meta = () => loadJSON<Meta>("/data/meta.json");
export const metricsFile = () => loadJSON<MetricsFile>("/data/metrics.json");
export const raceIndex = () => loadJSON<RaceIndexEntry[]>("/data/races/index.json");
export const raceFile = (id: string) => loadJSON<RaceFile>(`/data/${raceFileName(id)}`);
export const predictionsFile = (id: string) =>
  loadJSON<PredictionsFile>(`/data/${predictionFileName(id)}`);
export const caseFile = () => loadJSON<CaseFile>("/data/cases.json");

export interface ReportGrade {
  race_id: string;
  driver: string;
  stop_lap: number;
  stint: number;
  compound: string;
  decision_lap: number;
  laps_remaining: number;
  stay_out_s: number;
  best_stop_lap: number | null;
  best_s: number;
  recorded_s: number;
  time_lost_s: number;
  margin_s: number;
  best_window: [number, number] | null;
  breakeven_pit_loss_s: number;
  decisiveness: "toss-up" | "close" | "clear";
  recorded_optimal: boolean;
  optimal_at_losses: Record<string, boolean>;
}

export interface ReportCardFile {
  schema_version: number;
  dataset_id: string;
  split_id: string;
  settings: Record<string, unknown>;
  summary: {
    graded: number;
    ungraded: number;
    optimal: number;
    optimal_share: number | null;
    optimal_share_by_loss: Record<string, number | null>;
  };
  grades: ReportGrade[];
}

export const reportCard = () => loadJSON<ReportCardFile>("/data/report-card.json");