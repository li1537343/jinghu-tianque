"""《镜湖天阙》燃炸卡点国风电子配乐 + 稀疏操作音（纯本地 numpy，不消耗积分）。
150 BPM（0.4s/拍），重拍精确对齐分镜切点：
  0.0 片头标语砸入 / 2.4 白模起形 / 4.4 逐件落位 / 7.9 材质回灌 /
  10.4 灯光起雾 / 12.4 三维巡览 / 18.4 拆件对照 / 22.4 白模↔成品 / 26.4 片尾
输出 music.wav / sfx.wav 分轨与 mix_raw.wav，随后用 ffmpeg loudnorm 校准。
"""
import numpy as np
import wave
import os

SR = 48000
DUR = 36.0
N = int(SR * DUR)
ROOT = os.path.dirname(os.path.abspath(__file__))
AUD = os.path.join(ROOT, "audio")
os.makedirs(AUD, exist_ok=True)

rng = np.random.default_rng(20261229)
music = np.zeros((N, 2), dtype=np.float64)
sfx = np.zeros((N, 2), dtype=np.float64)

P = {
    'D2': 73.42, 'E2': 82.41, 'Fs2': 92.50, 'A2': 110.00, 'B2': 123.47,
    'D3': 146.83, 'E3': 164.81, 'Fs3': 185.00, 'A3': 220.00, 'B3': 246.94,
    'D4': 293.66, 'E4': 329.63, 'Fs4': 369.99, 'A4': 440.00, 'B4': 493.88,
    'D5': 587.33, 'E5': 659.25, 'Fs5': 739.99, 'A5': 880.00, 'B5': 987.77,
    'D6': 1174.66,
}


def add(buf, t0, sig, pan=0.0, gain=1.0):
    i = int(round(t0 * SR))
    if i >= N:
        return
    j = min(N, i + len(sig))
    if j <= i:
        return
    seg = sig[:j - i] * gain
    gl = np.sqrt(0.5 * (1.0 - pan))
    gr = np.sqrt(0.5 * (1.0 + pan))
    buf[i:j, 0] += seg * gl
    buf[i:j, 1] += seg * gr


def softclip(x, k=1.8):
    return np.tanh(x * k) / np.tanh(k)


# ---------- 打击乐 ----------
def kick(dur=0.42, punch=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 44 + 150 * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.14)
    click = rng.normal(0, 1, n) * np.exp(-t / 0.0035)
    return softclip(body * 1.25 + click * 0.16, 1.5) * 0.62 * punch


def sub808(freq=73.42, dur=0.9):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = freq * (1 + 1.05 * np.exp(-t / 0.035))
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    env = np.minimum(1.0, t / 0.006) * np.exp(-t / 0.42)
    return softclip(sig * env, 1.4) * 0.34


def snare(dur=0.30):
    n = int(SR * dur)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (178 + 40 * np.exp(-t / 0.018)) * t) * np.exp(-t / 0.06)
    noise = rng.normal(0, 1, n)
    # 高通近似：一阶差分
    hp = np.diff(noise, prepend=0.0)
    crack = hp * (np.exp(-t / 0.045) + 0.35 * np.exp(-t / 0.13))
    return (body * 0.45 + crack * 0.34) * 0.52


def hat(dur=0.075, open_hat=False):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    hp = np.diff(noise, prepend=0.0)
    hp = np.diff(hp, prepend=0.0)
    env = np.exp(-t / (0.11 if open_hat else 0.018))
    return hp * env * (0.13 if open_hat else 0.10)


def tanggu(dur=0.75, heavy=True):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 42 + 95 * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.26)
    hit = rng.normal(0, 1, n) * np.exp(-t / 0.012)
    return softclip(body * (1.1 if heavy else 0.8) + hit * 0.22, 1.6) * 0.55


def crash(dur=1.9):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    hp = np.diff(noise, prepend=0.0)
    env = np.minimum(1.0, t / 0.003) * np.exp(-t / 0.55)
    shimmer = 0.24 * np.sin(2 * np.pi * 5232 * t) * np.exp(-t / 0.9)
    return (hp * 0.26 + shimmer) * env * 0.45


