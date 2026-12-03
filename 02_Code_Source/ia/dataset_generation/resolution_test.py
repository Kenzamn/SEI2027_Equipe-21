"""Resolution re-test (README task R1): can ONE 256-sample window detect a 0.15 Hz drop?
Compares the old claim (steady sine + white noise) with a damped-oscillator + MPU noise model.
Results are [M on synthetic data], not [M] on a real building.  Run: python resolution_test.py
"""
import importlib.util
from pathlib import Path
import numpy as np
import gen_config as C
from generate_v1 import resonator, _load, PRE

feat = _load(PRE / "features_reference.py").features
rng = np.random.default_rng(7); NT = 1500; DROP = 0.15


def window(model, f, zeta):
    if model == "sine":
        t = np.arange(C.WINDOW) / C.FS_HZ
        return 0.004 * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) + rng.normal(0, C.MPU_NOISE_RMS_G, C.WINDOW)
    return C.SIGNAL_RMS_G * np.exp(rng.normal(0, C.SIGNAL_RMS_LOGSTD)) * resonator(rng, f, zeta=zeta) + rng.normal(0, C.MPU_NOISE_RMS_G, C.WINDOW)


print(f"{'model':<18}{'f0':>6}{'std_f(Hz)':>11}{'TPR 1 win':>11}{'FPR 1 win':>11}{'TPR mean6':>11}{'FPR mean6':>11}")
for model, zeta in (("sine", 0), ("damped z=1%", .01), ("damped z=1.5%", .015), ("damped z=2%", .02)):
    for f0 in (6.84, 9.10):
        m = "sine" if model == "sine" else "damped"
        h = np.array([feat(window(m, f0, zeta))["f_hz"] for _ in range(NT)])
        d = np.array([feat(window(m, f0 - DROP, zeta))["f_hz"] for _ in range(NT)])
        thr = f0 - DROP / 2
        h6, d6 = h[:NT // 6 * 6].reshape(-1, 6).mean(1), d[:NT // 6 * 6].reshape(-1, 6).mean(1)
        print(f"{model:<18}{f0:>6}{h.std():>11.3f}{(d<thr).mean():>11.2f}{(h<thr).mean():>11.2f}{(d6<thr).mean():>11.2f}{(h6<thr).mean():>11.2f}")