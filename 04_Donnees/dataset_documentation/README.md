# InfraSense dataset documentation (ALA-8)

**Dataset:** `04_Donnees/dataset_v1.csv`, the only dataset used for evaluation (decision D7). `dataset_v0.csv` is frozen and not for evaluation: see [dataset_v0_README.md](dataset_v0_README.md).
**Owner:** Alae (Data role), Team 21. **Version of this document:** 1.0, 3 December 2026.
**Companion files:** [label_rule.md](label_rule.md) (labels, evaluation protocol) · [`../dataset_v1_schema.json`](../dataset_v1_schema.json) (machine-readable column list) · `02_Code_Source/contract/params.json` (feature contract).

**Tags used everywhere:** **[C]** contract value (`params.json`) · **[A]** assumption, no source · **[S]** sourced (citation next to it) · **[M]** measured by a script on this file · **[M-syn]** measured on synthetic data, not on a real building. **No parameter is [S] yet**: nothing here may be presented as a literature value until the Z24 note (ALA-2) provides citations.

---

## 1. Summary

| Item | Value |
|---|---|
| Nature | **Synthetic.** Simulated ambient vibration, temperature and crack gauge of 2 masonry-like buildings. Not measured on a real building. |
| Rows, columns | 13,824 rows, 18 columns, 2.14 MB [M] |
| One row | One raw 256-sample X-axis window (2.56 s at 100 Hz [C]) passed through the shared `features.py`; one row every 10 min inside a sequence [A] |
| Sequences | 240 (120 per building): 168 train, 36 val, 36 test [M] |
| Time span | 365 days per building, from 2026-01-01 (UTC) |
| Reproducibility | Seed 2027, one command; MD5 `3783033875c5849a7437863f059fddc0`, identical over repeated runs [M] |
| Generator | `02_Code_Source/ia/dataset_generation/generate_v1.py` + `gen_config.py` (all parameters) |

## 2. Variable dictionary

Ranges are observed on this file [M], not physical limits. Roles: **input** = default model input; **forbidden** = must never be a model input; **label**; **id**.

| # | Column | Type | Unit | Observed range / values | Role | Meaning |
|---|---|---|---|---|---|---|
| 1 | `seq_id` | int | – | 1 to 240 | id | Sequence id. A sequence is never split. |
| 2 | `bldg` | str | – | `building1`, `building2` | id (forbidden) | Simulated building. |
| 3 | `ts_ms` | int | ms since epoch, UTC | 2026-01-01 to 2026-12-30 | id (forbidden) | Window timestamp. |
| 4 | `t_c` | float | °C | 8.52 to 30.99 | **input** | Temperature. |
| 5 | `rh` | float | % | 40.4 to 70.4 | forbidden | Relative humidity, `55 - (t_c - 20)` + noise [A]. |
| 6 | `crack_mm` | float | mm | 0.00 to 12.00 (0.00 to 1.09 outside faults) | **input** | Crack gauge reading (section 5). |
| 7 | `rms_g` | float | g | 0 to 0.201 | **input** (Edge 1) | RMS of the mean-removed window. |
| 8 | `peak_g` | float | g | 0 to 1.995 | **input** (Edge 2) | Max \|x\| of the mean-removed window. |
| 9 | `crest` | float | – | 0 to 15.96 | **input** (Edge 3) | `peak_g / rms_g`; 0 if `rms_g < 1e-6` [C]. |
| 10 | `f_hz` | float | Hz | 0 to 20.67 | **input** (Edge 4) | Dominant frequency: Hann + log-parabola, bins 3 to 51 [C]; 0 if `rms_g < 1e-6`. Above 20 Hz only on 2 spike-fault rows (the contract does not clamp the parabola). |
| 11 | `f_healthy_hz` | float | Hz | 6.771 to 9.225 | forbidden (answer key) | Noise-free healthy frequency at `t_c`. Evaluation only. |
| 12 | `regime` | str | – | `healthy`, `shock`, `sensor_fault`, `crack_progression` | label (sequence) | Scenario of the whole sequence, not a row label. |
| 13 | `fault_type` | str | – | `none`, `stuck`, `dropout`, `spike`, `drift`, `crack_oor`, `crack_stuck` | label | Injected sensor fault on this row. |
| 14 | `fault_sensor` | str | – | `none`, `mpu6050`, `crack` | label | Sensor affected by `fault_type`. |
| 15 | `shock_label` | int | – | 0, 1 | label | 1 iff a shock was injected in this window. |
| 16 | `state_label` | int | – | 0, 1, 2 | label | Structural state from `d_true` (0 Normal, 1 Surveillance, 2 Danger). |
| 17 | `split` | str | – | `train`, `val`, `test` | split | Chronological block. |
| 18 | `d_true` | float | fraction | 0 to 0.117 | forbidden (answer key) | Noise-free damage fraction. |

