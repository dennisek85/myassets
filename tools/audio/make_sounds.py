"""Sounds made by script (no licence questions): rain, wind, street hum, the boiler, a siren, an engine, the phone, a
heartbeat for being seen, interface clicks. python art_src/audio/make_sounds.py   -> audio/made/*.wav (mono, 22 kHz)
Loops are made seamless by building them from whole periods and a crossfade of their ends.
Names after the script only write those files (the rest is still computed, so every sound stays the same):
python art_src/audio/make_sounds.py horn car_alarm"""
import os, sys, wave
import numpy as np

R = 22050
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "audio", "made")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


ONLY = set(sys.argv[1:])


def save(name, x, peak=0.8):
    if ONLY and name not in ONLY:
        return
    x = np.asarray(x, dtype=np.float64)
    x = x / max(1e-9, np.abs(x).max()) * peak
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    print(name, round(len(x) / R, 2), "s")


def lowpass(x, cut):
    a = np.exp(-2 * np.pi * cut / R)
    y = np.empty_like(x); s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s
        y[i] = s
    return y


def loop(x, fade=0.25):
    """The last part fades into the start, so the end meets the beginning."""
    n = int(fade * R)
    head, tail = x[:n], x[-n:]
    t = np.linspace(0, 1, n)
    x = x[n:].copy()
    x[-n:] = tail * (1 - t) + head * t
    return x


def env(n, a, d):
    e = np.ones(n)
    ai, di = int(a * R), int(d * R)
    e[:ai] = np.linspace(0, 1, ai) if ai else 1
    e[-di:] = np.linspace(1, 0, di) ** 2 if di else 1
    return e


def noise(sec):
    return rng.standard_normal(int(sec * R))


def fast_lowpass(x, cut):
    # one-pole in numpy via FFT shaping (quick enough for minutes of sound)
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / R)
    f /= np.sqrt(1 + (fr / cut) ** 2)
    return np.fft.irfft(f, len(x))


def band(x, lo, hi):
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / R)
    f *= (fr > lo) & (fr < hi)
    return np.fft.irfft(f, len(x))


# Rain: a hiss and many small drops on hard ground
n = noise(12.25)
rain = fast_lowpass(n, 5000) - fast_lowpass(n, 400) * 0.8
drops = np.zeros_like(rain)
for p in rng.integers(0, len(rain) - 400, 1400):
    k = int(rng.integers(60, 300))
    drops[p:p + k] += rng.standard_normal(k) * np.exp(-np.arange(k) / (k / 5)) * rng.uniform(0.2, 1.0)
rain = rain * 0.6 + band(drops, 900, 7000) * 0.9
save("rain_loop", loop(rain), 0.6)

# Wind: slow swells of low noise
n = noise(16.25)
w = fast_lowpass(n, 380)
swell = 0.55 + 0.45 * np.sin(np.linspace(0, 4 * np.pi, len(w)) + 0.6 * np.sin(np.linspace(0, 9 * np.pi, len(w))))
save("wind_loop", loop(w * swell), 0.5)

# Street hum: a far road and the town's drone, with a faint mains hum
t = np.arange(int(10.25 * R)) / R
hum = fast_lowpass(noise(10.25), 220) * 1.0 + 0.05 * np.sin(2 * np.pi * 50 * t) + 0.03 * np.sin(2 * np.pi * 100 * t)
save("street_loop", loop(hum), 0.45)

# The boiler: a low roar, a flame flutter and a slow throb
t = np.arange(int(8.25 * R)) / R
roar = fast_lowpass(noise(8.25), 160) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t))
flutter = band(noise(8.25), 300, 1200) * (0.15 + 0.1 * np.sin(2 * np.pi * 7.3 * t))
save("boiler_loop", loop(roar + flutter), 0.6)

# Neon or a lamp: a 50 Hz buzz
t = np.arange(int(4.0 * R)) / R
buzz = sum(np.sin(2 * np.pi * 100 * k * t) / k for k in range(1, 9)) * (0.9 + 0.1 * np.sin(2 * np.pi * 3 * t))
save("buzz_loop", buzz, 0.35)

# A Swedish siren: two tones, high and low
t = np.arange(int(2.0 * R)) / R
f = np.where((t % 1.0) < 0.5, 660.0, 495.0)
ph = 2 * np.pi * np.cumsum(f) / R
siren = np.sign(np.sin(ph)) * 0.3 + np.sin(ph) * 0.7
save("siren_loop", fast_lowpass(siren, 2500), 0.5)

