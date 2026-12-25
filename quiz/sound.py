"""Music and noises of a quiz, all computed here: nothing is taken from a song or a sound bank."""
import json, sys, wave, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR = 48000; rng = np.random.default_rng(40); theme, plan, out, seed = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 0; N = int((plan["length"] + .05) * SR)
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
    "flip": lambda e: cut(noise(.12), 1400, 6000) * fall(.12, .018) * .8 + tone(740 * 2 ** (e["n"] / 6), .12, .03) * .6, "ding": lambda e: ring([880 * 2 ** (e["n"] / 6), 1760 * 2 ** (e["n"] / 6), 2637], .3, .9) * .4 + np.pad(kick(), (0, int(.9 * SR) - int(.42 * SR))) * .5,
    "answer": lambda e: boom() * 1.0, "stamp": lambda e: taiko(1.5) * .8 + np.pad(tone(300, .1, .02), (0, int(.6 * SR))) * .5,
}
def heard(x, step=.05):   # how loud the ear finds the loudest moment (A curve), in dB
    n = len(x); f = np.fft.rfftfreq(n, 1 / SR) + 1e-9; a = 1.2589 * 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2)) * (f ** 2 + 12194 ** 2))
    y = np.fft.irfft(np.fft.rfft(x) * a, n) ** 2; w = int(step * SR); c = np.concatenate([[0], np.cumsum(y)]); return 10 * np.log10(max(1e-12, (c[w:] - c[:-w]).max() / w if n > w else y.mean()))
def at_level(x, db): return x * 10 ** ((db - heard(x)) / 20)
LOUD = {"whistle": -17, "gong": -14, "pop": -21, "whoosh": -23, "slash": -22, "card": -17, "slam": -13, "tick": -17, "tock": -21, "riser": -19, "answer": -11, "stamp": -14, "flip": -20, "ding": -15}   # the music sits around -20
music, fx = np.zeros((N, 2)), np.zeros((N, 2))
def add(bus, x, at, gain=1., pan=0.):
    i = int(at * SR); j = 0
    if i < 0: j = -i; i = 0
    m = min(len(x) - j, N - i)
    if m > 0: bus[i:i + m, 0] += x[j:j + m] * gain * min(1, 1 - pan); bus[i:i + m, 1] += x[j:j + m] * gain * min(1, 1 + pan)
note = lambda k: 440 * 2 ** ((k - 69) / 12); quiet = lambda t: any(a <= t < b for a, b in plan["marks"]["calm"])

