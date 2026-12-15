/** Shared dark-theme chart styling so every page reads the same. */

export const COLORS = {
  text: "#eef2f8",
  muted: "#7d8a9c",
  grid: "#222a38",
  panel: "#10141c",
  accent: "#ff3b4e",
  blue: "#58a6ff",
  green: "#3fd68c",
  amber: "#ffb224",
  white: "#eef2f8",
} as const;

export const COMPOUND_COLORS: Record<string, string> = {
  SOFT: "#ff3b4e",
  MEDIUM: "#ffb224",
  HARD: "#eef2f8",
  INTERMEDIATE: "#3fd68c",
  WET: "#58a6ff",
};

export const MODEL_COLORS: Record<string, string> = {
  last_value: "#58a6ff",
  linear_trend: "#ff3b4e",
  gradient_boosting: "#3fd68c",
  scratch_rnn: "#ffb224",
  scratch_lstm: "#ff8fb0",
  torch_gru: "#9d7bff",
  torch_lstm: "#5ce1e6",
  temporal_transformer: "#ff9f43",
};

export const axis = {
  axisLine: { lineStyle: { color: COLORS.grid } },
  axisLabel: { color: COLORS.muted },
  nameTextStyle: { color: COLORS.muted, fontSize: 11 },
  splitLine: { lineStyle: { color: COLORS.grid, opacity: 0.5 } },
};

export const tooltip = {
  backgroundColor: COLORS.panel,
  borderColor: COLORS.grid,
  textStyle: { color: COLORS.text },
};

export const legend = {
  textStyle: { color: COLORS.muted },
  inactiveColor: "#414c5e",
};