"use client";

import { useEffect, useMemo, useState } from "react";
import { Chart } from "@/components/Chart";
import { lapChartOption } from "@/lib/lapChart";
import { raceFile, raceIndex } from "@/lib/data";
import type { RaceFile, RaceIndexEntry } from "@/lib/data";

function useRaceData() {
  const [index, setIndex] = useState<RaceIndexEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    raceIndex().then(setIndex).catch((err: Error) => setError(err.message));
  }, []);
  return { index, error };
}

export default function ExplorerPage() {
  const { index, error } = useRaceData();
  const [raceId, setRaceId] = useState<string | null>(null);
  const [race, setRace] = useState<RaceFile | null>(null);
  const [driver, setDriver] = useState<number | null>(null);
  const [cutoff, setCutoff] = useState<number | null>(null);

  useEffect(() => {
    if (!index || raceId) return;
    const first = index.find((entry) => entry.split !== "train") ?? index[0];
    setRaceId(first.id);
  }, [index, raceId]);

  useEffect(() => {
    if (!raceId) return;
    setRace(null);
    raceFile(raceId).then(setRace).catch(() => setRace(null));
  }, [raceId]);

  const drivers = useMemo(() => {
    if (!race) return [];
    return [...new Set(race.laps.driver)].sort((a, b) => a - b);
  }, [race]);

  useEffect(() => {
    if (race && !drivers.includes(driver as number)) setDriver(drivers[0] ?? null);
  }, [race, drivers, driver]);

  const windows = useMemo(() => {
    if (!race || driver === null) return [];
    return race.windows
      .filter((w) => Number(w.driver) === driver)
      .sort((a, b) => a.cutoff - b.cutoff);
  }, [race, driver]);

  useEffect(() => {
    if (windows.length === 0) {
      setCutoff(null);
      return;
    }
    if (cutoff === null || !windows.some((w) => w.cutoff === cutoff)) {
      setCutoff(windows[0].cutoff);
    }
  }, [windows, cutoff]);

  if (error) return <p className="loading">Could not load data: {error}</p>;
  if (!index) return <p className="loading">Loading races…</p>;

  const selected = index.find((entry) => entry.id === raceId);
  const cliffLaps = windows
    .filter((w) => w.cliff === "observed")
    .map((w) => w.cutoff);
  const window = windows.find((w) => w.cutoff === cutoff);

  return (
    <div>
      <h1>Race explorer</h1>
      <p className="lede">
        Lap-by-lap timing from the collected OpenF1 snapshots: compounds, pit and caution laps,
        observed cliff cutoffs and track temperature. Every window the models scored is listed
        below the chart.
      </p>

      <div className="controls">
        <div className="control" style={{ minWidth: 280 }}>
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
            {index.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.date} · {entry.event} · {entry.split}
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
      </div>

      {selected && (
        <div className="chips">
          <span className="chip">
            <span className="dot" />
            {selected.date}
          </span>
          <span className="chip">
            <b>{selected.laps}</b>&nbsp;lap rows
          </span>
          <span className="chip">
            <b>{selected.windows}</b>&nbsp;windows
          </span>
          <span className="chip">
            <b>{selected.cliffs}</b>&nbsp;observed cliffs
          </span>
          <span className="chip">{selected.distance} scheduled laps</span>
        </div>
      )}

      {!race ? (
        <p className="loading">Loading race…</p>
      ) : (
        <div className="panel">
          <Chart option={lapChartOption(race, driver as number, cliffLaps)} height={440} />
        </div>
      )}

      <h2>Windows for driver #{driver}</h2>
      {windows.length === 0 ? (
        <p className="muted">No prepared windows for this driver.</p>
      ) : (
        <div className="panel">
          <div className="controls">
            <div className="control">
              <label htmlFor="cutoff">Cutoff lap</label>
              <select
                id="cutoff"
                value={cutoff ?? ""}
                onChange={(event) => setCutoff(Number(event.target.value))}
              >
                {windows.map((w) => (
                  <option key={w.cutoff} value={w.cutoff}>
                    Lap {w.cutoff} · {w.comp} · age {w.age} · cliff: {w.cliff}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {window && (
            <>
              <table>
                <thead>
                  <tr>
                    <th>Lap</th>
                    <th className="num">Lap time (s)</th>
                    <th className="num">Residual (s)</th>
                    <th className="num">Track temp (°C)</th>
                  </tr>
                </thead>
                <tbody>
                  {window.hist.map((seconds, i) => {
                    const lap = window.cutoff - (window.hist.length - 1 - i);
                    return (
                      <tr key={lap}>
                        <td>{lap}</td>
                        <td className="num">{seconds.toFixed(2)}</td>
                        <td className="num">
                          {(seconds - window.off).toFixed(2)}
                        </td>
                        <td className="num">
                          {window.temp[i] === null ? "—" : window.temp[i]!.toFixed(1)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p className="small muted" style={{ marginTop: 10 }}>
                Targets (s):{" "}
                {window.targ.length
                  ? window.targ.map((value) => value.toFixed(2)).join(", ")
                  : "none (censored)"}{" "}
                · Cliff: {window.cliff}
                {window.onset !== null ? ` (onset +${window.onset})` : ""} · Pace offset:{" "}
                {window.off.toFixed(2)} s
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}