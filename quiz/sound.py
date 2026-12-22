"""Music and noises of a quiz, all computed here: nothing is taken from a song or a sound bank."""
import json, sys, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR = 48000; rng = np.random.default_rng(40); theme, plan, out = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]; N = int((plan["length"] + .05) * SR)
t_ = lambda s: np.arange(int(s * SR)) / SR
def cut(x, lo=None, hi=None, order=2):
    if lo: x = sosfilt(butter(order, lo, "high", fs=SR, output="sos"), x)
    if hi: x = sosfilt(butter(order, hi, "low", fs=SR, output="sos"), x)
    return x
noise = lambda s: rng.standard_normal(int(s * SR)); fall = lambda s, d: np.exp(-t_(s) / d); warm = lambda x, k=2.: np.tanh(x * k) / np.tanh(k)
def slide(f0, f1, s, d): f = f1 + (f0 - f1) * np.exp(-t_(s) / d); return np.sin(2 * np.pi * np.cumsum(f) / SR)
def sweep(s, f0, f1, width=.6):   # noise that goes from one pitch to another
    x, y, n = noise(s), np.zeros(int(s * SR)), 24; w = int(s * SR / n)
    for i in range(n):
        f = f0 * (f1 / f0) ** (i / (n - 1)); a, b = max(0, (i - 1) * w), min(len(x), (i + 2) * w); y[a:b] += cut(x[a:b], f * (1 - width / 2), min(f * (1 + width), 20000)) * np.hanning(b - a)
    return y
kick = lambda: warm(slide(170, 46, .42, .035) * fall(.42, .13) + .25 * cut(noise(.42), 1500) * fall(.42, .004), 1.8)
def clap(): x = cut(noise(.3), 900, 5200); e = sum(np.where(t_(.3) >= d, np.exp(-(t_(.3) - d) / (.008 if d < .03 else .075)), 0) for d in (0, .012, .024, .036)); return x * e * .5
hat = lambda d=.03: cut(noise(.22), 7500) * fall(.22, d) * .5
deep = lambda f, s=.55: warm(np.sin(2 * np.pi * f * t_(s)) + .35 * np.sin(4 * np.pi * f * t_(s)), 2.6) * fall(s, s * .55) * np.minimum(1, t_(s) / .004)
bell = lambda f, s=.3: warm(cut(np.sign(np.sin(2 * np.pi * f * t_(s))) + .8 * np.sign(np.sin(2 * np.pi * f * 1.4983 * t_(s))), f * .8, 7000), 1.2) * fall(s, .075) * .5
def string(f, s=.9):   # a plucked string
    n = int(SR / f); buf = cut(rng.uniform(-1, 1, n), None, 6500); y = np.zeros(int(s * SR)); b = buf.copy()
    for i in range(0, len(y), n): m = min(n, len(y) - i); y[i:i + m] = b[:m]; b = .497 * (b + np.roll(b, 1))
    return y * .8