def riser(dur=0.85):
    n = int(SR * dur)
    t = np.arange(n) / SR
    u = t / dur
    noise = rng.normal(0, 1, n)
    # 逐步收窄的滑动噪声 + 上升正弦扫频
    f = 180 * (2 ** (4.3 * u))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = (np.sin(ph) + 0.35 * np.sin(2 * ph)) * 0.18
    env = (u ** 1.7) * np.minimum(1.0, (dur - t) / 0.02)
    return (noise * 0.16 * (u ** 1.2) + tone) * env * 0.55


def impact(dur=2.4):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 34 + 110 * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f) / SR
    boom = np.sin(ph) * np.exp(-t / 0.62)
    metal = sum(np.sin(2 * np.pi * ff * t) * np.exp(-t / 0.9)
                for ff in (466.16, 698.46, 932.33, 1396.91)) * 0.07
    hit = rng.normal(0, 1, n) * np.exp(-t / 0.016)
    return softclip(boom * 1.1 + metal + hit * 0.28, 1.5) * 0.65


# ---------- 国风旋律层 ----------
def guzheng(freq, dur=0.85, bright=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    ph = 2 * np.pi * freq * t + 0.30 * np.exp(-t / 0.04)
    sig = np.zeros(n)
    for h, amp, tau in [(1, 1.0, 0.52), (2, 0.45 * bright, 0.30),
                        (3, 0.22 * bright, 0.18), (4, 0.12 * bright, 0.11),
                        (5, 0.07 * bright, 0.07), (6, 0.04 * bright, 0.05)]:
        sig += amp * np.sin(ph * h) * np.exp(-t / tau)
    click = rng.normal(0, 1, min(n, int(0.009 * SR)))
    sig[:len(click)] += click * np.linspace(0.22, 0, len(click))
    return sig * np.minimum(1.0, t / 0.003) * 0.25


def lead_saw(freq, dur=0.38, detune=0.006):
    """燃炸合成器主音：失谐锯齿 + 龟甲包络。"""
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for d in (-detune, 0.0, detune):
        f = freq * (1 + d)
        ph = 2 * np.pi * f * t
        # 带限近似锯齿（前 7 次谐波）
        for h in range(1, 8):
            sig += (1.0 / h) * np.sin(ph * h) / 3.0
    env = np.minimum(1.0, t / 0.005) * np.exp(-t / (dur * 0.62))
    return softclip(sig * env, 1.35) * 0.30


def bell(freq=220.0, dur=3.6):
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for k, amp, tau in [(1.0, 1.0, 2.2), (2.76, 0.42, 1.4),
                        (5.40, 0.18, 0.85), (8.93, 0.07, 0.45)]:
        sig += amp * np.sin(2 * np.pi * freq * k * t) * np.exp(-t / tau)
    return sig * 0.11


def wood_click(dur=0.10):
    n = int(SR * dur)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 420 * t) * np.exp(-t / 0.014)
    snap = rng.normal(0, 1, n) * np.exp(-t / 0.005)
    return (body * 0.55 + snap * 0.38) * 0.16


# ---------- 卡点时间表（与分镜切点一致） ----------
BEAT = 0.4  # 150 BPM
CUTS = [0.0, 2.4, 4.4, 7.9, 10.4, 12.4, 18.4, 22.4, 26.4, 34.4]

# 片头 0.0 标语砸入
add(music, 0.0, impact(2.0), gain=0.95)
add(music, 0.0, crash(1.6), pan=0.18, gain=0.55)
add(music, 0.0, tanggu(0.9), gain=0.85)
add(music, 0.0, bell(146.83, 3.4), pan=-0.15, gain=0.8)

# 片头后半段爬升
add(music, 1.55, riser(0.85), pan=-0.2, gain=0.7)
add(music, 1.85, riser(0.55), pan=0.2, gain=0.65)

