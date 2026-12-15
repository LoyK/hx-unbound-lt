#!/usr/bin/env python3
"""NAM A2 (Lite C=3 / Full C=8) WaveNet in numpy, written from the arithmetic of
NeuralAmpModelerCore's NAM/wavenet/a2_fast.cpp (MIT): weight order, per-layer
conv over dilated history, input mix-in, LeakyReLU(0.01), head sum of the
activations, layer1x1 residual, then a 16-tap head conv with bias and scale.

Independent of src/sharc/nam_a2.asm, so it can check that kernel.

State is explicit: per layer the history of that layer's input columns, and the
head's history of head-sum columns, so a run can start from any given history.
"""
import json

import numpy as np

KERNEL = [6] * 14 + [15, 15] + [6] * 7
DILATION = [1, 3, 7, 17, 41, 101, 239] * 2 + [1, 13] + [1, 3, 7, 17, 41, 101, 239]
HEAD_TAPS = 16
SLOPE = 0.01


def load(path, channels):
    """The weight stream of the C-channel A2 WaveNet in a .nam file (a plain
    WaveNet or one submodel of a SlimmableContainer)."""
    d = json.load(open(path))
    subs = [s["model"] for s in d["config"]["submodels"]] if d.get("architecture") == "SlimmableContainer" else [d]
    for m in subs:
        if m.get("architecture") == "WaveNet" and m["config"]["layers"][0]["channels"] == channels:
            return list(m["weights"])
    raise SystemExit(f"no {channels}-channel WaveNet in {path}")


def n_weights(c):
    return c + sum(k * c * c + c + c + c * c + c for k in KERNEL) + c * HEAD_TAPS + 1 + 1


class A2:
    """Weights in the a2_fast loader's order, as arrays:
    conv[l][k] (C_out x C_in) for tap k (k = K-1 is the newest sample),
    conv_b[l], mixin[l], l1x1[l] (C_out x C_in), l1x1_b[l], head[k] (C,), head_b, scale."""

    def __init__(self, w, c, dtype=np.float32):
        if len(w) != n_weights(c):
            raise ValueError(f"{len(w)} weights; an A2 model with {c} channels has {n_weights(c)}")
        self.c, self.dt = c, dtype
        it = iter(w)
        take = lambda n: np.array([next(it) for _ in range(n)], dtype=dtype)
        self.rech = take(c)
        self.conv, self.conv_b, self.mixin, self.l1x1, self.l1x1_b = [], [], [], [], []
        for k in KERNEL:
            raw = take(c * c * k).reshape(c, c, k)          # [out][in][tap]
            self.conv.append([raw[:, :, t].copy() for t in range(k)])
            self.conv_b.append(take(c))
            self.mixin.append(take(c))
            self.l1x1.append(take(c * c).reshape(c, c))      # [out][in]
            self.l1x1_b.append(take(c))
        hw = take(c * HEAD_TAPS).reshape(c, HEAD_TAPS)       # [ch][tap]
        self.head = [hw[:, t].copy() for t in range(HEAD_TAPS)]
        self.head_b = take(1)[0]
        self.scale = take(1)[0]
        assert next(it, None) is None

    def lookback(self, li):
        return (KERNEL[li] - 1) * DILATION[li]

    def zero_state(self):
        """Per layer: history columns for times -lookback..-1 (oldest first); head: 15 columns."""
        hist = [np.zeros((self.lookback(i), self.c), self.dt) for i in range(len(KERNEL))]
        return hist, np.zeros((HEAD_TAPS - 1, self.c), self.dt)

    def run(self, sig, state=None):
        """Output for `sig` from `state` (default silence-free zeros); returns (out, state)."""
        c, dt = self.c, self.dt
        hist, hhist = state if state is not None else self.zero_state()
        hist = [list(h) for h in hist]
        hhist = list(hhist)
        out = np.zeros(len(sig), dt)
        slope = dt(SLOPE)
        for n, x in enumerate(np.asarray(sig, dt)):
            lin = self.rech * x
            hs = np.zeros(c, dt)
            for li, (K, d) in enumerate(zip(KERNEL, DILATION)):
                h = hist[li]
                h.append(lin.copy())                          # newest column, time n
                z = np.zeros(c, dt)
                for k in range(K):                            # tap k: time n - (K-1-k)*d
                    z = z + self.conv[li][k] @ h[len(h) - 1 - (K - 1 - k) * d]
                z = z + self.conv_b[li] + self.mixin[li] * x
                a = np.where(z >= 0, z, z * slope).astype(dt)
                hs = hs + a
                lin = lin + self.l1x1[li] @ a + self.l1x1_b[li]
                del h[0]                                      # keep exactly lookback columns
            hhist.append(hs)
            y = dt(self.head_b)
            for k in range(HEAD_TAPS):
                y = y + self.head[k] @ hhist[len(hhist) - 1 - (HEAD_TAPS - 1 - k)]
            del hhist[0]
            out[n] = y * self.scale
        return out, ([np.array(h) for h in hist], np.array(hhist))


def macs_per_sample(c):
    """Multiply-accumulates per sample: conv taps, mix-in, layer1x1, head, rechannel."""
    return sum(k * c * c + c + c * c for k in KERNEL) + HEAD_TAPS * c + c


def ring_words(c):
    """Words of history the kernel keeps: per layer (K-1)*d+1 columns, head 16 columns."""
    return c * (sum((k - 1) * d + 1 for k, d in zip(KERNEL, DILATION)) + HEAD_TAPS)
