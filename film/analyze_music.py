import numpy as np, json, sys, subprocess, os
SRC = sys.argv[1] if len(sys.argv) > 1 else r'D:/系类/一入此阶,回首即劫.m4a'
OUT = sys.argv[2] if len(sys.argv) > 2 else r'E:/hy3d/镜湖天阙/film/audio/beat_analysis.json'
TMP = r'E:/hy3d/镜湖天阙/film/audio/_analysis.f32'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', SRC, '-t', '30.0',
                '-ac', '1', '-ar', '22050', '-f', 'f32le', TMP], check=True)
x = np.fromfile(TMP, dtype=np.float32)
sr = 22050; hop = 441  # 20ms
n = len(x) // hop
fr = x[:n*hop].reshape(n, hop)
t = np.arange(n) * 0.02
spec = np.abs(np.fft.rfft(fr * np.hanning(hop), axis=1))
freqs = np.fft.rfftfreq(hop, 1/sr)
# 谱通量（低频 + 全频）
def flux(mask):
    s = np.log1p(spec[:, mask] * 12)
    d = np.maximum(0, np.diff(s, axis=0, prepend=s[:1]))
    return d.sum(axis=1)
lo = flux(freqs < 200)
full = flux(freqs < 6000)
o = lo / (lo.mean() + 1e-9) + 0.5 * full / (full.mean() + 1e-9)
rms = np.sqrt(np.mean(fr*fr, axis=1))
# 自相关估 BPM（60-180）
oo = o - o.mean()
ac = np.correlate(oo, oo, 'full')[len(oo)-1:]
best = None
for bpm in np.arange(70, 181, 0.1):
    lag = 60.0 / bpm / 0.02
    i0, i1 = int(lag), int(lag) + 1
    if i1 >= len(ac): continue
    a = ac[i0] * (i1 - lag) + ac[i1] * (lag - i0)
    if best is None or a > best[0]: best = (a, bpm, lag)
score, bpm, lag = best
print('BPM', round(bpm, 2), 'BEAT_SEC', round(60/bpm, 4))
# 相位：寻找使 beat 网格 onset 总和最大的相位
period = 60.0/bpm
phases = np.linspace(0, period, 100, endpoint=False)
best_ph = max(phases, key=lambda p: sum(o[min(n-1, int(tt/0.02))] for tt in np.arange(p, t[-1], period)))
beats = np.arange(best_ph, t[-1], period)
print('PHASE', round(best_ph, 3), 'BEATS', len(beats))
# 每拍能量与最强拍
b_energy = []
for k, bt in enumerate(beats):
    i = int(bt/0.02)
    b_energy.append(dict(beat=k, t=round(float(bt),3), onset=round(float(o[i]),3),
                         rms=round(float(rms[i:i+25].mean()),3),
                         low=round(float(rms[i:i+10].mean()),3)))
strong = [b for b in b_energy if b['onset'] > np.percentile([z['onset'] for z in b_energy], 78)]
print('STRONG_BEATS', len(strong))
print([b['t'] for b in strong])
# 每 4 拍小节线
bars = [b for b in b_energy if b['beat'] % 4 == 0]
print('BARS', [b['t'] for b in bars])
# 高频/低频时间包络，找出情绪与鼓点重音
env = [dict(t=round(float(t[i]), 2),
            rms=round(float(rms[i]), 4),
            low=round(float(lo[i]), 2),
            full=round(float(full[i]), 2))
       for i in range(0, n, 25)]
peaks = sorted(env, key=lambda z: z['full'], reverse=True)[:18]
print('PEAK_MOMENTS', [(p['t'], p['full']) for p in sorted(peaks, key=lambda z: z['t'])])
json.dump(dict(src=SRC, bpm=bpm, period=period, phase=best_ph, beats=b_energy, bars=bars, env=env),
          open(OUT,'w',encoding='utf-8'), indent=1)
print('WROTE', OUT)
