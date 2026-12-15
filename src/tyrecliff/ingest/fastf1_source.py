from pathlib import Path

from tyrecliff.pipeline.ingestion import Race


class FastF1Source:
    def __init__(self, cache: Path) -> None:
        import fastf1

        self.fastf1 = fastf1
        self.version = fastf1.__version__
        cache.mkdir(parents=True, exist_ok=True)
        fastf1.Cache.enable_cache(str(cache))

    def schedule(self, season: int) -> list[Race]:
        events = self.fastf1.get_event_schedule(season, include_testing=False)
        return [
            Race(season, int(row.RoundNumber), str(row.EventName), row.EventDate.date().isoformat())
            for row in events.itertuples()
            if int(row.RoundNumber) > 0
        ]

    def load(self, race: Race) -> dict[str, str]:
        session = self.fastf1.get_session(race.season, race.round_number, "R")
        session.load(laps=True, telemetry=False, weather=True, messages=True)
        laps = session.laps
        tables = {"laps.csv": laps.to_csv(index=False)}
        # FastF1 can return empty optional streams even when lap timing is available.
        for attribute in ("weather_data", "track_status", "race_control_messages", "results"):
            try:
                frame = getattr(session, attribute)
            except (AttributeError, self.fastf1.core.DataNotLoadedError):
                continue
            if not frame.empty:
                tables[f"{attribute}.csv"] = frame.to_csv(index=False)
        return tables