# An engine at idle; the game raises the pitch with speed
t = np.arange(int(2.0 * R)) / R
f0 = 30.0
eng = sum(np.sin(2 * np.pi * f0 * k * t + rng.uniform(0, 6)) * (1 / k) for k in range(1, 12))
eng = eng * (1 + 0.25 * np.sin(2 * np.pi * f0 / 2 * t)) + fast_lowpass(noise(2.0), 300) * 0.4
save("engine_loop", eng, 0.5)

# Tyres on wet asphalt
save("skid_loop", loop(band(noise(3.25), 600, 3500) * 0.8 + fast_lowpass(noise(3.25), 200)), 0.5)

# The phone: a short two-note chime
def tone(fr, sec, dec=10.0):
    t = np.arange(int(sec * R)) / R
    return np.sin(2 * np.pi * fr * t) * np.exp(-t * dec) + 0.3 * np.sin(4 * np.pi * fr * t) * np.exp(-t * dec * 1.5)
save("phone_text", np.concatenate([tone(988, 0.12), tone(1319, 0.3, 7)]), 0.6)

# Seen: a heartbeat, faster when it matters (the game plays it faster)
t = np.arange(int(0.9 * R)) / R
beat = np.zeros_like(t)
for s0, amp in ((0.0, 1.0), (0.22, 0.7)):
    m = t >= s0
    tt = t[m] - s0
    beat[m] += amp * np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 18)
save("heartbeat", beat, 0.8)

# Interface
save("ui_click", tone(2200, 0.05, 80) + band(noise(0.05), 2000, 8000) * np.exp(-np.arange(int(0.05 * R)) / 200) * 0.3, 0.5)
save("ui_open", np.concatenate([tone(660, 0.06, 30), tone(880, 0.12, 25)]), 0.45)
save("ui_deny", np.concatenate([tone(330, 0.08, 20), tone(262, 0.16, 15)]), 0.45)

# Cash: paper notes riffled
x = np.zeros(int(0.5 * R))
for i in range(7):
    p = int(i * 0.06 * R)
    k = int(0.04 * R)
    x[p:p + k] += band(noise(k / R), 1500, 7000)[:k] * np.exp(-np.arange(k) / (k / 4))
save("cash", x, 0.6)

# A coin
save("coin", tone(2637, 0.4, 9) + tone(3520, 0.4, 12) * 0.5, 0.5)

# New sounds go below this line, so the random numbers of the ones above never change.

# A car horn: two flat tones a third apart (about 415 and 500 Hz), buzzy, short
t = np.arange(int(0.42 * R)) / R
def saw(fr):
    return 2.0 * ((fr * t) % 1.0) - 1.0
horn = (saw(415.0) + saw(498.0) * 0.8) * (1.0 + 0.04 * np.sin(2 * np.pi * 31 * t))
horn = fast_lowpass(horn, 1800) * env(len(t), 0.012, 0.06)
save("horn", horn, 0.75)

# A car alarm: one second of a fast yelp between 950 and 1650 Hz; the game repeats it while the alarm runs
t = np.arange(int(1.0 * R)) / R
f = 950.0 + 700.0 * (0.5 + 0.5 * np.sin(2 * np.pi * 6.0 * t))
ph = 2 * np.pi * np.cumsum(f) / R
alarm = np.sign(np.sin(ph)) * 0.45 + np.sin(ph) * 0.55
save("car_alarm", fast_lowpass(alarm, 3200) * env(len(t), 0.005, 0.01), 0.7)

# Road step 32: area beds, blended by where you are, the hour and the weather (scripts/autoload/sound.gd bed_mix).
# The harbour: water lapping at the quay in slow swells, small slaps against the stone, a moored boat's rope creaking
sec = 20.25
t = np.arange(int(sec * R)) / R
swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 5.0 + 0.8 * np.sin(2 * np.pi * t / 7.0))
lap = fast_lowpass(noise(sec), 420) * swell
slaps = np.zeros_like(t)
pos = 0.3
while pos < sec - 1.0:
    k = int(rng.uniform(0.12, 0.3) * R)
    p = int(pos * R)
    slaps[p:p + k] += band(rng.standard_normal(k), 180, 900) * np.exp(-np.arange(k) / (k / 3)) * rng.uniform(0.4, 1.0)
    pos += rng.uniform(0.6, 2.1)