# 每个段落切点的重拍 impact + 堂鼓
for idx, st in enumerate(CUTS[1:]):
    add(music, st - 0.75, riser(0.75), pan=-0.15 if idx % 2 else 0.15, gain=0.75)
    add(music, st, kick(0.5, 1.25), gain=1.0)
    add(music, st, impact(1.9), gain=0.95 if st in (2.4, 12.4, 22.4) else 0.65)
    add(music, st, tanggu(0.7), gain=0.9 if st in (2.4, 12.4, 22.4) else 0.55)
    add(music, st, crash(1.5), pan=0.22 if idx % 2 else -0.22,
        gain=0.55 if st in (2.4, 12.4, 22.4, 26.4) else 0.32)

# ---------- 节奏骨架：四拍重鼓 + 切分军鼓 + 16 分踩镲 ----------
# 片头 0-2.4 只有渐强节拍，2.4 起全面进入
kick_times = []
for k in range(int(DUR / BEAT)):
    bt = k * BEAT
    if bt < 2.4:
        if bt in (0.0, 0.8, 1.6, 2.0):
            add(music, bt, kick(0.36, 0.75), gain=0.65)
        continue
    # 主拍四拍落地 + 切分推进
    add(music, bt, kick(0.42, 1.0), gain=0.92)
    if k % 4 in (0, 2):
        add(music, bt + 0.2, kick(0.30, 0.65), gain=0.45)
    if k % 4 in (1, 3):
        add(music, bt, snare(), gain=0.78)
    # 16 分 hi-hat
    for s in range(4):
        ht = bt + s * 0.1
        g = 0.9 if s == 0 else (0.55 if s == 2 else 0.35)
        add(music, ht, hat(open_hat=(s == 2 and k % 4 == 3)),
            pan=(-0.22 if s % 2 == 0 else 0.22), gain=g)
    kick_times.append(bt)

# 808 低音：按段落换根音，跟随五声音阶节拍
bass_prog = [
    (2.4, 4.4, 'D2'), (4.4, 7.9, 'D2'), (7.9, 10.4, 'B2'),
    (10.4, 12.4, 'A2'), (12.4, 18.4, 'D2'), (18.4, 22.4, 'E2'),
    (22.4, 26.4, 'Fs2'), (26.4, 31.0, 'D2'),
]
for a, b, root in bass_prog:
    f = P[root]
    t = a
    while t < b - 0.05:
        add(music, t, sub808(f, 0.62), gain=0.88)
        # 五度/八度跳进点缀
        if abs((t - a) % 1.6) < 0.01 and t + 0.6 < b:
            add(music, t + 0.6, sub808(f * 1.5, 0.5), gain=0.45)
        t += BEAT

# ---------- 古筝快拨（16 分连弹，国风燃点） ----------
arp_scale = ['D4', 'E4', 'Fs4', 'A4', 'B4', 'D5', 'E5', 'Fs5', 'A5']
step = 0.2
k = 0
t = 2.4
while t < 31.0:
    name = arp_scale[k % len(arp_scale)]
    # 段落切换处换音区
    if any(abs(t - c) < 0.01 for c in CUTS):
        name = 'D5' if k % 2 == 0 else 'A5'
    add(music, t, guzheng(P[name], 0.65),
        pan=-0.55 if k % 2 == 0 else 0.55,
        gain=0.62 if t < 12.4 else 0.78)
    t += step
    k += 1