# ---------- the tune: written by the seed, two seconds a bar, never the same twice ----------
saw = lambda f, s: 2 * ((f * t_(s)) % 1) - 1
def chip(f, s=.32): x = np.sign(np.sin(2 * np.pi * f * t_(s) + .25 * np.sin(2 * np.pi * 6 * t_(s)))); return cut(x, 200, 6500) * fall(s, .12) * .34                       # an old console
def brass(f, s=.4): x = sum(saw(f * d, s) for d in (.995, 1, 1.006)); return cut(x, 120, 900 + 2600 * .5) * np.minimum(1, t_(s) / .02) * fall(s, .22) * .3
def wood(f, s=.35): return (np.sin(2 * np.pi * f * t_(s)) + .4 * np.sin(2 * np.pi * 3.93 * f * t_(s)) * fall(s, .03)) * fall(s, .1) * .8                                  # a marimba
def flute(f, s=.5): v = 1 + .006 * np.sin(2 * np.pi * 5.5 * t_(s)) * np.minimum(1, t_(s) / .15); return (np.sin(2 * np.pi * np.cumsum(f * v) / SR) + .1 * cut(noise(s), f, min(f * 4, 9000))) * np.minimum(1, t_(s) / .03) * np.clip((s - t_(s)) / .1, 0, 1) * .55
def lead(f, s=.36): x = saw(f, s) + saw(f * 1.007, s) + .6 * np.sign(np.sin(np.pi * f * t_(s))); return cut(x, 160, 5200) * np.minimum(1, t_(s) / .006) * fall(s, .17) * .24
snare = lambda: cut(noise(.26), 700, 9000) * fall(.26, .06) * .55 + tone(190, .26, .05) * .6
shake_ = lambda d=.02: cut(noise(.1), 5000) * fall(.1, d) * .5
stomp = lambda: warm(slide(110, 52, .5, .05) * fall(.5, .12) + .5 * cut(noise(.5), 200, 1400) * fall(.5, .05), 1.9)
# (time, sound, strength) over one bar of two seconds
E = lambda n, name, on, off=None, d=0.: [(d + i * 2 / n, name, on if i % 2 == 0 else (on if off is None else off)) for i in range(n)]
BEATS = {
    "foot": [
        [(0, "k", .8), (.75, "k", .8), (1.25, "k", .8), (.5, "c", .5), (1.5, "c", .5)] + E(16, "h", .24, .13),
        [(0, "S", .9), (.25, "S", .8), (.5, "c", .75), (1, "S", .9), (1.25, "S", .8), (1.5, "c", .75)] + E(8, "s", .3, .16),          # feet and hands of a whole stand
        [(0, "k", .85), (.875, "k", .6), (1.25, "k", .8), (1, "n", .6)] + E(16, "h", .2, .12) + [(1.5 + i / 24, "h", .1 + i * .012) for i in range(12)],
        [(x, "k", g) for x, g in ((0, .8), (.375, .4), (.5, .7), (.875, .4), (1, .8), (1.375, .4), (1.5, .7), (1.875, .4))] + E(16, "s", .34, .2) + [(x, "w", .3) for x in (0, .25, .625, .875, 1.125, 1.5, 1.75)],
        [(x, "k", .85) for x in (0, .5, 1, 1.5)] + [(.5, "c", .5), (1.5, "c", .5)] + [(x, "o", .3) for x in (.25, .75, 1.25, 1.75)],
        [(0, "k", .85), (.625, "k", .5), (1.25, "k", .8), (.5, "n", .6), (1.5, "n", .6), (.875, "n", .2)] + E(8, "h", .24, .2)],
    "anime": [
        [(0, "T", .62), (.75, "t", .4), (1, "T", .62), (1.5, "t", .4), (1.75, "t", .4), (.5, "c", .42), (1.5, "c", .42)] + E(16, "h", .2, .11),
        [(x, "k", .8) for x in (0, .5, 1, 1.5)] + [(.5, "n", .5), (1.5, "n", .5)] + [(x, "o", .28) for x in (.25, .75, 1.25, 1.75)] + E(16, "h", .12, .08),
        [(0, "T", .7), (.375, "t", .35), (.875, "T", .5), (1.25, "T", .6), (1, "n", .55)] + E(16, "h", .18, .1) + [(1.5 + i / 24, "h", .08 + i * .012) for i in range(12)],
        [(0, "k", .8), (.25, "k", .45), (1.125, "k", .7), (.5, "n", .6), (1.5, "n", .6), (.875, "n", .22), (1.75, "n", .25)] + E(8, "h", .24, .18),
        [(0, "T", .75), (.25, "t", .4), (.5, "t", .4), (.75, "T", .6), (1, "T", .75), (1.25, "t", .4), (1.5, "c", .5), (1.625, "t", .35), (1.75, "t", .45), (1.875, "t", .5)] + E(8, "s", .26, .14)]}
# the notes of a key, and the basses that go with it, bar after bar
MINOR, MAJOR, DORIAN, FIVE = ((0, 2, 3, 5, 7, 8, 10), [(0, 0, -4, -2), (0, -4, 3, -2), (0, 5, -4, -2), (0, 3, -2, 5), (0, -2, -4, -5)]), ((0, 2, 4, 7, 9), [(0, -5, -3, 5), (0, -3, 5, -5), (0, 0, 5, -5)]), ((0, 2, 3, 5, 7, 9, 10), [(0, 5, 0, -2), (0, 3, 5, -2)]), ((0, 3, 5, 7, 10), [(0, 3, 5, -2), (0, -2, 5, 3), (0, 0, 3, -2)])
KOTO, NIGHT, DRAMA = ((0, 2, 3, 7, 8), [(0, -4, 0, -5), (0, 0, -4, -5)]), ((0, 1, 5, 7, 8), [(0, 1, 0, -4), (0, 5, 0, 1)]), ((0, 2, 3, 5, 7, 8, 11), [(0, -4, 5, -5), (0, 5, -4, -5)])
KEYS = {"foot": [MINOR, MAJOR, DORIAN, FIVE], "anime": [KOTO, MINOR, NIGHT, FIVE, DRAMA, MAJOR]}
BASS = [(0, .375, .75, 1.25, 1.625), (0, .75, 1, 1.5), (0, .5, 1, 1.5), (0, .25, .75, 1, 1.25, 1.75), (0, .875, 1.25), (.25, .75, 1.25, 1.75)]
VOICES = {"foot": [bell, brass, wood, chip, lead], "anime": [string, flute, chip, lead, wood]}
own = np.random.default_rng(1000 + seed); pick = lambda l: l[int(own.integers(len(l)))]
drums, (scale, roads), line, voice, root = pick(BEATS[theme]), pick(KEYS[theme]), pick(BASS), pick(VOICES[theme]), int(own.integers(28, 35)); road = pick(roads)
steps = [root + 36 + 12 * o + d for o in range(2) for d in scale]
def phrase():   # walks up and down the scale, and comes back to where it started
    at, out = int(own.integers(1, len(steps) - 2)), []
    for i in range(8): out.append(None if i % 2 and own.random() < .3 else at); at = int(np.clip(at + pick([-2, -1, -1, 1, 1, 2, 3, -3]), 0, len(steps) - 1))
    return out