creak = np.zeros_like(t)
for c0 in (3.1, 11.7, 16.4):
    n = int(rng.uniform(0.5, 0.9) * R)
    tt = np.arange(n) / R
    f = rng.uniform(170, 230) + 40 * np.sin(np.pi * tt / tt[-1])
    ph = 2 * np.pi * np.cumsum(f) / R
    p = int(c0 * R)
    creak[p:p + n] += fast_lowpass(np.sign(np.sin(ph)) * (0.6 + 0.4 * rng.random(n)), 900) * env(n, 0.08, 0.2)
save("bed_harbour", loop(lap * 1.0 + slaps * 1.6 + creak * 0.25), 0.6)

# Gulls by day: a few far calls, a falling "kyow" in short runs, with long rests
sec = 24.25
gulls = np.zeros(int(sec * R))
for c0 in (1.0, 8.6, 15.2, 19.9):
    p = int(c0 * R)
    for s in range(int(rng.integers(2, 6))):
        n = int(rng.uniform(0.18, 0.3) * R)
        tt = np.arange(n) / R
        f0 = rng.uniform(1200, 1600)
        f = f0 - (f0 - rng.uniform(700, 950)) * (tt / tt[-1]) ** 0.7
        ph = 2 * np.pi * np.cumsum(f) / R
        call = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * env(n, 0.02, 0.08)
        q = p + int(s * rng.uniform(0.28, 0.4) * R)
        gulls[q:q + n] += call * rng.uniform(0.5, 1.0)
save("gulls_loop", loop(fast_lowpass(gulls, 3500) + fast_lowpass(noise(sec), 300) * 0.02), 0.5)

# The estate: a still courtyard, a far ventilation drone, and once a dog barking some blocks away
sec = 30.25
t = np.arange(int(sec * R)) / R
court = fast_lowpass(noise(sec), 140) * 0.7 + 0.06 * np.sin(2 * np.pi * 118 * t) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.13 * t))
dog = np.zeros_like(t)
for b0 in (9.0, 9.42, 10.3, 21.6):
    n = int(0.16 * R)
    tt = np.arange(n) / R
    f = 420 - 140 * tt / tt[-1]
    ph = 2 * np.pi * np.cumsum(f) / R
    bark = (np.sin(ph) + 0.6 * np.sin(2 * ph)) * 0.6 + band(rng.standard_normal(n), 400, 1600) * 0.5
    p = int(b0 * R)
    dog[p:p + n] += bark * env(n, 0.01, 0.1)
save("bed_estate", loop(court + fast_lowpass(dog, 1400) * 0.35), 0.45)

# Small birds by day in the estate's trees: sparrow chirps in little groups, a tit's two notes, once a blackbird phrase
sec = 18.25
birds = np.zeros(int(sec * R))
def chirp(f0, f1, d):
    n = int(d * R)
    tt = np.arange(n) / R
    ph = 2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / R
    return np.sin(ph) * env(n, 0.005, d * 0.5)
pos = 0.4
while pos < sec - 1.2:
    p = int(pos * R)
    if rng.random() < 0.25:  # a great tit: "ti-tuu"
        for s in range(3):
            a = chirp(5200, 5000, 0.07); b = chirp(3600, 3400, 0.11)
            q = p + int(s * 0.3 * R)
            birds[q:q + len(a)] += a * 0.6
            birds[q + int(0.12 * R):q + int(0.12 * R) + len(b)] += b * 0.6
    else:  # sparrows
        for s in range(int(rng.integers(2, 6))):
            c = chirp(rng.uniform(3500, 4500), rng.uniform(2800, 5200), rng.uniform(0.04, 0.08))
            q = p + int(s * rng.uniform(0.09, 0.16) * R)
            birds[q:q + len(c)] += c * rng.uniform(0.3, 0.8)
    pos += rng.uniform(0.7, 2.0)
p = int(12.0 * R)
for i, (f0, f1, d) in enumerate(((1900, 2400, 0.18), (2400, 2100, 0.14), (2600, 1800, 0.22), (2000, 2300, 0.12))):
    c = chirp(f0, f1, d)
    q = p + int(i * 0.2 * R)
    birds[q:q + len(c)] += c * 0.7
save("birds_loop", loop(birds + fast_lowpass(noise(sec), 2000) * 0.01), 0.45)