taiko = lambda f=1.: warm(slide(150 * f, 58 * f, .7, .05) * fall(.7, .2) + .35 * cut(noise(.7), 150, 900) * fall(.7, .03), 1.9)
boom = lambda: warm(slide(120, 34, 1.7, .12) * fall(1.7, .5), 2.2) + .5 * cut(noise(1.7), 1800) * fall(1.7, .35)
def crowd(s=2.2): x = cut(noise(s), 350, 2600); w = 1 + .5 * np.interp(t_(s), np.linspace(0, s, 40), rng.uniform(-1, 1, 40)); return x * w * np.minimum(1, t_(s) / .16) * np.clip((s - t_(s)) / 1.1, 0, 1) * .9 + .12 * sum(np.sin(2 * np.pi * np.cumsum(f * (1 + .02 * np.sin(2 * np.pi * v * t_(s)))) / SR) for f, v in zip(rng.uniform(380, 900, 14), rng.uniform(3, 7, 14))) * np.clip((s - t_(s)) / 1.4, 0, 1) * np.minimum(1, t_(s) / .2) / 3
def whistle(): s = .42; f = 2750 + 130 * np.sign(np.sin(2 * np.pi * 34 * t_(s))); return (np.sin(2 * np.pi * np.cumsum(f) / SR) + .25 * cut(noise(s), 2200, 5000)) * np.minimum(1, t_(s) / .012) * np.clip((s - t_(s)) / .06, 0, 1) * .34
ring = lambda fs, d, s: sum(np.sin(2 * np.pi * f * t_(s) + i) * fall(s, d / (1 + .35 * i)) / (1 + .5 * i) for i, f in enumerate(fs))
def riser(s=1.4): k = t_(s) / s; f = 180 * 2 ** (k * 2.4); return (.3 * cut(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)), 200, 3500) + .8 * sweep(s, 400, 9000)) * k ** 2.2
hiss = lambda: sweep(.42, 500, 5200, .9) * 1.5
blade = lambda: sweep(.3, 1800, 9500, .8) * 1.3 + np.pad(ring([3120, 4710, 6330, 8020], .11, .24) * .18, (int(.06 * SR), 0))[:int(.3 * SR)]
tone = lambda f, s, d: np.sin(2 * np.pi * f * t_(s)) * fall(s, d)
pop = lambda f=1.: slide(420 * f, 980 * f, .14, .03) * fall(.14, .035)
FX = {
    "whistle": lambda e: whistle() * .8, "gong": lambda e: ring([98, 147.5, 233, 311, 418, 560, 742], 1.1, 2.4) * .36 + np.pad(taiko(.8), (0, int(1.7 * SR)))[:int(2.4 * SR)] * .8, "pop": lambda e: pop() * .6, "whoosh": lambda e: hiss(), "slash": lambda e: blade(),
    "card": lambda e: np.pad(pop(1 + .1 * e["n"]) * .55, (0, int(.28 * SR)))[:int(.42 * SR)] + kick() * .5, "slam": lambda e: taiko(1 + .12 * e["n"]) * .95 + np.pad(cut(noise(.2), 1200) * fall(.2, .02) * .5, (0, int(.5 * SR))),
    "tick": lambda e: (tone(1900, .09, .016) + .6 * tone(950, .09, .022)) * (.62 + .16 * e["n"]), "tock": lambda e: (tone(1350, .08, .012) + .5 * tone(675, .08, .02)) * (.4 + .1 * e["n"]), "riser": lambda e: riser() * .62,
    "answer": lambda e: boom() * 1.0, "stamp": lambda e: taiko(1.5) * .8 + np.pad(tone(300, .1, .02), (0, int(.6 * SR))) * .5,
}
def heard(x, step=.05):   # how loud the ear finds the loudest moment (A curve), in dB
    n = len(x); f = np.fft.rfftfreq(n, 1 / SR) + 1e-9; a = 1.2589 * 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2)) * (f ** 2 + 12194 ** 2))
    y = np.fft.irfft(np.fft.rfft(x) * a, n) ** 2; w = int(step * SR); c = np.concatenate([[0], np.cumsum(y)]); return 10 * np.log10(max(1e-12, (c[w:] - c[:-w]).max() / w if n > w else y.mean()))
def at_level(x, db): return x * 10 ** ((db - heard(x)) / 20)
LOUD = {"whistle": -17, "gong": -14, "pop": -21, "whoosh": -23, "slash": -22, "card": -17, "slam": -13, "tick": -17, "tock": -21, "riser": -19, "answer": -11, "stamp": -14}   # the music sits around -20
music, fx = np.zeros((N, 2)), np.zeros((N, 2))
def add(bus, x, at, gain=1., pan=0.):
    i = int(at * SR); j = 0
    if i < 0: j = -i; i = 0
    m = min(len(x) - j, N - i)
    if m > 0: bus[i:i + m, 0] += x[j:j + m] * gain * min(1, 1 - pan); bus[i:i + m, 1] += x[j:j + m] * gain * min(1, 1 + pan)
