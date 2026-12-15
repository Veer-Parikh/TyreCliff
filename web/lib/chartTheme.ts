/** Shared dark-theme chart styling so every page reads the same. */

export const COLORS = {
  text: "#e8ecf4",
  muted: "#9aa4b8",
  grid: "#262d3d",
  panel: "#131722",
  accent: "#ff2e3f",
  blue: "#4da3ff",
  green: "#3ddc84",
  amber: "#ffc24d",
  white: "#e8ecf4",
} as const;

export const COMPOUND_COLORS: Record<string, string> = {
  SOFT: "#ff2e3f",
  MEDIUM: "#ffc24d",
  HARD: "#e8ecf4",
  INTERMEDIATE: "#3ddc84",
  WET: "#4da3ff",
};

export const MODEL_COLORS: Record<string, string> = {
  last_value: "#4da3ff",
  linear_trend: "#ff2e3f",
  gradient_boosting: "#3ddc84",
  scratch_rnn: "#ffc24d",
  scratch_lstm: "#ff8fb0",
  torch_gru: "#9d7bff",
  torch_lstm: "#5ce1e6",
  temporal_transformer: "#ff9f43",
};

export const axis = {
  axisLine: { lineStyle: { color: COLORS.grid } },
  axisLabel: { color: COLORS.muted },
  splitLine: { lineStyle: { color: COLORS.grid, opacity: 0.5 } },
};

export const tooltip = {
  backgroundColor: COLORS.panel,
  borderColor: COLORS.grid,
  textStyle: { color: COLORS.text },
};

export const legend = {
  textStyle: { color: COLORS.muted },
  inactiveColor: "#4a5163",
};