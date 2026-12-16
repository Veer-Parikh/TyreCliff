import argparse
import logging
from pathlib import Path

from tyrecliff.core.logging import configure_logging

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="F1 tyre degradation forecasting")
    parser.add_argument(
        "--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default="INFO"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("smoke", help="Check that the scaffold starts")
    ingest = commands.add_parser("collect", help="Collect historical race sessions")
    ingest.add_argument("--source", choices=["openf1", "fastf1"], default="openf1")
    ingest.add_argument("--from-season", type=int, default=2023)
    ingest.add_argument("--to-season", type=int, default=2025)
    ingest.add_argument("--round", type=int, help="Restrict a one-season run to a single race")
    ingest.add_argument("--data-dir", type=Path, default=Path("data"))
    preparation = commands.add_parser("prepare", help="Build lap windows and season splits")
    preparation.add_argument(
        "--manifest", type=Path, default=Path("data/raw/manifest-2023-2024-2025.json")
    )
    preparation.add_argument("--output", type=Path, default=Path("data/processed/dataset.json"))
    baseline = commands.add_parser("baseline", help="Score the three forecast baselines")
    baseline.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    baseline.add_argument("--output", type=Path, default=Path("artifacts/baselines.json"))
    baseline.add_argument(
        "--target-mode",
        choices=("pace_offset", "delta"),
        default="pace_offset",
        help="Boosted target: residual against the fitted offset, or delta from the last lap",
    )
    wear = commands.add_parser("wear", help="Fit wear curves and score long horizons")
    wear.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    wear.add_argument("--output", type=Path, default=Path("artifacts/wear.json"))
    wear.add_argument("--horizons", type=int, default=15)
    wear.add_argument("--bootstraps", type=int, default=40)
    wear.add_argument("--seeds", default="42,43,44")
    report_card = commands.add_parser(
        "report-card", help="Grade every recorded pit stop under measured assumptions"
    )
    report_card.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    report_card.add_argument("--output", type=Path, default=Path("artifacts/report-card.json"))
    report_card.add_argument("--wear", type=Path, default=Path("artifacts/wear.json"))
    cliff_probability = commands.add_parser(
        "cliff-probability", help="Fit and check the calibrated cliff probability"
    )
    cliff_probability.add_argument(
        "--dataset", type=Path, default=Path("data/processed/dataset.json")
    )
    cliff_probability.add_argument(
        "--output", type=Path, default=Path("artifacts/cliff-probability.json")
    )
    cliff_probability.add_argument("--plot", type=Path, default=None)
    recurrent = commands.add_parser("recurrent", help="Train and score scratch RNN and LSTM")
    recurrent.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    recurrent.add_argument("--output", type=Path, default=Path("artifacts/recurrent.json"))
    recurrent.add_argument("--epochs", type=int, default=20)
    recurrent.add_argument("--target-mode", choices=("pace_offset", "delta"), default="pace_offset")
    comparison = commands.add_parser(
        "compare", help="Score PyTorch and existing forecasts together"
    )
    comparison.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    comparison.add_argument("--baselines", type=Path, default=Path("artifacts/baselines.json"))
    comparison.add_argument("--scratch", type=Path, default=Path("artifacts/recurrent.json"))
    comparison.add_argument("--output", type=Path, default=Path("artifacts/comparison.json"))
    comparison.add_argument("--epochs", type=int, default=20)
    comparison.add_argument("--ablations", action="store_true")
    comparison.add_argument(
        "--target-mode", choices=("pace_offset", "delta"), default="pace_offset"
    )
    plots = commands.add_parser("plot-comparison", help="Render plots from saved Phase 5 results")
    plots.add_argument("--comparison", type=Path, default=Path("artifacts/comparison.json"))
    plots.add_argument("--output-dir", type=Path, default=Path("artifacts/comparison-plots"))
    export = commands.add_parser("frontend-export", help="Write frontend data sidecars")
    export.add_argument("--dataset", type=Path, default=Path("data/processed/dataset.json"))
    export.add_argument("--comparison", type=Path, default=Path("artifacts/comparison.json"))
    export.add_argument("--cases", type=Path, default=Path("artifacts/pit-strategy-cases.json"))
    export.add_argument("--races-dir", type=Path, default=Path("data/raw"))
    export.add_argument("--output", type=Path, default=Path("web/public/data"))
    export.add_argument("--report-card", type=Path, default=Path("artifacts/report-card.json"))
    args = parser.parse_args()

    configure_logging(args.log_level)
    if args.command == "smoke":
        logger.info("scaffold_ready")
        return 0
    if args.command in {
        "prepare",
        "baseline",
        "recurrent",
        "compare",
        "wear",
        "report-card",
        "cliff-probability",
        "plot-comparison",
        "frontend-export",
    }:
        try:
            if args.command == "prepare":
                from tyrecliff.pipeline.preparation import prepare

                prepare(args.manifest, args.output)
            elif args.command == "baseline":
                from tyrecliff.pipeline.baseline import evaluate

                evaluate(args.dataset, args.output, args.target_mode)
            elif args.command == "wear":
                from tyrecliff.pipeline.wear import evaluate as wear_evaluate

                wear_evaluate(
                    args.dataset,
                    args.output,
                    args.horizons,
                    args.bootstraps,
                    tuple(int(value) for value in args.seeds.split(",") if value),
                )
            elif args.command == "report-card":
                from tyrecliff.pipeline.report_card import grade

                grade(args.dataset, args.output, args.wear)
            elif args.command == "recurrent":
                from tyrecliff.pipeline.recurrent import train

                train(args.dataset, args.output, args.epochs, target_mode=args.target_mode)
            elif args.command == "compare":
                from tyrecliff.pipeline.comparison import run

                run(
                    args.dataset,
                    args.baselines,
                    args.scratch,
                    args.output,
                    args.epochs,
                    ablations=args.ablations,
                    target_mode=args.target_mode,
                )
            elif args.command == "frontend-export":
                from tyrecliff.pipeline.export import export

                export(
                    args.dataset,
                    args.comparison,
                    args.cases,
                    args.races_dir,
                    args.output,
                    args.report_card,
                )
            elif args.command == "cliff-probability":
                from tyrecliff.pipeline.cliff_probability import run as cliff_run

                cliff_run(args.dataset, args.output, args.plot)
            else:
                from tyrecliff.pipeline.comparison_plots import render

                render(args.comparison, args.output_dir)
        except ModuleNotFoundError as error:
            if error.name == "matplotlib" and args.command == "plot-comparison":
                logger.error("Matplotlib is required. Install the project with the plots extra.")
                return 1
            if error.name == "torch" and args.command == "compare":
                logger.error("PyTorch is required. Install the project with the parity extra.")
                return 1
            if error.name == "numpy" and args.command in ("recurrent", "wear"):
                logger.error("NumPy is required. Install the project with the recurrent extra.")
                return 1
            if error.name != "sklearn":
                raise
            logger.error("scikit-learn is required. Install the project with the models extra.")
            return 1
        except (OSError, ValueError) as error:
            logger.error("%s_failed error=%s", args.command, error)
            return 1
        return 0
    if not 2018 <= args.from_season <= args.to_season:
        parser.error("season range must be ordered and start in 2018 or later")
    if args.round is not None and (args.round < 1 or args.from_season != args.to_season):
        parser.error("--round requires a positive round and a single season")

    from tyrecliff.pipeline.ingestion import collect

    if args.source == "fastf1":
        try:
            from tyrecliff.ingest.fastf1_source import FastF1Source

            source = FastF1Source(args.data_dir / "cache" / "fastf1")
        except ModuleNotFoundError as error:
            if error.name != "fastf1":
                raise
            logger.error("FastF1 is required. Install the project with the ingest extra.")
            return 1
    else:
        from tyrecliff.ingest.openf1_source import OpenF1Source

        source = OpenF1Source()
    report = collect(
        source, args.data_dir / "raw", list(range(args.from_season, args.to_season + 1)), args.round
    )
    return int(bool(report["failures"]))