# Road step 32, one-shots over the beds: single gull calls (three), a ship's horn far off, a far dog (two)
for i in range(3):
    n = int(rng.uniform(0.9, 1.6) * R)
    call = np.zeros(n)
    p = 0
    for s in range(int(rng.integers(2, 5))):
        k = int(rng.uniform(0.16, 0.28) * R)
        if p + k >= n:
            break
        tt = np.arange(k) / R
        f0 = rng.uniform(1250, 1650)
        f = f0 - (f0 - rng.uniform(750, 950)) * (tt / tt[-1]) ** 0.7
        ph = 2 * np.pi * np.cumsum(f) / R
        call[p:p + k] += (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * env(k, 0.02, 0.08) * rng.uniform(0.6, 1.0)
        p += k + int(rng.uniform(0.04, 0.12) * R)
    save("gull_%d" % (i + 1), fast_lowpass(call, 3800), 0.6)
t = np.arange(int(3.6 * R)) / R
horn = sum(np.sin(2 * np.pi * 98.0 * k * t + rng.uniform(0, 6)) / k ** 1.3 for k in range(1, 10))
horn = horn + 0.6 * sum(np.sin(2 * np.pi * 123.5 * k * t) / k ** 1.5 for k in range(1, 7))
save("ship_horn", fast_lowpass(horn, 900) * env(len(t), 0.35, 1.2), 0.7)
for i in range(2):
    n = int(1.4 * R)
    dog = np.zeros(n)
    for b0 in ((0.0, 0.38, 0.9) if i == 0 else (0.0, 0.3)):
        k = int(0.17 * R)
        tt = np.arange(k) / R
        f = rng.uniform(380, 470) - 150 * tt / tt[-1]
        ph = 2 * np.pi * np.cumsum(f) / R
        bark = (np.sin(ph) + 0.6 * np.sin(2 * ph)) * 0.6 + band(rng.standard_normal(k), 400, 1600) * 0.5
        p = int(b0 * R)
        dog[p:p + k] += bark * env(k, 0.01, 0.1)
    save("dog_%d" % (i + 1), fast_lowpass(dog, 1500), 0.6)

# Road step 33: place sounds. A drinks fridge: the compressor's hum and a soft fan
sec = 6.25
t = np.arange(int(sec * R)) / R
fridge = sum(np.sin(2 * np.pi * 50.0 * k * t + rng.uniform(0, 6)) / k ** 1.6 for k in range(1, 8)) * 0.3 + fast_lowpass(noise(sec), 600) * 0.5
save("fridge_loop", loop(fridge), 0.4)
# A pizzeria kitchen: the extractor fan, the oven's low roar, now and then plates and a pan
sec = 12.25
t = np.arange(int(sec * R)) / R
kitchen = band(noise(sec), 200, 2000) * 0.5 + fast_lowpass(noise(sec), 120) * 0.6
for c0 in rng.uniform(0.5, sec - 1.0, 9):
    n = int(0.35 * R)
    tt = np.arange(n) / R
    f = rng.uniform(2200, 4200)
    clink = (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 2.76 * tt)) * np.exp(-tt * 22)
    p = int(c0 * R)
    kitchen[p:p + n] += clink * rng.uniform(0.2, 0.5)
save("kitchen_loop", loop(kitchen), 0.45)
# A barber's clippers: a buzz in runs with rests, and a pair of scissor snips between
sec = 8.25
t = np.arange(int(sec * R)) / R
gate = np.zeros_like(t)
pos = 0.2
while pos < sec - 0.5:
    on = rng.uniform(1.2, 2.6)
    a, b = int(pos * R), int(min(sec, pos + on) * R)
    gate[a:b] = env(b - a, 0.04, 0.06)
    pos += on + rng.uniform(0.6, 1.4)
clip = fast_lowpass(2.0 * ((122.0 * t) % 1.0) - 1.0, 3000) * gate
for c0 in rng.uniform(0.3, sec - 0.5, 5):
    for d in (0.0, 0.16):
        k = int(0.03 * R)
        p = int((c0 + d) * R)
        clip[p:p + k] += band(rng.standard_normal(k), 2500, 8000) * np.exp(-np.arange(k) / (k / 4)) * 0.8
