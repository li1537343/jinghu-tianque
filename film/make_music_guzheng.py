"""《镜湖天阙》原创国风配乐 + 稀疏操作音合成（纯本地 numpy，不消耗积分）。
输出 music.wav / sfx.wav 分轨与 mix.wav 混音，随后经 ffmpeg loudnorm 校准响度。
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
    'D3': 146.83, 'E3': 164.81, 'Fs3': 185.00, 'A3': 220.00, 'B3': 246.94,
    'D4': 293.66, 'E4': 329.63, 'Fs4': 369.99, 'A4': 440.00, 'B4': 493.88,
    'D5': 587.33, 'E5': 659.25, 'Fs5': 739.99, 'A5': 880.00, 'B5': 987.77,
    'D6': 1174.66,
}


def add(buf, t0, sig, pan=0.0, gain=1.0):
    i = int(t0 * SR)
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


def guzheng(freq, dur=2.2, bright=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    ph = 2 * np.pi * freq * t
    # 轻微起音滑音（按弦）
    ph += 0.35 * np.exp(-t / 0.045)
    sig = np.zeros(n)
    for h, amp, tau in [(1, 1.0, 1.35), (2, 0.42 * bright, 0.75),
                        (3, 0.20 * bright, 0.48), (4, 0.11 * bright, 0.30),
                        (5, 0.06 * bright, 0.20), (6, 0.03 * bright, 0.14)]:
        sig += amp * np.sin(ph * h) * np.exp(-t / tau)
    # 指甲触弦噪声
    click = rng.normal(0, 1, min(n, int(0.012 * SR)))
    sig[:len(click)] += click * np.linspace(0.16, 0, len(click))
    env = np.minimum(1.0, t / 0.004)
    return sig * env * 0.22


def dizi(freq, dur=1.8, vib=5.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    # 颤音渐入
    depth = 0.004 * np.minimum(1.0, t / 0.35)
    ph = 2 * np.pi * freq * t + 2 * np.pi * freq * depth * np.sin(2 * np.pi * vib * t) / vib
    tone = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
    # 气声：高频噪声轻混
    air = rng.normal(0, 1, n)
    air = air - np.convolve(air, np.ones(64) / 64, mode='same')
    env = np.minimum(1.0, t / 0.11) * np.minimum(1.0, np.maximum(0.0, (dur - t) / 0.22))
    return (tone * 0.92 + air * 0.035) * env * 0.16


def tanggu(dur=0.55):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 48 + 62 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / 0.17)
    hit = rng.normal(0, 1, n) * np.exp(-t / 0.014)
    return (body * 0.9 + hit * 0.25) * 0.42


def bell(freq=220.0, dur=3.6):
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for k, amp, tau in [(1.0, 1.0, 2.2), (2.76, 0.42, 1.4),
                        (5.40, 0.18, 0.85), (8.93, 0.07, 0.45)]:
        sig += amp * np.sin(2 * np.pi * freq * k * t) * np.exp(-t / tau)
    return sig * 0.085


def wood_click(dur=0.12):
    n = int(SR * dur)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * 310 * t) * np.exp(-t / 0.018)
    snap = rng.normal(0, 1, n) * np.exp(-t / 0.006)
    return (body * 0.6 + snap * 0.35) * 0.14


# ---------- 氛围层：山风与镜湖水雾 ----------
raw = rng.normal(0, 1, N)
b, a = 0.0025, 1.0 - 0.0025
pad = np.zeros(N)
acc = 0.0
for i in range(N):
    acc = a * acc + b * raw[i]
    pad[i] = acc
pad /= max(1e-6, np.std(pad))
t = np.arange(N) / SR
lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.085 * t)
pad = pad * lfo * 0.035
music[:, 0] += pad
music[:, 1] += np.roll(pad, 1700) * 0.95

# 低频持续音（D2 + A2 空灵垫底）
drone = (np.sin(2 * np.pi * 73.42 * t) * 0.030 +
         np.sin(2 * np.pi * 110.0 * t) * 0.018) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.06 * t))
fade = np.minimum(1.0, t / 1.2) * np.minimum(1.0, np.maximum(0.0, (DUR - t) / 2.0))
music[:, 0] += drone * fade
music[:, 1] += drone * fade

# ---------- 古筝琶音（五声音阶，随段落推进） ----------
seq = [
    'D3', 'A3', 'D4', 'E4', 'Fs4', 'A4', 'D5', 'A4', 'Fs4', 'E4', 'D4', 'A3',
    'E3', 'B3', 'E4', 'Fs4', 'A4', 'B4', 'D5', 'B4', 'A4', 'Fs4', 'E4', 'B3',
    'D3', 'A3', 'Fs4', 'A4', 'D5', 'E5', 'Fs5', 'E5', 'D5', 'A4', 'Fs4', 'D4',
    'A3', 'D4', 'E4', 'A4', 'B4', 'D5', 'E5', 'D5', 'B4', 'A4', 'Fs4', 'E4',
    'D4', 'A4', 'D5', 'Fs5', 'A5', 'Fs5', 'D5', 'A4', 'Fs4', 'D4', 'A3', 'D3',
]
seq = seq + seq[:30]
step = 0.42
for k, name in enumerate(seq):
    st = 0.35 + k * step
    if st > DUR - 2.0:
        break
    pan = -0.45 if k % 2 == 0 else 0.45
    g = 0.85 + 0.15 * np.sin(k * 0.5)
    add(music, st, guzheng(P[name], 1.9), pan=pan, gain=g)

# ---------- 竹笛主旋律 ----------
melody = [
    (2.4, 'A4', 1.6), (4.2, 'B4', 0.8), (5.1, 'D5', 2.2), (7.6, 'E5', 1.1),
    (8.9, 'D5', 1.9), (11.4, 'B4', 1.3), (13.0, 'A4', 2.3),
    (15.6, 'Fs4', 1.1), (16.9, 'A4', 1.5), (18.6, 'B4', 1.2), (20.0, 'D5', 2.4),
    (22.8, 'E5', 1.0), (24.0, 'Fs5', 1.6), (25.9, 'E5', 1.1), (27.2, 'D5', 2.4),
    (29.8, 'A4', 1.4), (31.4, 'D5', 3.0),
]
for st, name, d in melody:
    add(music, st, dizi(P[name], d), pan=0.18, gain=1.0)

# ---------- 堂鼓与钟磬（段落重拍） ----------
for st, g in [(2.35, 1.0), (6.35, 0.7), (9.35, 0.85), (11.35, 0.65),
              (14.35, 0.9), (18.35, 0.8), (22.35, 0.95), (26.35, 0.7),
              (30.35, 0.85)]:
    add(music, st, tanggu(), pan=0.0, gain=g)
for st, f, g in [(0.15, 146.83, 1.0), (9.35, 220.0, 0.8),
                 (18.35, 293.66, 0.75), (26.35, 146.83, 0.9),
                 (31.40, 220.0, 0.8)]:
    add(music, st, bell(f, 3.8), pan=-0.12, gain=g)

# ---------- 稀疏操作音（预演光标点缀，独立于配乐） ----------
for st, pan in [(2.55, -0.5), (3.85, 0.4), (6.55, -0.3), (9.55, 0.5),
                (11.55, -0.4), (14.55, 0.35), (18.55, -0.45), (22.55, 0.4),
                (26.55, -0.2)]:
    add(sfx, st, wood_click(), pan=pan, gain=0.85)
for st in (6.55, 14.55, 22.55):
    add(sfx, st, bell(587.33, 1.2), pan=0.25, gain=0.35)

# ---------- 简易空间混响（多抽头） ----------
def reverb(buf, wet=0.22):
    out = buf.copy()
    for delay, amp in [(0.031, 0.55), (0.047, 0.45), (0.073, 0.36),
                       (0.113, 0.28), (0.167, 0.20), (0.241, 0.14)]:
        d = int(delay * SR)
        out[d:, 0] += buf[:-d, 1] * amp * wet
        out[d:, 1] += buf[:-d, 0] * amp * wet
    return out

music = reverb(music, 0.25)
sfx = reverb(sfx, 0.16)
mix = music + sfx
# 头尾淡入淡出
mix[:int(0.25 * SR)] *= np.linspace(0, 1, int(0.25 * SR))[:, None]
mix[-int(1.6 * SR):] *= np.linspace(1, 0, int(1.6 * SR))[:, None]
# 峰值归一到 -2 dBFS
peak = np.max(np.abs(mix))
if peak > 0:
    scale = (10 ** (-2.0 / 20)) / peak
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
