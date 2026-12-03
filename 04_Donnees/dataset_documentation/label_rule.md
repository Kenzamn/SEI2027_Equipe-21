# Label rule (ALA-6), dataset v1

**Status:** proposal by Alae (data owner), 3 Dec 2026. **Maroua's written approval is pending.** Until she approves, this rule is the reference used by the generator and the documentation, not an agreed team rule.
**Applies to:** `04_Donnees/dataset_v1.csv` (schema: `04_Donnees/dataset_v1_schema.json`).
**Implemented in:** `02_Code_Source/ia/dataset_generation/generate_v1.py`. The generator stops if `state_label` does not match the rule below applied to `d_true`.

Tags: **[A]** assumption (no source), **[C]** contract value, **[M]** measured by a script.

---

## 1. Ground truth

Every row is one raw 256-sample window. Its labels come from **what the generator injected**, never from the computed features, so labels never depend on sensor noise.

| Hidden quantity | Meaning |
|---|---|
| `d_true` | Noise-free damage fraction `d = 1 - f_damaged / f_healthy(T)`. 0 outside crack sequences. In crack sequences `d = dmax·(i/(n-1))^1.5`, `dmax` drawn in [0.07, 0.12] [A]. |
| injected shock | A damped sinusoid added to this window (peak 0.03 to 0.30 g) [A]. |
| injected fault episode | 2 or 3 episodes of 5 to 12 consecutive rows inside a `sensor_fault` sequence [A]. |

## 2. Row labels

| Column | Values | Rule |
|---|---|---|
| `state_label` | 0 Normal, 1 Surveillance, 2 Danger | `2` if `d_true ≥ 0.06`, else `1` if `d_true ≥ 0.02`, else `0`. Thresholds `D_SURVEILLANCE = 0.02`, `D_DANGER = 0.06` in `gen_config.py` [A]. |
| `shock_label` | 0 / 1 | `1` iff a shock was injected in this window. |
| `fault_type` | `none`, `stuck`, `dropout`, `spike`, `drift`, `crack_oor`, `crack_stuck` | Injected fault of this row; `none` outside fault episodes. |
| `fault_sensor` | `none`, `mpu6050`, `crack` | Sensor affected; `none` iff `fault_type = none`. |
| `regime` | `healthy`, `shock`, `sensor_fault`, `crack_progression` | Scenario of the **whole sequence**. It describes the sequence, not the row: most rows of a `shock` or `sensor_fault` sequence have no shock or fault. Never use `regime` as a row label. |

**Independence rule (D3).** `state_label` is the structural truth on **every** row, including shock and fault rows. A shock or a sensor fault never changes it: a shock inside a crack sequence keeps state 1 or 2 (84 such rows in v1 [M]).

**Why relative thresholds.** v0 used absolute thresholds on `|f_hz - f_healthy_hz|` (0.15 / 0.40 Hz) applied to noisy values, so labels flipped from row to row and meant different damage levels in the two buildings (6.84 vs 9.10 Hz). A damage fraction is building-independent and noise-free. In v1, 2 % equals 0.137 Hz at 6.84 Hz and 0.182 Hz at 9.10 Hz.

**Why 2 % and 6 %** [A]. 2 % is close to the 0.15 Hz drop (2.2 % at 6.84 Hz) that the resolution test separates from healthy with a median of 12 single windows (94 % detected, 10 % false alarms [M-syn], `resolution_test.py`); smaller drops need longer aggregation. 6 % leaves a clear Surveillance band before Danger inside the simulated range `dmax` 7 to 12 %. Neither value is sourced. They may be tuned **on validation only**, then frozen before test, and the generator constants changed accordingly.

## 3. Derived flags (computed from the columns, not stored)

| Flag | Definition | Used for |
|---|---|---|
| `is_fault` | `fault_type != "none"` | Edge fault detector truth; Fog gate. v1 has **no `sensor_fault` column**: use this. |
| `is_flagged` | `is_fault or shock_label == 1` | Windows the Fog must not use for the structural decision (Maroua treats shocks and faults as flagged). |
| `is_damaged` | `state_label > 0` | Binary structural alarm. |

## 4. Evaluation protocol (to apply in training/evaluation code)

1. **Split:** use the `split` column as is. Never a random split, never re-split by row.
2. **Inputs:** select by name: `t_c, crack_mm, rms_g, peak_g, crest, f_hz` (`MODEL_INPUT_COLUMNS`). Never use `rh, f_healthy_hz, d_true, regime, fault_type, fault_sensor, shock_label, state_label, seq_id, bldg, ts_ms, split`.
3. **Fitting:** scalers and temperature compensation are fitted on **train** only; thresholds and the aggregation length are tuned on **validation** only; **test** is used once.
4. **Edge models** (4 features `rms_g, peak_g, crest, f_hz`): shock truth = `shock_label`, fault truth = `is_fault`, on every row.
5. **Fog structural state**, reported in two ways:
   - **(a) Clean:** rows with `is_flagged` removed from evaluation **and** from the aggregation input. This measures the structural method alone.
   - **(b) End-to-end:** the Fog gate uses the **Edge detector's flags**, not the truth. Rows the detector misses stay in the aggregation; rows it falsely flags are dropped. The score is computed on all non-truly-faulty rows. This measures the deployed chain.
6. **Aggregated decisions (D4).** The Fog decision at row *i* uses only valid rows **up to and including i** in the same building and sequence: causal, no look-ahead. Its truth is `state_label` of row *i*. While fewer than *K* valid rows exist, the last state is kept (first decision = Normal). Each v1 row is a **single window**, so v1 measures single-window aggregation. The 4-spectra averaging of params v3 cannot be reproduced from v1 rows (see the dataset README, limitation L6). Start from *K* = 12 rows and tune *K* on validation.
7. **Metrics:** per-class precision, recall and F1, macro-F1, and the confusion matrix. Accuracy alone is not reported: the classes are imbalanced by design (state 0 is 85 % of test rows [M]).
8. **False-alarm rate (H1):** share of rows with `state_label = 0` and not `is_flagged` for which the Fog outputs state 1 or 2.
9. **Ablations (D8):** every Fog model is reported with and without `crack_mm`, and frequency-only (ratio `f_hz / f_expected(T)`), with and without temperature compensation.

## 5. What this rule does not cover

- **Persistence / hysteresis** is Fog logic (D4), not a label.
- **Real damage** grows over months; crack sequences are accelerated to 20 h (120 rows). The labels describe a simulated scenario, not a calibrated building.
- **Missing (`dropout`) or frozen (`stuck`) acceleration windows** have `crest = 0` and `f_hz = 0` by the contract's degenerate rule. Their `state_label` is still the structural truth, but no model can infer it from the features: they must be gated, which is what `is_flagged` does.

## 6. Approval

| Who | What | Status |
|---|---|---|
| Alae | Proposal, implementation, automatic check | Done, 3 Dec 2026 |
| Maroua | Written OK on sections 2 to 4, or requested changes | **Pending** |
| Sabrina | Informed (labels are not contract fields) | Pending |
