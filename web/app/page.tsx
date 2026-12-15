"use client";

import { useEffect, useMemo, useState } from "react";
import { COMPOUND_COLORS } from "@/lib/chartTheme";
import { raceIndex, reportCard } from "@/lib/data";
import type { RaceIndexEntry, ReportCardFile, ReportGrade } from "@/lib/data";

function flagFor(grade: ReportGrade) {
  if (grade.recorded_optimal) {
    return { className: "flag flag-green", label: "Optimal call" };
  }
  if (grade.time_lost_s <= 0.5) {
    return { className: "flag flag-green", label: "On the money" };
  }
  if (grade.time_lost_s <= 5) {
    return { className: "flag flag-amber", label: "Close" };
  }
  return { className: "flag flag-red", label: "Time lost" };
}

function median(values: number[]): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

export default function HomePage() {
  const [card, setCard] = useState<ReportCardFile | null>(null);
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [raceId, setRaceId] = useState<string | null>(null);

  useEffect(() => {
    reportCard().then(setCard).catch(() => setCard(null));
    raceIndex().then(setIndex).catch(() => setIndex(null));
  }, []);

  const gradedRaces = useMemo(() => {
    if (!card || !index) return [];
    const counts = new Map<string, number>();
    for (const grade of card.grades) {
      counts.set(grade.race_id, (counts.get(grade.race_id) ?? 0) + 1);
    }
    return index.filter((entry) => counts.has(entry.id));
  }, [card, index]);

  const effectiveRace = raceId ?? gradedRaces[0]?.id ?? null;
  const grades = useMemo(
    () =>
      card && effectiveRace
        ? card.grades
            .filter((grade) => grade.race_id === effectiveRace)
            .sort((a, b) => b.time_lost_s - a.time_lost_s)
        : [],
    [card, effectiveRace],
  );

  if (!card || !index) {
    return <p className="loading">Loading the pit wall…</p>;
  }

  const settings = card.settings as {
    fresh_gain_by_season: Record<string, number>;
    fresh_degradation_by_compound: Record<string, number>;
    pit_losses: number[];
    forecaster: string;
  };
  const medianLost = median(card.grades.map((grade) => grade.time_lost_s));
  const optimalShare =
    card.summary.optimal_share === null ? 0 : card.summary.optimal_share * 100;

  return (
    <div>
      <div className="hero">
        <div className="kicker">Pit wall · 2023–2025 · every recorded stop graded</div>
        <h1>
          Did the call cost <span className="gradient-text">time?</span>
        </h1>
        <p className="lede">
          Every pit stop in the collection, replayed at a cutoff a few laps before the recorded
          call with only the observed history: stay out, or take the best one-stop window under
          measured tyre assumptions. The grade is the time the recorded call lost against the
          best window — and how decisive the margin was.
        </p>
      </div>
      <div className="checkered" aria-hidden />

      <div className="metric-grid">
        <div className="metric">
          <div className="label">Stops graded</div>
          <div className="value">{card.summary.graded.toLocaleString()}</div>
        </div>
        <div className="metric">
          <div className="label">Optimal calls</div>
          <div className="value">{optimalShare.toFixed(1)}%</div>
        </div>
        <div className="metric">
          <div className="label">Median time lost</div>
          <div className="value">{medianLost.toFixed(1)} s</div>
        </div>
        <div className="metric">
          <div className="label">Races</div>
          <div className="value">{gradedRaces.length}</div>
        </div>
      </div>

      <div className="controls">
        <div className="control" style={{ minWidth: 280 }}>
          <label htmlFor="race">Race</label>
          <select
            id="race"
            value={effectiveRace ?? ""}
            onChange={(event) => setRaceId(event.target.value)}
          >
            {gradedRaces.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.date} · {entry.event}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="panel" style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Driver</th>
              <th className="num">Stop</th>
              <th>Tyre</th>
              <th className="num">Decision</th>
              <th className="num">Laps left</th>
              <th className="num">Stay out</th>
              <th className="num">Best window</th>
              <th className="num">Recorded</th>
              <th className="num">Time lost</th>
              <th className="num">Break-even</th>
              <th>Verdict</th>
            </tr>
          </thead>
          <tbody>
            {grades.map((grade) => {
              const flag = flagFor(grade);
              return (
                <tr key={`${grade.driver}-${grade.stop_lap}`}>
                  <td>#{grade.driver}</td>
                  <td className="num">{grade.stop_lap}</td>
                  <td>
                    <span
                      className="ring"
                      style={{
                        color: COMPOUND_COLORS[grade.compound] ?? "#8b98a9",
                      }}
                      title={grade.compound}
                    />{" "}
                    {grade.compound}
                  </td>
                  <td className="num">{grade.decision_lap}</td>
                  <td className="num">{grade.laps_remaining}</td>
                  <td className="num timing">{grade.stay_out_s.toFixed(1)}</td>
                  <td className="num timing">
                    {grade.best_stop_lap === null
                      ? "stay out"
                      : `lap ${grade.best_stop_lap} · ${grade.best_s.toFixed(1)}` +
                        (grade.best_window === null
                          ? ""
                          : ` (${grade.best_window[0]}–${grade.best_window[1]})`)}
                  </td>
                  <td className="num timing">{grade.recorded_s.toFixed(1)}</td>
                  <td
                    className="num timing"
                    style={{
                      color:
                        grade.time_lost_s <= 0.5
                          ? "var(--green)"
                          : grade.time_lost_s <= 5
                            ? "var(--amber)"
                            : "var(--accent)",
                    }}
                  >
                    {grade.time_lost_s >= 0 ? "+" : ""}
                    {grade.time_lost_s.toFixed(1)}
                  </td>
                  <td className="num timing">{grade.breakeven_pit_loss_s.toFixed(0)} s</td>
                  <td>
                    <span className={flag.className}>{flag.label}</span>{" "}
                    <span className="muted">(margin: {grade.decisiveness})</span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <p className="footnote">
        Graded under measured assumptions: fresh-tyre gain of{" "}
        {Object.entries(settings.fresh_gain_by_season)
          .map(([season, gain]) => `${season} ${gain}s`)
          .join(", ")}{" "}
        per season; fresh degradation{" "}
        {Object.entries(settings.fresh_degradation_by_compound)
          .filter(([, degradation]) => degradation > 0)
          .map(([compound, degradation]) => `${compound} ${degradation}s/lap`)
          .join(", ")}{" "}
        (wear-curve slope); old-tyre pace degrades at the wear-curve slope at the decision tyre
        age; traffic penalties come from recorded gap-to-ahead data with a clean-air window
        after rivals pit. Break-even is the pit loss at which the best stop ties staying out.
        The one-stop remaining-time model ignores undercuts, track position and
        neutralizations — a grade is conditional on it, not a verdict on the strategist.
      </p>
    </div>
  );
}