# ---------- 合成器主音 + 竹笛式高音引线（卡点旋律） ----------
melody = [
    (2.4, 'D5', 0.6), (3.2, 'A4', 0.4), (3.6, 'B4', 0.4),
    (4.4, 'D5', 0.4), (4.8, 'E5', 0.4), (5.2, 'Fs5', 0.8), (6.4, 'E5', 0.4), (6.8, 'D5', 0.8),
    (7.9, 'B4', 0.4), (8.3, 'D5', 0.4), (8.7, 'E5', 0.8), (9.9, 'Fs5', 0.5),
    (10.4, 'A4', 0.4), (10.8, 'B4', 0.4), (11.2, 'D5', 0.4), (11.6, 'E5', 0.8),
    (12.4, 'D5', 0.8), (13.2, 'Fs5', 0.4), (13.6, 'A5', 0.8), (14.8, 'Fs5', 0.4),
    (15.2, 'E5', 0.4), (15.6, 'D5', 0.8), (16.8, 'A4', 0.4), (17.2, 'D5', 1.2),
    (18.4, 'E5', 0.8), (19.2, 'Fs5', 0.4), (19.6, 'E5', 0.4), (20.0, 'D5', 1.2),
    (22.4, 'Fs5', 0.4), (22.8, 'A5', 0.8), (23.6, 'Fs5', 0.4), (24.0, 'E5', 0.4),
    (24.4, 'D5', 1.2), (25.6, 'E5', 0.8),
    (26.4, 'D5', 1.2), (27.6, 'A4', 0.8), (28.4, 'D5', 1.6),
    (30.4, 'D5', 2.4),
]
for st, name, d in melody:
    add(music, st, lead_saw(P[name], d), pan=0.12, gain=0.85)
    if d >= 0.8:
        add(music, st + 0.01, guzheng(P[name], min(1.6, d + 0.5)), pan=-0.28, gain=0.45)

# 钟磬长余韵点缀
for st, f, g in [(0.0, 146.83, 0.8), (7.9, 220.0, 0.55),
                 (12.4, 293.66, 0.7), (22.4, 369.99, 0.6), (26.4, 146.83, 0.75)]:
    add(music, st, bell(f, 3.6), pan=-0.18, gain=g)

# ---------- 稀疏操作音（预演光标点缀，独立于配乐） ----------
for st, pan in [(2.55, -0.5), (3.85, 0.4), (6.55, -0.3), (9.55, 0.5),
                (11.55, -0.4), (14.55, 0.35), (18.55, -0.45), (22.55, 0.4),
                (26.55, -0.2)]:
    add(sfx, st, wood_click(), pan=pan, gain=0.7)

# ---------- 侧链泵感（kick 时压低音乐 55%，迅速回弹） ----------
duck = np.ones(N)
for bt in kick_times:
    i = int(bt * SR)
    L = int(0.22 * SR)
    j = min(N, i + L)
    if j > i:
        u = np.arange(j - i) / SR
        duck[i:j] = np.minimum(duck[i:j], 1.0 - 0.55 * np.exp(-u / 0.055))
music *= duck[:, None]


def reverb(buf, wet=0.16):
    out = buf.copy()
    for delay, amp in [(0.031, 0.50), (0.047, 0.42), (0.073, 0.32),
                       (0.113, 0.24), (0.167, 0.17), (0.241, 0.11)]:
        d = int(delay * SR)
        out[d:, 0] += buf[:-d, 1] * amp * wet
        out[d:, 1] += buf[:-d, 0] * amp * wet
    return out


music = softclip(reverb(music, 0.14), 1.25)
sfx = reverb(sfx, 0.12)
mix = softclip(music + sfx, 1.1)
mix[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))[:, None]
mix[-int(1.6 * SR):] *= np.linspace(1, 0, int(1.6 * SR))[:, None]

peak = np.max(np.abs(mix))
if peak > 0:
    scale = (10 ** (-1.8 / 20)) / peak
    music *= scale
    sfx *= scale
    mix *= scale


def write_wav(path, arr):
    pcm = np.clip(arr, -1, 1)
    pcm = (pcm * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


write_wav(os.path.join(AUD, 'music.wav'), music)
write_wav(os.path.join(AUD, 'sfx.wav'), sfx)
write_wav(os.path.join(AUD, 'mix_raw.wav'), mix)
print('MUSIC_WRITTEN', DUR, 'sec', 'PEAK_DBFS', round(20 * np.log10(max(1e-9, np.max(np.abs(mix)))), 2))