A, B = phrase(), phrase(); song = [A, A[:6] + B[6:], A, B]
if seed == 0:   # the tune of the very first videos
    drums, voice, root = BEATS[theme][0], (bell if theme == "foot" else string), 28
kit = dict(k=kick(), c=clap(), h=hat(), o=hat(.09), T=taiko(), t=taiko(1.45), n=snare(), s=shake_(), w=wood(900, .12), S=stomp()); keep = {}
def played(make, f): return keep.setdefault((make.__name__, round(f, 2)), make(f))
soft = {"k": .62, "S": .5, "T": .55, "t": .55, "c": 0, "n": 0, "h": .6, "o": .5, "s": .7, "w": .5}
for bar in range(int(np.ceil(plan["length"] / 2))):
    b0, up = bar * 2., road[bar % 4]
    for s, name, power in drums: add(music, kit[name], b0 + s, power * (soft[name] if quiet(b0 + s) else 1), {"h": .3, "s": -.3, "w": .35, "o": -.25}.get(name, 0) * (-1) ** int(s * 8))
    for j, s in enumerate(line): add(music, played(deep, note(root + 12 + up + (7 if j == len(line) - 1 and bar % 2 else 0))), b0 + s, .4 if not quiet(b0 + s) else .22)
    for i, k in enumerate(song[bar % 4]):
        if k is None: continue
        if i % 4 == 0: k = min((x for x in range(len(steps)) if (steps[x] - root - up) % 12 in (0, 3, 4, 7)), key=lambda x: abs(x - k), default=k)      # on the beat, a note of the chord
        add(music, played(voice, note(steps[k])), b0 + i * .25, .42 if not quiet(b0 + i * .25) else .17, .24 * (-1) ** i)
    if bar % 2 == 0:   # long chords under everything
        pad = sum(cut(saw(note(root + 24 + up + k), 2.) + saw(note(root + 24 + up + k) * 1.005, 2.), 150, 1100) for k in (0, 7, 12)) * np.minimum(1, t_(2.) / .3) * np.clip((2 - t_(2.)) / .4, 0, 1); add(music, pad, b0, .035)
for e in plan["events"]:
    add(fx, at_level(FX[e["k"]](e), LOUD[e["k"]] + (1.2 * e["n"] if e["k"] in ("tick", "tock") else 0)), e["t"])
    if e["k"] == "answer":
        if theme == "foot": add(fx, at_level(crowd(), -21), e["t"] + .02, 1, -.35); add(fx, at_level(crowd(), -21), e["t"] + .05, 1, .35)
        else: add(fx, at_level(ring([98, 147.5, 233, 311, 418, 560], .8, 1.8), -20), e["t"])
        for i, k in enumerate((0, 4 if 4 in scale else 3, 7, 12)): add(fx, at_level((bell if theme == "foot" else string)(note(root + 36 + k), .9), -19), e["t"] + .03 + i * .055, 1, -.3 + .2 * i)
duck = np.ones(N)   # the music makes room for the hits
for e in plan["events"]:
    if e["k"] in ("answer", "slam", "card", "gong", "stamp", "ding"):
        i = int(e["t"] * SR); n = int((.6 if e["k"] == "answer" else .22) * SR); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], np.linspace(.35 if e["k"] == "answer" else .6, 1, n)[:m])
room = noise(.9) * fall(.9, .16); room = cut(room, 300, 6000) / np.sqrt(np.sum(room ** 2)); music = np.stack([cut(music[:, c], 38) for c in (0, 1)], 1); music *= 10 ** ((-18 - heard(music.mean(1), 2.)) / 20); mix = music * duck[:, None] + fx
mix += .16 * np.stack([fftconvolve(mix[:, c], np.roll(room, 37 * c))[:N] for c in (0, 1)], 1)
mix *= .17 / np.sqrt((mix ** 2).mean()); raw = mix.copy(); mix = np.where(np.abs(mix) < .6, mix, np.sign(mix) * (.6 + .36 * np.tanh((np.abs(mix) - .6) / .36))); end = int(.25 * SR); mix[-end:] *= np.linspace(1, 0, end)[:, None]; mix *= .92 / np.abs(mix).max()
with wave.open(out, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype("<i2").tobytes())
for k in sorted({e["k"] for e in plan["events"]}) if "-v" in sys.argv else []:
    e = next(e for e in plan["events"] if e["k"] == k); i = int(e["t"] * SR) if e["t"] > 0 else 0; print(f"  {k:8} {heard(fx[i:i + int(.45 * SR)].mean(1)):6.1f} dB over music {heard((music * duck[:, None])[i:i + int(.45 * SR)].mean(1), .2):6.1f}")
print("  rounded off:", round(100 * float((np.abs(raw) > .6).mean()), 2), "% of the time") if "-v" in sys.argv else None
print(theme, "sound", round(N / SR, 2), "s, loudest", round(float(np.abs(mix).max()), 2), "average", round(float(np.sqrt((mix ** 2).mean())), 3))