**Column order** = Sabrina's 17 contract columns plus `d_true` last (Maroua's request). The generator stops if the order changes. **Feature order** `rms_g, peak_g, crest, f_hz` is fixed by the contract (D2).

**Value vocabulary: decision (Alae, 3 Dec 2026).** v1 keeps the v0 words (`building1/2`, `healthy/shock/sensor_fault/crack_progression`). Reasons: Maroua's loader already reads them, v0 and v1 stay comparable, and the alternative (`b1/b2`, `normal/shock/fault/crack`) was never agreed. Sabrina has not confirmed this yet. If she imposes the other words, only two dictionary keys in `gen_config.py` change, and the regenerated file must be re-checked.

## 3. Generation method (in words)

1. **Timeline.** Each building has one 365-day timeline, cut in time order into **train (70 %) | 3-day gap | val (15 %) | 3-day gap | test (15 %)**. Each block holds a fixed number of sequences whose types are shuffled inside the block, so every split contains every scenario.
2. **Sequence.** 48 rows (8 h) for `healthy`, `shock` and `sensor_fault`; 120 rows (20 h) for `crack_progression`. Rows are 10 min apart.
3. **Temperature.** `t_c` = annual cycle (19.5 ± 6 °C) + daily cycle (± 2.5 °C) + per-sequence offset (σ 1 °C) + noise (σ 0.3 °C), Algiers-like, no frost [A].
4. **Healthy frequency.** `f_healthy(T) = f0·(1 + slope/100·(T − 20))`: building1 f0 6.84 Hz, −0.10 %/°C; building2 9.10 Hz, −0.12 %/°C [A].
5. **Damage.** In crack sequences, `d` rises as `dmax·(i/(n−1))^1.5` with `dmax` in 7 to 12 %. The structural frequency is `f_healthy(T)·(1 − d)`. Elsewhere `d = 0`.
6. **Raw window.** 256 samples of a damped oscillator (AR(2) resonator, ζ = 1.5 %) at that frequency, scaled to about 4 mg rms (log-σ 0.25), plus MPU6050-level white noise (2.8 mg rms) [A]. 5 % of windows get 3× noise (wind, traffic, door) and keep their label. This is what makes a single-window `f_hz` unreliable (section 8).
7. **Shocks.** In `shock` sequences 35 % of rows, and in crack sequences 3 %, receive a damped sinusoid at the structural frequency. Peak 0.03 to 0.30 g; half are weak (0.03 to 0.08 g), on purpose around the 0.05 g Edge rule [A].
8. **Sensor faults.** In `sensor_fault` sequences, 2 or 3 episodes of 5 to 12 rows. MPU6050: `stuck` (constant 0.98 g), `dropout` (zeros), `spike` (1 to 3 samples of 1 to 2 g). Crack gauge: `drift` (+0.15 mm per row, in range), `crack_oor` (0 or 12 mm), `crack_stuck` (frozen value). Most faults stay **in range**, so a model cannot detect them with a simple bound on `crack_mm`.
9. **Features.** Every window goes through the repo `features.py`, after a 25-window parity check against `features_reference.py` [C]. Features are never drawn at random (that was the v0 flaw).
10. **Labels** come from the injected `d`, shocks and faults: see [label_rule.md](label_rule.md).

## 4. Parameter register

