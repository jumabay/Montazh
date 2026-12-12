"""audio — звук: 18 синтезированных SFX, музыкальная подложка, обработка голоса, дакинг, микс.

Все звуки и музыка синтезируются здесь же (numpy) — это собственная генерация, без
сторонних сэмплов, поэтому их можно использовать коммерчески без лицензий.
"""
import math
import os
import wave

import numpy as np

from . import core as C

SR = 48000
_rng = np.random.default_rng(42)


def _t(d):
    return np.arange(int(d * SR)) / SR


def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(r, 1e-4))
    return e


def _noise(d, seed=0):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def _lp(x, cutoff):
    """низкочастотный фильтр через FFT (cutoff — Гц, скаляр)"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / max(20, cutoff)) ** 4)
    return np.fft.irfft(X, len(x))


def _bp(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= ((f > lo) & (f < hi))
    return np.fft.irfft(X, len(x))


def _norm(x, peak=0.8):
    m = np.abs(x).max() or 1
    return x / m * peak


def _sweep_noise(d, f0, f1, seed=1):
    """шум с движущейся полосой (whoosh): обрабатываем кусками"""
    n = int(d * SR)
    x = _noise(d, seed)
    out = np.zeros(n)
    seg = 2048
    for i in range(0, n, seg):
        k = i / n
        fc = f0 * (f1 / f0) ** k
        part = x[max(0, i - seg):i + seg * 2]
        y = _bp(part, fc * 0.6, fc * 1.6)
        off = i - max(0, i - seg)
        out[i:i + seg] = y[off:off + seg][:len(out[i:i + seg])]
    return out


# ---------------------------------------------------------------- 18 эффектов
def whoosh(d=0.55):
    x = _sweep_noise(d, 300, 3500, 3)
    t = np.linspace(0, 1, len(x))
    return _norm(x * np.exp(-((t - 0.6) ** 2) / 0.05), 0.7)


def swipe(d=0.32):
    x = _sweep_noise(d, 2500, 700, 5)
    t = np.linspace(0, 1, len(x))
    return _norm(x * np.sin(np.pi * t) ** 2, 0.55)


def transition(d=0.7):
    x = whoosh(d)[::-1] * 0.6 + whoosh(d) * 0.4
    return _norm(x, 0.6)


def mouse_click():
    t = _t(0.05)
    x = (np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 400) + _noise(0.05, 7) * np.exp(-t * 600) * 0.6)
    t2 = _t(0.05)
    y = np.sin(2 * np.pi * 2400 * t2) * np.exp(-t2 * 500) * 0.6
    out = np.zeros(int(0.12 * SR))
    out[:len(x)] += x
    out[int(0.06 * SR):int(0.06 * SR) + len(y)] += y
    return _norm(out, 0.6)


def digital_click():
    t = _t(0.06)
    return _norm(np.sign(np.sin(2 * np.pi * 1800 * t)) * np.exp(-t * 120) * 0.5 + np.sin(2 * np.pi * 3600 * t) * np.exp(-t * 200), 0.45)


def soft_pop():
    t = _t(0.12)
    f = 900 * np.exp(-t * 25) + 300
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35), 0.6)


def notification():
    out = np.zeros(int(0.6 * SR))
    for i, (f, st) in enumerate(((1319, 0), (1760, 0.12))):
        t = _t(0.45)
        x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2 * t)) * _env(len(t), 0.003, 0.15)
        i0 = int(st * SR)
        out[i0:i0 + len(x)] += x[:len(out) - i0]
    return _norm(out, 0.5)


def coin():
    t = _t(0.7)
    x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * dcy) * a for f, dcy, a in
            ((2093, 6, 1), (2637, 7, 0.6), (4186, 10, 0.4), (5274, 12, 0.25)))
    out = np.zeros(int(0.8 * SR))
    out[:len(x)] += x * 0.6
    out[int(0.08 * SR):int(0.08 * SR) + len(x)] += x[:len(out) - int(0.08 * SR)]
    return _norm(out, 0.5)


def cash_register():
    t = _t(0.25)
    drawer = _lp(_noise(0.25, 9), 1500) * np.exp(-t * 14)
    bell = coin()
    out = np.zeros(int(0.9 * SR))
    out[:len(drawer)] += _norm(drawer, 0.6)
    out[int(0.12 * SR):int(0.12 * SR) + len(bell)] += bell[:len(out) - int(0.12 * SR)]
    return _norm(out, 0.6)


def keyboard(n=6, gap=0.075):
    out = np.zeros(int((n * gap + 0.1) * SR))
    rng = np.random.default_rng(11)
    for i in range(n):
        t = _t(0.04)
        f = 1800 + rng.random() * 1200
        x = (_bp(_noise(0.04, i), f * 0.7, f * 1.4) * np.exp(-t * 180))
        i0 = int((i * gap + rng.random() * 0.02) * SR)
        out[i0:i0 + len(x)] += _norm(x, 0.5 + rng.random() * 0.3)
    return _norm(out, 0.5)


def camera_shutter():
    out = np.zeros(int(0.25 * SR))
    for st in (0, 0.09):
        t = _t(0.06)
        x = _bp(_noise(0.06, int(st * 100)), 1500, 7000) * np.exp(-t * 90)
        i0 = int(st * SR)
        out[i0:i0 + len(x)] += x
    return _norm(out, 0.6)


def bass_hit():
    t = _t(0.7)
    f = 40 + 110 * np.exp(-t * 22)
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5), 0.9)


def impact():
    t = _t(0.6)
    body = bass_hit()[:len(t)]
    crack = _lp(_noise(0.6, 13), 4000) * np.exp(-t * 30)
    return _norm(body + 0.5 * _norm(crack), 0.85)


def cinematic_hit():
    t = _t(2.2)
    boom = np.sin(2 * np.pi * np.cumsum(32 + 70 * np.exp(-t * 9)) / SR) * np.exp(-t * 2.2)
    noise = _lp(_noise(2.2, 17), 900) * np.exp(-t * 3)
    rev = np.convolve(_noise(0.4, 19) * np.exp(-_t(0.4) * 9), np.ones(1), "same")
    tail = np.convolve(_lp(_noise(2.2, 21), 3000) * np.exp(-t * 8), rev[:2000], "same") * 0.002
    return _norm(boom + 0.35 * _norm(noise) + tail, 0.9)


def rise(d=1.2):
    t = _t(d)
    x = _sweep_noise(d, 200, 6000, 23) * (t / d) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / d) ** 2) / SR) * (t / d) ** 2 * 0.3
    return _norm(x + tone, 0.6)


def success():
    out = np.zeros(int(0.9 * SR))
    for i, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        t = _t(0.5)
        x = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)) * _env(len(t), 0.004, 0.18)
        i0 = int(i * 0.08 * SR)
        out[i0:i0 + len(x)] += x[:len(out) - i0]
    return _norm(out, 0.5)


def error():
    out = np.zeros(int(0.55 * SR))
    for st in (0, 0.2):
        t = _t(0.18)
        x = np.sign(np.sin(2 * np.pi * 180 * t)) * 0.4 + np.sin(2 * np.pi * 360 * t) * 0.6
        x = _lp(x, 1800) * _env(len(t), 0.004, 0.12)
        i0 = int(st * SR)
        out[i0:i0 + len(x)] += x
    return _norm(out, 0.5)


def sparkle():
    out = np.zeros(int(0.8 * SR))
    rng = np.random.default_rng(29)
    for i in range(9):
        t = _t(0.25)
        f = 2500 + rng.random() * 3500
        x = np.sin(2 * np.pi * f * t) * _env(len(t), 0.002, 0.06)
        i0 = int(rng.random() * 0.5 * SR)
        out[i0:i0 + len(x)] += x * (0.4 + rng.random() * 0.6)
    return _norm(out, 0.4)


LIB = {"whoosh": whoosh, "click": mouse_click, "mouse_click": mouse_click, "soft_pop": soft_pop, "pop": soft_pop,
       "swipe": swipe, "notification": notification, "cash_register": cash_register, "coin": coin,
       "keyboard": keyboard, "camera_shutter": camera_shutter, "bass_hit": bass_hit, "impact": impact,
       "rise": rise, "transition": transition, "success": success, "error": error, "sparkle": sparkle,
       "digital_click": digital_click, "cinematic_hit": cinematic_hit}
NAMES18 = ["whoosh", "mouse_click", "soft_pop", "swipe", "notification", "cash_register", "coin", "keyboard",
           "camera_shutter", "bass_hit", "impact", "rise", "transition", "success", "error", "sparkle",
           "digital_click", "cinematic_hit"]
_CACHE = {}


def sfx(name):
    if name not in _CACHE:
        _CACHE[name] = LIB[name]().astype(np.float32)
    return _CACHE[name]


def sfx_track(events, dur, path):
    """events: [(t, name, vol)] → wav. Звук начинается вместе с анимацией (у rise — заканчивается)."""
    out = np.zeros(int((dur + 2.5) * SR), np.float32)
    for t, name, vol in events:
        if name not in LIB:
            continue
        x = sfx(name)
        i0 = int(t * SR)
        if name == "rise":
            i0 -= len(x)
        elif name == "whoosh":
            i0 -= int(0.25 * SR)
        i0 = max(0, i0)
        L = min(len(x), len(out) - i0)
        if L > 0:
            out[i0:i0 + L] += x[:L] * vol
    write_wav(path, out[:int(dur * SR)])
    return out


# ---------------------------------------------------------------- музыка
CHORDS = {
    "warm": [(57, 60, 64, 67), (53, 57, 60, 64), (48, 52, 55, 59), (55, 59, 62, 66)],     # Am7 Fmaj7 Cmaj7 G
    "bright": [(48, 52, 55, 59), (55, 59, 62, 66), (57, 60, 64, 67), (53, 57, 60, 64)],   # C G Am F
    "calm": [(50, 53, 57, 60), (55, 58, 62, 65), (48, 52, 55, 58), (53, 57, 60, 64)],
    "tech": [(57, 60, 64, 71), (53, 57, 60, 67), (55, 59, 62, 69), (52, 55, 59, 66)],
}


def mtof(m):
    return 440 * 2 ** ((m - 69) / 12)


def music_bed(dur, bpm=104, mood="warm", seed=1):
    """оригинальная подложка: пэд + арпеджио + мягкий бит + бас. Возвращает (сигнал, доли)."""
    n = int((dur + 1) * SR)
    out = np.zeros(n)
    beat = 60 / bpm
    bar = beat * 4
    prog = CHORDS.get(mood, CHORDS["warm"])
    rng = np.random.default_rng(seed)
    nbars = int(dur / bar) + 2
    for b in range(nbars):
        ch = prog[b % len(prog)]
        t0 = b * bar
        i0 = int(t0 * SR)
        L = int(bar * SR)
        t = np.arange(L) / SR
        pad = np.zeros(L)
        for m in ch:
            for det in (-0.07, 0.07):
                f = mtof(m) * 2 ** (det / 12)
                pad += np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
        pad *= np.minimum(1, t / 0.4) * np.minimum(1, (bar - t) / 0.3) * 0.05
        seg = out[i0:i0 + L]
        seg += pad[:len(seg)]
        bass = np.sin(2 * np.pi * mtof(ch[0] - 12) * t) * 0.16 * np.exp(-(t % beat) * 3)
        seg += bass[:len(seg)]
        for k in range(8):                         # арпеджио восьмыми
            m = ch[(k * 3 + b) % 4] + 12
            ts = k * beat / 2
            j0 = int(ts * SR)
            tt = np.arange(int(beat / 2 * SR)) / SR
            pl = np.sin(2 * np.pi * mtof(m) * tt) * np.exp(-tt * 9) * 0.05
            seg[j0:j0 + len(pl)] += pl[:max(0, len(seg) - j0)]
        for k in range(4):                         # бит
            ts = k * beat
            j0 = int(ts * SR)
            if k in (0, 2) or mood in ("bright", "tech"):
                tt = np.arange(int(0.25 * SR)) / SR
                kick = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-tt * 30)) / SR) * np.exp(-tt * 12) * 0.32
                seg[j0:j0 + len(kick)] += kick[:max(0, len(seg) - j0)]
            for hh in (0.0, 0.5):
                j1 = int((ts + hh * beat + beat / 2) * SR)
                tt = np.arange(int(0.04 * SR)) / SR
                hat = rng.standard_normal(len(tt)) * np.exp(-tt * 140) * 0.03
                seg[j1:j1 + len(hat)] += hat[:max(0, len(seg) - j1)]
    out = _lp(out, 7000)
    beats = list(np.arange(0, dur, beat))
    return _norm(out[:int(dur * SR)], 0.6).astype(np.float32), beats


# ---------------------------------------------------------------- голос и микс
def read_audio(path, sr=SR):
    import subprocess
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       stdout=subprocess.PIPE)
    return np.frombuffer(r.stdout, np.float32).copy()


def write_wav(path, x, sr=SR):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def process_voice(src, dst, denoise=True):
    """шумоподавление → обрезка низа → разборчивость (3 кГц) → компрессор → нормализация громкости"""
    chain = ["highpass=f=80"]
    if denoise:
        chain.append("afftdn=nf=-25")
    chain += ["equalizer=f=3000:t=q:w=1.2:g=3", "equalizer=f=250:t=q:w=1.0:g=-2",
              "acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2",
              "loudnorm=I=-16:TP=-1.5:LRA=9"]
    C.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", ",".join(chain), "-ac", "1", "-ar", str(SR), dst])
    return dst


def envelope(x, win=0.05):
    n = int(win * SR)
    pad = len(x) % n
    y = np.abs(np.concatenate([x, np.zeros(n - pad if pad else 0)])).reshape(-1, n)
    rms = np.sqrt((y ** 2).mean(1) + 1e-12)
    return rms


def mix(voice, sfx_sig, music, music_db=-17.0, duck_db=-11.0, sfx_gain=0.5, fade=1.2):
    """дакинг музыки под голос (атака 40 мс, отпускание 350 мс), плавные fade in/out"""
    n = len(voice)
    def fit(x):
        if x is None:
            return np.zeros(n, np.float32)
        if len(x) < n:
            reps = int(math.ceil(n / max(1, len(x))))
            x = np.tile(x, reps)
        return x[:n]
    music = fit(music)
    sfx_sig = fit(sfx_sig)
    win = 0.02
    env = envelope(voice, win)
    act = (20 * np.log10(env + 1e-9) > -38).astype(np.float32)
    g = np.zeros_like(act)
    a_up, a_dn = win / 0.04, win / 0.35
    cur = 0.0
    for i, v in enumerate(act):
        cur += (v - cur) * (a_up if v > cur else a_dn)
        g[i] = cur
    gain_db = music_db + duck_db * g
    gain = 10 ** (np.repeat(gain_db, int(win * SR))[:n] / 20)
    if len(gain) < n:
        gain = np.concatenate([gain, np.full(n - len(gain), gain[-1] if len(gain) else 1)])
    t = np.arange(n) / SR
    fades = np.minimum(1, t / fade) * np.minimum(1, (t[-1] - t) / fade) if n else 1
    m = music * gain * fades
    out = voice + sfx_sig * sfx_gain + m
    peak = np.abs(out).max() or 1
    if peak > 0.98:
        out = out / peak * 0.98
    stats = speech_vs_music(voice, m)
    return out.astype(np.float32), m.astype(np.float32), stats


def speech_vs_music(voice, music_ducked):
    """насколько голос громче музыки во время речи (дБ)"""
    ev, em = envelope(voice, 0.1), envelope(music_ducked, 0.1)
    L = min(len(ev), len(em))
    ev, em = ev[:L], em[:L]
    sp = 20 * np.log10(ev + 1e-9) > -35
    if sp.sum() == 0:
        return {"voice_over_music_db": None}
    d = 20 * np.log10(ev[sp] + 1e-9) - 20 * np.log10(em[sp] + 1e-9)
    return {"voice_over_music_db": round(float(np.median(d)), 1), "min_db": round(float(np.percentile(d, 5)), 1)}
