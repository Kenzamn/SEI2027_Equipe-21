"""Data pipeline test suite (no pytest needed).  Run from anywhere:  python 02_Code_Source/ia/tests/run_data_tests.py
Exit code 0 = all tests pass. Each test prints PASS/FAIL with a reason.

Covers: v1 and v2 byte-reproducibility (line endings normalised), schema validation through dataset_io, leakage
(sequence/time/temperature/inputs), v2 stratification (fault types, variants), class balance, feature vectors (45),
regeneration of test_vectors_extra.json, the shared loader rejecting a corrupted file, and the Fog study script.
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd

IA = Path(__file__).resolve().parents[1]
GEN, PRE, EVAL = IA / "dataset_generation", IA / "data_preprocessing", IA / "evaluation"
ROOT = IA.parents[1]
DATA = ROOT / "04_Donnees"
sys.path.insert(0, str(PRE)); sys.path.insert(0, str(GEN))
import dataset_io as dio

RESULTS = []


def test(fn):
    try:
        msg = fn() or ""
        RESULTS.append((fn.__name__, True, msg)); print(f"PASS {fn.__name__} {msg}")
    except Exception as e:                       # noqa: BLE001  report every failure, keep going
        RESULTS.append((fn.__name__, False, str(e))); print(f"FAIL {fn.__name__}: {e}")
    return fn


def run(args, cwd):
    r = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(f"{' '.join(args)} exited {r.returncode}: {(r.stdout + r.stderr)[-800:]}")
    return r.stdout


def norm_md5(p):
    return hashlib.md5(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


TMP = Path(tempfile.mkdtemp(prefix="infrasense_tests_"))


@test
def v1_reproducible():
    run(["generate_v1.py", "--out", str(TMP / "v1.csv")], GEN)
    assert norm_md5(TMP / "v1.csv") == norm_md5(DATA / "dataset_v1.csv"), "regenerated v1 differs from 04_Donnees/dataset_v1.csv"
    return "(v1 regenerated identical)"


@test
def v2_reproducible():
    run(["generate_v2.py", "--out", str(TMP / "v2.csv")], GEN)
    assert norm_md5(TMP / "v2.csv") == norm_md5(DATA / "dataset_v2.csv"), "regenerated v2 differs"
    assert norm_md5(TMP / "v2_sequences.csv") == norm_md5(DATA / "dataset_v2_sequences.csv"), "regenerated v2 sequences differ"
    return "(v2 + sequences regenerated identical)"


@test
def schema_v1_v2():
    for v in ("v1", "v2"):
        df = dio.load(v)
        assert list(df.columns) == [c["name"] for c in dio.schema(v)["columns"]]
    assert [c["name"] for c in dio.schema("v1")["columns"]] == [c["name"] for c in dio.schema("v2")["columns"]], "v1/v2 column lists differ"
    return "(both files match their schema; same 18 columns)"


@test
def loader_rejects_corruption():
    df = pd.read_csv(DATA / "dataset_v2.csv")
    bad = [df.assign(regime=df.regime.replace("healthy", "normal")),
           df.assign(state_label=0),
           df[[c for c in df.columns if c != "rh"]],
           df.assign(crack_mm=df.crack_mm.where(df.index != 0, 12.0))]
    for b in bad:
        try: dio.validate(b, dio.schema("v2"))
        except ValueError: continue
        raise AssertionError("a corrupted dataset passed validation")
    try: dio.xy(df, with_crack=True); return "(4 corruptions rejected)"
    except AssertionError as e: raise AssertionError(f"xy rejected valid inputs: {e}")


def leakage(v):
    df = dio.load(v); seq = df.groupby("seq_id").split.nunique()
    assert (seq == 1).all(), "sequence in two splits"
    t = pd.to_datetime(df.ts_ms, unit="ms")
    for b, g in df.assign(t=t).groupby("bldg"):
        r = g.groupby("split").t.agg(["min", "max"])
        for a, c in (("train", "val"), ("val", "test")):
            gap = (r.loc[c, "min"] - r.loc[a, "max"]).total_seconds() / 86400
            assert gap >= 2, f"{v} {b}: gap {a}->{c} {gap:.2f} d"
            assert r.loc[a, "max"] < r.loc[c, "min"], f"{v} {b}: splits overlap in time"
    tr = df[df.split == "train"].t_c
    for s in ("val", "test"):
        d = df[df.split == s].t_c; assert tr.min() <= d.min() and d.max() <= tr.max(), f"{v} {s}: temperature extrapolation"
    sch = dio.schema(v); assert not set(sch["forbidden_inputs"]) & set(sch["model_inputs_default"])
    for c in ("f_healthy_hz", "d_true", "rh", "fault_type", "state_label"): assert c in sch["forbidden_inputs"], c


@test
def leakage_v1():
    leakage("v1"); return "(splits disjoint, gaps >= 2 d, no extrapolation, inputs clean)"


@test
def leakage_v2():
    leakage("v2")
    sq = dio.load_sequences("v2")
    assert "variant" not in dio.schema("v2")["model_inputs_default"]
    return "(same checks; sequence metadata not an input)"


@test
def v2_stratification():
    df, sq = dio.load("v2"), dio.load_sequences("v2")
    kinds = ["stuck", "dropout", "spike", "drift", "crack_oor", "crack_stuck"]
    ct = pd.crosstab(df.fault_type, df.split)
    for s in ("train", "val", "test"):
        for k in kinds:
            assert ct.loc[k, s] >= 15, f"{s}: {k} only {ct.loc[k, s]} rows"
        q = sq[sq.split == s]
        for var in ("benign_crack", "no_crack_gauge"):
            for b in ("building1", "building2"):
                assert ((q.variant == var) & (q.bldg == b)).any(), f"{s}/{b}: no {var}"
    eps = pd.DataFrame([(r.split, tok.split("@")[0]) for r in sq[sq.fault_episodes != ""].itertuples()
                        for tok in r.fault_episodes.split(";")], columns=["split", "kind"])
    per = pd.crosstab(eps.kind, eps.split)
    assert (per.nunique(axis=0) == 1).all(), f"fault episode pool not balanced per split:\n{per}"
    return f"(min fault rows/type/split = {int(ct.loc[kinds].min().min())}; episodes per type: " + \
           ", ".join(f"{s} {int(per[s].iloc[0])}" for s in ("train", "val", "test")) + ")"


@test
def v2_decoupling_effective():
    df = dio.load("v2").merge(dio.load_sequences("v2")[["seq_id", "variant"]], on="seq_id")
    nf = df[df.fault_type == "none"]
    assert (nf[nf.variant == "benign_crack"].d_true == 0).all()
    noc = nf[(nf.variant == "no_crack_gauge") & (nf.state_label == 2)].crack_mm.mean()
    dmg = nf[(nf.variant == "none") & (nf.state_label == 2)].crack_mm.mean()
    ben = nf[nf.variant == "benign_crack"].groupby("seq_id").crack_mm.agg(lambda s: s.iloc[-6:].mean() - s.iloc[:6].mean()).mean()
    assert dmg - noc > 0.25, "no_crack_gauge sequences still show the crack opening"
    assert ben > 0.25, "benign_crack sequences do not open"
    return f"(Danger crack_mm: normal {dmg:.2f} vs no-gauge {noc:.2f} mm; benign opening {ben:.2f} mm)"


@test
def class_balance():
    out = []
    for v in ("v1", "v2"):
        df = dio.load(v)
        for s in ("val", "test"):
            d = df[df.split == s]
            for name, n in (("state1", (d.state_label == 1).sum()), ("state2", (d.state_label == 2).sum()),
                            ("shock", d.shock_label.sum()), ("fault", (d.fault_type != "none").sum())):
                assert n >= 30, f"{v} {s} {name}: {n} rows"
        out.append(f"{v}: test state0 {100 * (df[df.split == 'test'].state_label == 0).mean():.0f} %")
    return "(" + "; ".join(out) + ")"


@test
def feature_vectors():
    out = run(["check_vectors.py"], PRE)
    line = [l for l in out.splitlines() if l.startswith("SUMMARY")][-1]
    assert "0 FAIL" in line, line
    return f"({line.strip()})"


@test
def test_vectors_extra_stable():
    p = PRE / "test_vectors_extra.json"; before = p.read_bytes()
    run(["make_test_vectors_extra.py"], GEN)
    after = p.read_bytes()
    if after != before:
        p.write_bytes(before); raise AssertionError("make_test_vectors_extra.py changed test_vectors_extra.json (restored)")
    return "(39 vectors regenerated identical)"


@test
def fog_study_runs():
    out = run([str(EVAL / "fog_aggregation_study.py"), "--version", "v2", "--out", str(TMP / "fog.md")], EVAL)
    sel = [l for l in out.splitlines() if l.startswith("**Selected")]
    assert sel, "no strategy met the selection rule"
    committed = (DATA / "dataset_documentation" / "fog_aggregation_results_v2.md").read_text(encoding="utf-8")
    assert (TMP / "fog.md").read_text(encoding="utf-8") == committed, "committed Fog results are stale: re-run the study"
    return "(" + sel[0].strip("*") + "; committed results up to date)"


if __name__ == "__main__":
    bad = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} tests passed" + (f"; FAILED: {bad}" if bad else ""))
    sys.exit(1 if bad else 0)