save("clippers_loop", loop(clip), 0.45)
# A café: the grinder, the steam wand, cups on saucers
sec = 14.25
t = np.arange(int(sec * R)) / R
cafe = fast_lowpass(noise(sec), 400) * 0.08
g0, g1 = int(1.0 * R), int(3.2 * R)
cafe[g0:g1] += band(rng.standard_normal(g1 - g0), 300, 3000) * (0.8 + 0.2 * np.sin(2 * np.pi * 31 * t[g0:g1])) * env(g1 - g0, 0.05, 0.2) * 0.6
s0, s1 = int(6.5 * R), int(10.0 * R)
cafe[s0:s1] += band(rng.standard_normal(s1 - s0), 3000, 9000) * env(s1 - s0, 0.2, 0.5) * 0.5
for c0 in (4.2, 4.5, 11.3, 12.6):
    n = int(0.25 * R)
    tt = np.arange(n) / R
    f = rng.uniform(2600, 3600)
    p = int(c0 * R)
    cafe[p:p + n] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 30) * 0.5
save("espresso_loop", loop(cafe), 0.45)
# A pawn shop's wall clock: one tick a second (tick and tock) over a quiet room
sec = 4.0
t = np.arange(int(sec * R)) / R
tick = fast_lowpass(noise(sec), 300) * 0.03
for i in range(4):
    k = int(0.02 * R)
    p = int(i * R)
    tick[p:p + k] += band(rng.standard_normal(k), 1500 if i % 2 else 2200, 6000) * np.exp(-np.arange(k) / (k / 5))
save("tick_loop", tick, 0.35)
# A strip press: the screw and the boards creak now and then under the weight
sec = 10.25
press = fast_lowpass(noise(sec), 200) * 0.05
for c0 in (1.2, 4.9, 7.6):
    n = int(rng.uniform(0.4, 0.8) * R)
    tt = np.arange(n) / R
    f = rng.uniform(140, 210) + 30 * np.sin(np.pi * tt / tt[-1])
    ph = 2 * np.pi * np.cumsum(f) / R
    p = int(c0 * R)
    press[p:p + n] += fast_lowpass(np.sign(np.sin(ph)) * (0.6 + 0.4 * rng.random(n)), 1100) * env(n, 0.06, 0.2) * 0.5
save("press_loop", loop(press), 0.4)
# Coca leaves soaking: drips into the tub
sec = 8.25
drip = np.zeros(int(sec * R))
pos = 0.3
while pos < sec - 0.6:
    n = int(0.12 * R)
    tt = np.arange(n) / R
    f = rng.uniform(700, 1300) * (1 + 1.5 * tt / tt[-1])
    ph = 2 * np.pi * np.cumsum(f) / R
    p = int(pos * R)
    drip[p:p + n] += np.sin(ph) * np.exp(-tt * 40) * rng.uniform(0.4, 1.0)
    pos += rng.uniform(0.35, 1.3)
save("drip_loop", loop(drip + fast_lowpass(noise(sec), 300) * 0.02), 0.45)
# The phone: closing (two notes down), a sent text (a short rising whoosh), a vibration, a sharp warning tone
save("phone_close", np.concatenate([tone(880, 0.06, 30), tone(660, 0.12, 25)]), 0.45)
n = int(0.28 * R)
tt = np.arange(n) / R
sweep = band(rng.standard_normal(n), 800, 6000) * np.sin(np.pi * tt / tt[-1]) ** 2
save("phone_send", sweep + tone(1568, 0.28, 14)[:n] * 0.3, 0.5)
vib = np.zeros(int(0.75 * R))
for v0 in (0.0, 0.42):
    n = int(0.28 * R)
    tt = np.arange(n) / R
    buzz = np.sign(np.sin(2 * np.pi * 165 * tt)) * 0.6 + band(rng.standard_normal(n), 150, 900) * 0.3
    p = int(v0 * R)
    vib[p:p + n] += fast_lowpass(buzz, 1200) * env(n, 0.01, 0.03)
save("vibrate", vib, 0.55)
def sq(fr, sec):
    t = np.arange(int(sec * R)) / R
    return fast_lowpass(np.sign(np.sin(2 * np.pi * fr * t)), 4000) * env(len(t), 0.004, 0.03)
save("phone_warn", np.concatenate([sq(1760, 0.1), np.zeros(int(0.04 * R)), sq(1760, 0.1), np.zeros(int(0.04 * R)), sq(1319, 0.22)]), 0.55)

# Road step 41: a ping, the crew pointing at something (two bright notes, the second ringing out)
save("ping", np.concatenate([tone(1568, 0.07, 25), tone(2093, 0.28, 11)]), 0.5)