| Parameter | Value | Tag | Source / next action |
|---|---|---|---|
| Sampling rate, window | 100 Hz, 256 samples, no overlap | [C] | `params.json` |
| Hann, band, refinement, degenerate rule, tolerances | symmetric Hann, 1 to 20 Hz, log-parabola, `rms < 1e-6`, 1e-3 rel / 0.01 Hz | [C] | `params.json` |
| f0 building1 / building2 | 6.84 / 9.10 Hz | [A] | Inside the 2 to 15 Hz scope of Jalon 1; no source |
| Temperature slope | −0.10 / −0.12 %/°C, linear | [A] | ALA-2 (Z24 note) to replace with a cited range |
| Temperature model | mean 19.5, season ± 6, day ± 2.5, offset σ 1.0, noise σ 0.3 °C | [A] | Algiers climate source to cite |
| Humidity | `55 − (t_c − 20)` + N(0, 2) %, clipped 0 to 100 | [A] | Not an input |
| Damping ζ | 1.5 % | [A] | Masonry ambient-vibration source to cite |
| Signal rms | 4 mg, log-σ 0.25 | [A] | Inherited from the test vectors |
| MPU6050 noise | 2.8 mg rms (≈ 400 µg/√Hz × √50 Hz) | [A] | Verify on the datasheet |
| Disturbance | 5 % of windows, 3× noise | [A] | None |
| Damage thresholds | 2 %, 6 % | [A] | [label_rule.md](label_rule.md); tune on val only |
| Crack damage | `dmax` 7 to 12 %, shape 1.5, 20 h | [A] | Accelerated: real cracking takes months |
| Shocks | 35 % of rows in shock sequences, 3 % in crack sequences; 0.03 to 0.30 g; τ 0.25 s | [A] | None |
| Faults | 2 to 3 episodes × 5 to 12 rows; type probabilities in `gen_config.FAULT_TYPES` | [A] | None |
| `crack_mm` | base N(0.30, 0.06) + 5 mm·d + 0.005 mm/°C·(T − 20) + random walk (σ 0.002) + noise (σ 0.03) | [A] | v0 heritage, unsourced |
| Decoupled sequences | 10 % of healthy: 0.05 mm/°C thermal motion; 20 % of crack: no crack opening | [A] | Section 5 |
| Crack gauge range | 0 to 12 mm | [A] | **Open:** firmware `config.h` maps the ADC to 0 to 5 mm (section 9) |
| Row spacing | 10 min | [A] | Documented subsampling |
| Split gap | 3 days laid out, ≥ 2 days checked | [A] | Thermal inertia argument |

## 5. How `crack_mm` relates to damage (read before using it as an input)

`crack_mm` is built from the **same** `d` that defines `state_label`: `crack_mm ≈ base + 5 mm × d`. It is therefore informative about the label by construction, not by physics we have verified.

Measured on rows without a fault [M]:

| | Value |
|---|---|
| Correlation `crack_mm` vs `d_true` | 0.76 |
| Mean `crack_mm`, state 0 / 1 / 2 | 0.31 / 0.47 / 0.66 mm |
| Slope `crack_mm` vs `d` per crack sequence | 4.1 to 5.9 mm per unit d (30 sequences); ≈ 0 mm in the 2 decoupled sequences |
| Decoupled sequences actually drawn | Thermal-only: 8 healthy sequences (7 train, 1 test). Damage without crack opening: 2 crack sequences (both train) |

Consequences:
- Every Fog model must be reported **with and without `crack_mm`** (D8). The "without" result is the honest one for the frequency method.
- **Limitation:** val and test contain **no** damage-without-crack sequence, so the test set cannot show whether a model has learned to rely on `crack_mm` alone. The thermal-only decoupling (0.05 mm/°C over a few °C inside one 8 h sequence) is also small compared with the gauge noise. See section 9, item P1.

## 6. Split method and automatic checks

Split **by whole sequence, in time order, per building**, never at random. The generator stops if any check fails:

1. No `seq_id` in two splits.
2. Real gap between consecutive splits ≥ 2 days, per building.
3. Both buildings in every split.
4. Val and test: ≥ 18 rows, ≥ 3 crack sequences, ≥ 30 rows each of state 1, state 2, shock, fault.
5. Val and test temperatures inside the train range (no extrapolation).
6. Output columns equal the 18-column contract list, in order; feature order `rms_g, peak_g, crest, f_hz`; no forbidden column in `MODEL_INPUT_COLUMNS`; `fault_type` values known and consistent with `fault_sensor`; `state_label` equals the rule applied to `d_true`.

Check 6 only inspects the lists in `gen_config.py`. The **training code** must also select inputs by name ([label_rule.md](label_rule.md) §4). Rules the generator cannot enforce: scalers and compensation fitted on train only, thresholds tuned on validation only, test used once.

## 7. Class counts per split [M]

| Split | Rows | Seq. | state 0 | state 1 | state 2 | shock rows | fault rows | t_c range (°C) |
|---|---|---|---|---|---|---|---|---|
| train | 9,792 | 168 | 7,967 | 1,128 | 697 | 497 | 408 | 8.5 to 31.0 |
| val | 2,016 | 36 | 1,718 | 194 | 104 | 121 | 101 | 14.0 to 26.7 |
| test | 2,016 | 36 | 1,728 | 206 | 82 | 125 | 125 | 10.1 to 20.4 |

Sequences per building and split: train 48 healthy, 12 shock, 12 fault, 12 crack; val and test 10, 3, 3, 2.

Fault rows by type [M]:

| Split | stuck | dropout | spike | drift | crack_oor | crack_stuck |
|---|---|---|---|---|---|---|
| train | 53 | 61 | 92 | 71 | 74 | 57 |
| val | 4 | 40 | 14 | 22 | 10 | 11 |
| test | 25 | **0** | 18 | 16 | 26 | 40 |

