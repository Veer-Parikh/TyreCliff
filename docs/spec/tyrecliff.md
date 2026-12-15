# TyreCliff specification

Source: **AI ML Project Roadmap Week-by-Week Checklist.docx**, Project 5, Weeks 12–13, in the parent directory.

- **Week 12.** Collect race laps, stints and compounds for at least three seasons with FastF1. Remove pit in/out and safety-car laps as specified below. Normalize for driver and track, investigate fuel correction, define next-N lap and cliff targets, establish last-value, per-stint linear regression and boosted lag baselines. Build a vanilla RNN with BPTT and a hand-written LSTM checked against PyTorch under matched weights.
- **Week 13.** Compare PyTorch GRU, LSTM and a small temporal Transformer on identical chronological race/season splits. Report MAE/RMSE per compound and results by stint length. Ablate sequence length, track temperature, fuel load and hidden size. Visualize gradients on long stints and simulate pit stops on at least three real races.
- **Deliverables.** LSTM parity test, results table, pit-strategy notebook, README and blog writeup. Explain from measured results which model wins on short and long stints and why.

See [open decisions](../decisions/open-decisions.md) for parameters and definitions the roadmap leaves unsettled.