note = lambda k: 440 * 2 ** ((k - 69) / 12); M = plan["marks"]; calm = lambda t: any(M["first"] + i * M["round"] + M["ask"] <= t < M["first"] + i * M["round"] + M["show"] - .01 for i in range(M["rounds"]))
kit = dict(k=kick(), c=clap(), h=hat(), o=hat(.09), T=taiko(), t=taiko(1.45))
for bar in range(int(np.ceil(plan["length"] / 2))):
    b0 = bar * 2.; low = calm
    if theme == "foot":
        for s in (0, .75, 1.25): add(music, kit["k"], b0 + s, .8 if not low(b0 + s) else .5)
        for s in (.5, 1.5): add(music, kit["c"], b0 + s, .0 if low(b0 + s) else .5)
        for i in range(16): add(music, kit["o"] if i % 8 == 6 else kit["h"], b0 + i * .125, (.24 if i % 2 == 0 else .13) * (.6 if low(b0 + i * .125) else 1), .35 if i % 2 else -.2)
        for s, k in ((0, 28), (.375, 28), (.75, 31), (1.25, 28), (1.625, 26)): add(music, deep(note(k + 12)), b0 + s, .42 if not low(b0 + s) else .24)
        for i, k in enumerate([(76, 0, 79, 76, 0, 74, 71, 0), (76, 0, 79, 81, 0, 79, 76, 74)][bar % 2]):
            if k: add(music, bell(note(k - 12)), b0 + i * .25, .3 if not low(b0 + i * .25) else .1, .15 * (-1) ** i)
    else:
        for s, w in ((0, "T"), (.75, "t"), (1., "T"), (1.5, "t"), (1.75, "t")): add(music, kit[w], b0 + s, (.62 if w == "T" else .4) * (.55 if low(b0 + s) else 1))
        for s in (.5, 1.5): add(music, kit["c"], b0 + s, 0 if low(b0 + s) else .42)
        for i in range(16): add(music, kit["h"], b0 + i * .125, (.2 if i % 2 == 0 else .11) * (.6 if low(b0 + i * .125) else 1), .3 if i % 2 else -.3)
        for s, k in ((0, 33), (.75, 33), (1., 29), (1.5, 28)): add(music, deep(note(k + 12), .5), b0 + s, .36 if not low(b0 + s) else .2)
        for i, k in enumerate([(69, 76, 77, 76, 72, 71, 69, 64), (69, 72, 76, 81, 77, 76, 72, 71)][bar % 2]): add(music, string(note(k)), b0 + i * .25, .5 if not low(b0 + i * .25) else .24, .3 * (-1) ** i)
for e in plan["events"]:
    add(fx, at_level(FX[e["k"]](e), LOUD[e["k"]] + (1.2 * e["n"] if e["k"] in ("tick", "tock") else 0)), e["t"])
    if e["k"] == "answer":
        if theme == "foot": add(fx, at_level(crowd(), -21), e["t"] + .02, 1, -.35); add(fx, at_level(crowd(), -21), e["t"] + .05, 1, .35); chord = (64, 67, 71, 76)
        else: add(fx, at_level(ring([98, 147.5, 233, 311, 418, 560], .8, 1.8), -20), e["t"]); chord = (69, 72, 76, 81)
        for i, k in enumerate(chord): add(fx, at_level((bell if theme == "foot" else string)(note(k), .9), -19), e["t"] + .03 + i * .055, 1, -.3 + .2 * i)
duck = np.ones(N)   # the music makes room for the hits
for e in plan["events"]:
    if e["k"] in ("answer", "slam", "card", "gong", "stamp"):
        i = int(e["t"] * SR); n = int((.6 if e["k"] == "answer" else .22) * SR); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], np.linspace(.35 if e["k"] == "answer" else .6, 1, n)[:m])
room = noise(.9) * fall(.9, .16); room = cut(room, 300, 6000) / np.sqrt(np.sum(room ** 2)); music = np.stack([cut(music[:, c], 38) for c in (0, 1)], 1); music *= 10 ** ((-18 - heard(music.mean(1), 2.)) / 20); mix = music * duck[:, None] + fx
mix += .16 * np.stack([fftconvolve(mix[:, c], np.roll(room, 37 * c))[:N] for c in (0, 1)], 1)
mix *= .17 / np.sqrt((mix ** 2).mean()); raw = mix.copy(); mix = np.where(np.abs(mix) < .6, mix, np.sign(mix) * (.6 + .36 * np.tanh((np.abs(mix) - .6) / .36))); end = int(.25 * SR); mix[-end:] *= np.linspace(1, 0, end)[:, None]; mix *= .92 / np.abs(mix).max()
import wave
with wave.open(out, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype("<i2").tobytes())
for k in sorted({e["k"] for e in plan["events"]}) if "-v" in sys.argv else []:
    e = next(e for e in plan["events"] if e["k"] == k); i = int(e["t"] * SR) if e["t"] > 0 else 0; print(f"  {k:8} {heard(fx[i:i + int(.45 * SR)].mean(1)):6.1f} dB over music {heard((music * duck[:, None])[i:i + int(.45 * SR)].mean(1), .2):6.1f}")
print("  rounded off:", round(100 * float((np.abs(raw) > .6).mean()), 2), "% of the time") if "-v" in sys.argv else None
print(theme, "sound", round(N / SR, 2), "s, loudest", round(float(np.abs(mix).max()), 2), "average", round(float(np.sqrt((mix ** 2).mean())), 3))
