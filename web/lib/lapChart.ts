/** Lap-chart option builder shared by the explorer and the story page. */

import type { EChartsOption } from "echarts";
import { COLORS, COMPOUND_COLORS, axis, legend, tooltip } from "@/lib/chartTheme";
import { FLAGS } from "@/lib/data";
import type { RaceFile } from "@/lib/data";

interface LapRow {
  lap: number;
  sec: number | null;
  comp: string;
  temp: number | null;
  flags: number;
}

function lapRows(race: RaceFile, driver: number): LapRow[] {
  const laps = race.laps;
  return laps.driver
    .map((d, i) => ({
      lap: laps.lap[i],
      sec: laps.sec[i],
      comp: laps.comp[i],
      temp: laps.temp[i],
      flags: laps.flags[i],
      driver: d,
    }))
    .filter((row) => row.driver === driver)
    .map(({ lap, sec, comp, temp, flags }) => ({ lap, sec, comp, temp, flags }));
}

const EXCLUDED_SYMBOL = "path://M0,0 L6,6 M6,0 L0,6 Z";

export function lapChartOption(
  race: RaceFile,
  driver: number,
  cliffLaps: number[],
): EChartsOption {
  const rows = lapRows(race, driver);
  const compounds = [
    ...new Set(rows.filter((r) => r.flags === FLAGS.eligible).map((r) => r.comp)),
  ];
  const series: EChartsOption["series"] = [];

  for (const compound of compounds) {
    series.push({
      name: compound,
      type: "scatter",
      symbolSize: 7,
      itemStyle: { color: COMPOUND_COLORS[compound] ?? COLORS.blue },
      data: rows
        .filter((r) => r.flags === FLAGS.eligible && r.comp === compound && r.sec !== null)
        .map((r) => [r.lap, r.sec]),
    });
  }

  const excluded = rows.filter((r) => r.flags !== FLAGS.eligible);
  const groups: [string, LapRow[], string][] = [
    ["Pit lap", excluded.filter((r) => r.flags === FLAGS.pit), COLORS.amber],
    ["Caution lap", excluded.filter((r) => r.flags === FLAGS.caution), "#f0e442"],
    [
      "Excluded",
      excluded.filter((r) => r.flags !== FLAGS.pit && r.flags !== FLAGS.caution),
      "#6b7280",
    ],
  ];
  for (const [name, group, color] of groups) {
    if (group.length === 0) continue;
    series.push({
      name,
      type: "scatter",
      symbol: EXCLUDED_SYMBOL,
      symbolSize: 12,
      itemStyle: { color },
      data: group.filter((r) => r.sec !== null).map((r) => [r.lap, r.sec]),
    });
  }

  const tempRows = rows.filter((r) => r.temp !== null);
  series.push({
    name: "Track temp",
    type: "line",
    yAxisIndex: 1,
    showSymbol: false,
    lineStyle: { color: COLORS.blue, width: 1.5, opacity: 0.85 },
    data: tempRows.map((r) => [r.lap, r.temp]),
  });

  if (cliffLaps.length > 0) {
    series.push({
      name: "cliff",
      type: "line",
      data: [],
      showSymbol: false,
      markLine: {
        symbol: "none",
        lineStyle: { color: COLORS.accent, type: "dashed", opacity: 0.7 },
        label: { color: COLORS.accent, fontSize: 10, formatter: "cliff" },
        data: cliffLaps.map((lap) => ({ xAxis: lap })),
      },
    });
  }

  return {
    backgroundColor: "transparent",
    tooltip: { ...tooltip, trigger: "axis" },
    legend: {
      ...legend,
      data: (series as unknown as { name?: string }[])
        .map((s) => s.name)
        .filter((name): name is string => name !== undefined && name !== "cliff"),
    },
    grid: { left: 50, right: 55, top: 36, bottom: 34 },
    xAxis: { type: "value", name: "Lap", ...axis, min: 1 },
    yAxis: [
      { type: "value", name: "Lap time (s)", scale: true, ...axis },
      {
        type: "value",
        name: "°C",
        position: "right",
        scale: true,
        ...axis,
        splitLine: { show: false },
      },
    ],
    series,
  };
}