Other facts [M]: no row is both shock and fault; 130 shock rows lie in crack sequences (84 of them in state 1 or 2); the 183 `stuck`/`dropout` rows are degenerate (`crest = 0`, `f_hz = 0`). The classes are imbalanced by design (85 % of test rows are state 0): report per-class F1, not accuracy alone.

## 8. Resolution test: why the Fog must aggregate [M-syn]

`02_Code_Source/ia/dataset_generation/resolution_test.py`, same window model as the generator, repo `features.py`, 1,500 trials per case. Drop of 0.15 Hz at f0 6.84 Hz, ζ 1.5 %, threshold at the midpoint:

| Aggregation (median over K) | Single windows: Det / False alarm | 4 spectra averaged per telemetry: Det / FA |
|---|---|---|
| K = 1 | 71 % / 32 % | 85 % / 21 % |
| K = 6 | 86 % / 20 % | 98 % / 4 % |
| K = 12 | 94 % / 10 % | 100 % / 1 % |
| K = 36 | 100 % / 0 % | 100 % / 0 % |

On a steady sine a single window reaches 100 % / 0 %. That older claim does not hold for a realistic narrowband response. **One window cannot decide; a median can.** Not included: the 5 % disturbed windows, the temperature-compensation error, a real building.

## 9. Limitations ("Limites de la simulation", cahier F.8) and proposals

| # | Limitation | Effect | Proposal / status |
|---|---|---|---|
| L1 | Synthetic data; every physical parameter is [A] | Scores do not transfer to a real building | Say so in every result. ALA-2 (Z24) can source the temperature method only: Z24 is a **concrete bridge**, not masonry |
| L2 | Two buildings with fixed f0 | A model can memorise each building's frequency | `bldg` is forbidden as an input; report per building |
| L3 | Crack sequences are accelerated (20 h) and independent | Not the same wall degrading over months | Document as a scenario, not a prognosis |
| L4 | `crack_mm` encodes `d` by construction (section 5) | Scores with `crack_mm` are optimistic | D8 ablation. **P1:** in v2, place damage-without-crack and thermal-only sequences in val and test too, and raise the thermal decoupling amplitude |
| L5 | Fault types are drawn per episode, not stratified | Test has **no `dropout`** rows, val only 4 `stuck` rows | **P2:** in v2, stratify fault types per split. Until then, report the fault detector per type and note the missing type |
| L6 | One row = one single window every 10 min | The 4-spectra averaging (params v3) cannot be evaluated from v1 rows | Fog on v1 aggregates single windows: start at K = 12 (section 8). **P3:** if params v3 is adopted, store the averaged-spectrum `f_hz` per telemetry in v2 |
| L7 | Test is the coolest block (10.1 to 20.4 °C) | Inside the train range, but not the whole range | Accepted. Report temperature-compensation error separately |
| L8 | Crack gauge range 0 to 12 mm in the generator vs 0 to 5 mm in `config.h` | `crack_oor` uses 0/12 mm; a real 5 mm gauge would saturate earlier | Open with Sabrina and Yasmine. Values outside faults stay ≤ 1.09 mm, so only `crack_oor` rows are affected |
| L9 | Labels are thresholds on a simulated `d` ([A] 2 %, 6 %) | Class boundaries are a design choice | [label_rule.md](label_rule.md); tune on val only |

## 10. Reproduce and verify

From `02_Code_Source/ia/dataset_generation/` (Python 3.13; numpy, scipy, pandas in `02_Code_Source/requirements.txt`):

```bash
python generate_v1.py            # parity check, all split/leakage checks, writes 04_Donnees/dataset_v1.csv
python resolution_test.py        # section 8 tables
python make_test_vectors_extra.py
cd ../data_preprocessing && python check_vectors.py   # 45 feature vectors (6 + 39)
```

The written file must have MD5 `3783033875c5849a7437863f059fddc0`. Any parameter change in `gen_config.py` changes the MD5; this document (sections 4, 5, 7) must then be updated.

## 11. Open items

| Item | Who | Status |
|---|---|---|
| Label rule approval | Maroua | Pending |
| Value vocabulary and column order confirmation | Sabrina | Pending (current decision: section 2) |
| Crack gauge range (5 or 12 mm) | Sabrina, Yasmine | Pending |
| Z24 note, temperature slope citation (ALA-2) | Alae | Not started; no parameter is [S] |
| C++ parity on 45 vectors (IT-8) | Yasmine | Pending; Python side: 45/45 pass |
| v2 improvements P1 to P3 (section 9) | Alae | Proposed, not implemented |
