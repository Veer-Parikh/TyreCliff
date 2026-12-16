import assert from "node:assert/strict";
import { test } from "node:test";
import { ablationTable } from "../lib/aggregate.ts";

test("ablationTable averages final-epoch rows across seeds", () => {
  const curves = [
    { model: "torch_gru", epoch: 20, validation_rmse_seconds: 1.0, seed: 42 },
  ];
  const ablations = [
    {
      model: "torch_gru",
      epoch: 19,
      validation_rmse_seconds: 9.9,
      variant: "narrower_hidden",
      seed: 42,
    },
    {
      model: "torch_gru",
      epoch: 20,
      validation_rmse_seconds: 1.2,
      variant: "narrower_hidden",
      seed: 42,
    },
    {
      model: "torch_gru",
      epoch: 20,
      validation_rmse_seconds: 1.4,
      variant: "narrower_hidden",
      seed: 43,
    },
  ];
  const rows = ablationTable(curves, ablations);
  const narrower = rows.find((row) => row.variant === "narrower_hidden");
  assert.ok(narrower);
  assert.ok(Math.abs((narrower.values["torch_gru"] as number) - 1.3) < 1e-9);
  const base = rows.find((row) => row.variant === "base");
  assert.ok(base);
  assert.equal(base.values["torch_gru"], 1.0);
});