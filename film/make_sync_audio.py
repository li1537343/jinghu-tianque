"""以用户提供的《一入此阶,回首即劫》为主音轨，按 30s 画面切点叠加卡点转场修饰。
不改动原曲旋律与节奏，仅在切点加低频 impact、短 riser 与金属擦音，音量低于主音轨。
"""
import os
import wave
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = r"D:/系类/一入此阶,回首即劫.m4a"
TMP = os.path.join(ROOT, "audio", "ref_48k.f32")
RAW = os.path.join(ROOT, "audio", "mix_raw.wav")
DUR = 30.0
SR = 48000
N = int(DUR * SR)

# 与 build_story.py / film_win.py 一致的画面切点（对齐 90.9 BPM 小节线与强拍）
CUTS = [2.64, 5.32, 10.60, 15.88, 18.52, 23.802, 26.442]


def load_ref():
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC,
                    "-t", str(DUR), "-ac", "2", "-ar", str(SR),
                    "-f", "f32le", TMP], check=True)
    a = np.fromfile(TMP, dtype=np.float32).reshape(-1, 2).copy()
    if len(a) < N:
        a = np.pad(a, ((0, N - len(a)), (0, 0)))
    a = a[:N]
    # 原曲峰值 >1.0 已有削波，先留出叠加余量
    peak = float(np.max(np.abs(a)))
    a = a * (0.78 / max(peak, 1e-6))
    return a


def add_stereo(buf, t, sig, pan=0.0, gain=1.0):
    i = int(round(t * SR))
    if i >= N:
        return
    seg = sig[: N - i]
    gl = gain * (0.5 - 0.5 * pan)
    gr = gain * (0.5 + 0.5 * pan)
    buf[i : i + len(seg), 0] += seg * gl
    buf[i : i + len(seg), 1] += seg * gr


def impact():
    d = 0.42
    t = np.arange(int(d * SR)) / SR
    freq = 92 * np.exp(-t / 0.085) + 38
    phase = 2 * np.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t / 0.12)
    sub = np.sin(2 * np.pi * 42 * t) * np.exp(-t / 0.20)
    rng = np.random.default_rng(7)
    click = rng.normal(0, 1, len(t)) * np.exp(-t / 0.012)
    return (0.72 * body + 0.55 * sub + 0.22 * click).astype(np.float32)


def riser(dur=0.36):
    t = np.arange(int(dur * SR)) / SR
    rng = np.random.default_rng(13)
    noise = rng.normal(0, 1, len(t))
    # 简易高通（差分）+ 上升包络
    hp = np.diff(noise, prepend=0.0)
    env = (t / dur) ** 2.2
    tone = np.sin(2 * np.pi * np.cumsum(240 + 1600 * (t / dur) ** 2) / SR)
    return (0.35 * hp * env + 0.18 * tone * env).astype(np.float32)


def shimmer():
    d = 0.55
    t = np.arange(int(d * SR)) / SR
    rng = np.random.default_rng(29)
    noise = rng.normal(0, 1, len(t))
    hp = np.diff(noise, prepend=0.0)
    env = np.exp(-t / 0.09)
    return (0.28 * hp * env).astype(np.float32)


def main():
    buf = load_ref()
    imp, ris, shim = impact(), riser(), shimmer()
    for k, ct in enumerate(CUTS):
        add_stereo(buf, ct, imp, pan=0.0, gain=0.19 if k % 2 == 0 else 0.14)
        add_stereo(buf, ct - len(ris) / SR, ris, pan=0.18 if k % 2 else -0.18, gain=0.13)
        add_stereo(buf, ct, shim, pan=-0.22 if k % 2 else 0.22, gain=0.11)
    # 片头 0s 与片尾 29.6s 轻收尾
    add_stereo(buf, 0.0, imp, pan=0.0, gain=0.16)
    fade = int(0.35 * SR)
    buf[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    peak = float(np.max(np.abs(buf)))
    if peak > 0.95:
        buf *= 0.95 / peak
    pcm = (np.clip(buf, -1, 1) * 32767).astype("<i2")
    with wave.open(RAW, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("SYNC_AUDIO_OK", round(DUR, 3), "PEAK", round(float(np.max(np.abs(buf))), 3), "CUTS", len(CUTS))


if __name__ == "__main__":
    main()
