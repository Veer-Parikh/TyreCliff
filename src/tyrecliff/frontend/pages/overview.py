"""Project overview: story, headline numbers and results."""

import streamlit as st

from tyrecliff.frontend.charts import model_accuracy_table
from tyrecliff.frontend.data import load_comparison, load_dataset

MODEL_ORDER = [
    "last_value",
    "linear_trend",
    "gradient_boosting",
    "scratch_rnn",
    "scratch_lstm",
    "torch_gru",
    "torch_lstm",
    "temporal_transformer",
]


def render() -> None:
    st.title("TyreCliff")
    st.markdown(
        """
**Can we forecast F1 lap times early enough to detect tyre-degradation cliffs and
inform the pit-or-stay decision?** Five same-stint laps at every lap-end cutoff predict
the next one to three laps; eight forecasters compete on chronologically held-out
seasons (2023 train, 2024 validation, 2025 test); one-stop pit strategies replay on
frozen assumptions.
        """
    )
    dataset = load_dataset()
    comparison = load_comparison()
    columns = st.columns(5)
    columns[0].metric("Races", len(dataset["splits"]))
    columns[1].metric("Laps", f"{len(dataset['laps']):,}")
    columns[2].metric("Windows", f"{len(dataset['windows']):,}")
    columns[3].metric("Predictions", f"{len(comparison['predictions']):,}")
    columns[4].metric("Models", len(MODEL_ORDER))

    st.subheader("Test-split accuracy (weighted over compounds and horizons)")
    table = model_accuracy_table(comparison, "test").set_index("model")
    table = table.reindex([model for model in MODEL_ORDER if model in table.index])
    st.dataframe(table.reset_index(), hide_index=True, width="stretch")
    st.caption(
        "Last value wins test MAE and RMSE; the PyTorch LSTM owns validation RMSE. "
        "Linear trend is worst everywhere — five-lap slope extrapolation amplifies noise."
    )

    st.subheader("Key findings")
    st.markdown(
        """
- **Recency dominates.** 80–90% of next-lap gradient sensitivity sits on the most
  recent lap for every sequence model — why "copy the last lap" beats the learners.
- **Cliff detection splits into regimes.** PyTorch models are conservative (176–184
  false alarms vs 448 events); trend extrapolators fire constantly (scratch LSTM:
  1,924). Nobody escapes high miss rates.
- **Ablations.** History length and width help; the lap-number fuel proxy *hurt* all
  three torch models; track temperature helped only the Transformer.
- **Strategy is assumption-conditional.** With frozen cases and measured pit losses,
  staying out wins every replay; break-even needs ~1.0–1.4 s of fresh-tyre advantage
  the training data could not substantiate. Try it yourself on the playground page.
        """
    )
    st.subheader("Read the full write-up")
    st.markdown(
        """
- `reports/final-results.md` — measurement tables, protocol and limitations
- `reports/blog-draft.md` — narrative version
- `reports/project-summary.md` — phase-by-phase completion record
- [github.com/Veer-Parikh/TyreCliff](https://github.com/Veer-Parikh/TyreCliff)
        """
    )
