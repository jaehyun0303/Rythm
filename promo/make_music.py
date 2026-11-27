#!/usr/bin/env python3
"""광고용 오리지널 배경음악 합성 (NumPy 만 사용). 120 BPM, 32초.
영상에서 노트가 맞는 시각(hits.json)에 맞춰 효과음을 넣는다.
사용법: python3 make_music.py hits.json out.wav
"""
import json, sys, wave
import numpy as np

SR = 44100
BPM = 120
B = 60 / BPM
DUR = 32.0
N = int((DUR + 1.5) * SR)
rng = np.random.default_rng(7)
L = np.zeros(N, np.float32)
R = np.zeros(N, np.float32)
# 그룹 버스: 리버브/사이드체인을 따로 적용하려고 분리
bus = {k: [np.zeros(N, np.float32), np.zeros(N, np.float32)] for k in ('drums', 'bass', 'music', 'fx', 'tick')}


def fftconv(x, k):
    n = len(x) + len(k) - 1
    m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(k, m), m)[:len(x)]


def lp(x, fc):
    a = 1 - np.exp(-2 * np.pi * fc / SR)
    m = int(min(8192, max(16, 7 / a)))
    k = a * (1 - a) ** np.arange(m)
    return fftconv(x, k)


def hp(x, fc):
    return x - lp(x, fc)


def put(name, sig, t0, g=1.0, pan=0.0):
    i = int(t0 * SR)
    if i < 0 or i >= N:
        return
    j = min(N, i + len(sig))
    s = (sig[:j - i] * g).astype(np.float32)
    a = (pan + 1) * np.pi / 4
    bus[name][0][i:j] += s * np.cos(a)
    bus[name][1][i:j] += s * np.sin(a)


def tt(d):
    return np.arange(int(d * SR)) / SR


# ------------------------------ 악기 ------------------------------
def kick(big=False):
    t = tt(0.5 if big else 0.34)
    f = 44 + 120 * np.exp(-t * 30)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (5.0 if big else 8.5))
    y += 0.35 * rng.standard_normal(len(t)) * np.exp(-t * 160)
    return y * 0.95


def clap():
    t = tt(0.28)
    n = rng.standard_normal(len(t))
    y = np.zeros(len(t))
    for d in (0, 0.012, 0.025):
        i = int(d * SR)
        y[i:] += (n[:len(t) - i]) * np.exp(-(t[:len(t) - i]) * 40) * 0.6
    y = hp(y, 900) * 0.9 + 0.3 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    return y * 0.55


def snare():
    t = tt(0.25)
    y = hp(rng.standard_normal(len(t)), 1200) * np.exp(-t * 22) + 0.5 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 30)
    return y * 0.5


def hat(open_=False):
    t = tt(0.3 if open_ else 0.07)
    return hp(rng.standard_normal(len(t)), 7000) * np.exp(-t * (14 if open_ else 70)) * 0.35


def saw(f, t, det=0.0):
    ph = (f * (1 + det) * t) % 1.0
    return 2 * ph - 1


def bass_note(f, d, drive=1.0):
    t = tt(d)
    y = saw(f, t) * 0.7 + np.sin(2 * np.pi * f * t) * 0.8
    y = lp(y, 380 + 500 * drive)
    env = np.minimum(1, t / 0.004) * np.exp(-t * 3.5) * np.minimum(1, (d - t) / 0.02)
    return np.tanh(y * 1.6 * env) * 0.8


def pluck(f, d=0.28):
    t = tt(d)
    y = saw(f, t) * 0.6 + saw(f, t, 0.006) * 0.5 + np.sign(np.sin(2 * np.pi * f * t)) * 0.2
    y = lp(y, 2600)
    return y * np.exp(-t * 11) * 0.5


def lead_note(f, d):
    t = tt(d)
    y = (saw(f, t) + saw(f, t, 0.008) + saw(f, t, -0.008)) / 3
    y = lp(y, 3800)
    env = np.minimum(1, t / 0.008) * np.exp(-t * 2.2) * np.minimum(1, (d - t) / 0.05)
    return y * env * 0.5


def pad_chord(freqs, d):
    t = tt(d)
    y = np.zeros(len(t))
    for f in freqs:
        for det in (-0.004, 0, 0.004):
            y += saw(f, t, det)
    y = lp(y / (len(freqs) * 3), 1400)
    env = np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.8)
    return y * env * 0.55


def riser(d, f0=300, f1=6000):
    t = tt(d)
    n = rng.standard_normal(len(t))
    y = hp(n, 1200)
    # 위로 갈수록 커지는 노이즈 + 올라가는 톤
    f = f0 * (f1 / f0) ** (t / d)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    env = (t / d) ** 2.2
    return (y * 0.5 + tone) * env * 0.7


def whoosh(d=0.6):
    t = tt(d)
    n = hp(lp(rng.standard_normal(len(t)), 5000), 400)
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return n * env * 0.7


def impact(d=1.6):
    t = tt(d)
    y = np.sin(2 * np.pi * 48 * t * (1 + 0.5 * np.exp(-t * 6))) * np.exp(-t * 2.6)
    y += lp(rng.standard_normal(len(t)), 900) * np.exp(-t * 6) * 0.6
    y += hp(rng.standard_normal(len(t)), 4000) * np.exp(-t * 9) * 0.35
    return y * 0.9


def crash(d=1.4):
    t = tt(d)
    return hp(rng.standard_normal(len(t)), 5000) * np.exp(-t * 3.2) * 0.4


def tick_snd(f=1800):
    t = tt(0.06)
    return (np.sin(2 * np.pi * f * t) * 0.6 + np.sin(2 * np.pi * f * 2.01 * t) * 0.25) * np.exp(-t * 60) * 0.35


# ------------------------------ 악보 ------------------------------
ROOT = [55.0, 43.65, 65.41, 49.0]                      # A1 F1 C2 G1
CHORD = [[220, 261.63, 329.63, 440], [174.61, 220, 261.63, 349.23], [261.63, 329.63, 392, 523.25], [196, 246.94, 293.66, 392]]
ARP = [0, 1, 2, 3, 2, 1, 3, 2]
LEADN = [[659.25, 523.25, 440, 523.25], [698.46, 523.25, 440, 349.23], [783.99, 659.25, 523.25, 659.25], [587.33, 493.88, 392, 493.88]]


def bar_of(t):
    return int(t // (4 * B))


def chord_idx(t):
    return bar_of(t) % 4


kick_times = []


def K(t, big=False, g=1.0):
    put('drums', kick(big), t, g)
    kick_times.append(t)


# ---- 인트로 (0~2초): 로고 글자 등장 펄스 + 라이저 ----
put('fx', riser(2.0, 200, 5000), 0.0, 0.9)
for i, t in enumerate([0.25, 0.57, 0.89, 1.21, 1.53]):
    put('drums', kick(), t, 0.5 + 0.08 * i)
    put('music', pluck(440 * (1.25 if i % 2 else 1), 0.2), t, 0.5, -0.3 + 0.15 * i)
for t in (1.75, 1.8125, 1.875, 1.9375):
    put('drums', snare(), t, 0.4)
put('fx', impact(), 2.0, 1.0)
put('fx', whoosh(0.7), 1.5, 0.7)
put('fx', crash(), 2.0, 0.6)

# ---- 메인 구성 ----
for bar in range(1, 16):
    t0 = bar * 4 * B
    ci = bar % 4
    sec = 'a' if bar < 3 else 'b' if bar < 5 else 'c' if bar < 8 else 'd' if bar < 10 else 'e' if bar < 12 else 'f' if bar < 14 else 'g'
    for beat in range(4):
        t = t0 + beat * B
        # 킥
        if sec in ('a', 'b', 'c', 'd', 'e', 'f'):
            if not (bar == 13 and beat == 3):             # 랭크 슬램 직전 공백
                K(t, g=1.0 if sec != 'e' else 0.8)
        elif sec == 'g' and beat == 0 and bar == 14:
            K(t, big=True, g=1.0)
        elif sec == 'g' and bar == 15 and beat in (0, 2):
            K(t, g=0.9 if beat == 0 else 0.5)
        # 하이햇 (8분 / 후반 16분)
        for sub in range(2):
            ts = t + sub * B / 2
            if sec in ('a', 'b', 'c', 'e'):
                if sub == 1:
                    put('drums', hat(open_=True), ts, 0.55 if sec != 'a' else 0.45, 0.2)
                if sec in ('b', 'c') and sub == 0:
                    put('drums', hat(), ts, 0.3, -0.2)
            if sec in ('d', 'f'):
                for q in range(2):
                    put('drums', hat(open_=(q == 1 and sub == 1)), ts + q * B / 4, 0.4 if q == 0 else 0.3, 0.25 * (1 if q else -1))
        # 클랩 / 스네어 (2, 4박)
        if sec in ('b', 'c', 'd', 'f') and beat in (1, 3):
            put('drums', clap(), t, 0.85)
        # 베이스 (8분 / d 구간은 16분)
        steps = 4 if sec in ('d', 'f') else 2
        for q in range(steps):
            tb = t + q * B / steps
            f = ROOT[ci] * (2 if (q == steps - 1 and beat % 2) else 1)
            drive = 1.0 if sec in ('d', 'f') else 0.5
            if sec in ('a', 'b', 'c', 'd', 'e', 'f'):
                put('bass', bass_note(f, B / steps * 0.95, drive), tb, 0.7 if sec != 'e' else 0.55)
        # 아르페지오 (b 이후)
        if sec in ('b', 'c', 'e', 'f', 'g'):
            n = 4 if sec in ('e', 'f', 'g') else 2
            for q in range(n):
                idx = ARP[(beat * n + q) % 8]
                put('music', pluck(CHORD[ci][idx] * (2 if sec in ('f', 'g') else 1), 0.22), t + q * B / n, 0.55 if sec != 'g' else 0.7, -0.4 + 0.8 * ((beat + q) % 2))
        # 리드 (f 구간)
        if sec == 'f' and beat % 2 == 0:
            put('music', lead_note(LEADN[ci][beat], B * 1.9), t, 0.75)
    # 패드
    if sec in ('a', 'b', 'c', 'e', 'f', 'g'):
        put('music', pad_chord(CHORD[ci], 4 * B + 0.4), t0, 0.5 if sec != 'g' else 0.8)
    # 구간 전환 효과
    if bar in (3, 5, 8, 10, 12, 14):
        put('fx', whoosh(0.8), t0 - 0.5, 0.8)
        put('fx', impact(), t0, 0.8 if bar != 14 else 1.0)
        put('fx', crash(), t0, 0.5)

# ---- 장면별 포인트 효과 ----
for t in (6.0 + i * B for i in range(8)):                   # 몽타주: 박마다 셔터음
    put('fx', hp(rng.standard_normal(int(0.05 * SR)), 2500) * np.exp(-tt(0.05) * 70) * 0.5, t, 0.8)
for t in (10.8, 11.6, 12.8, 14.0, 15.2):                    # 노트 종류 소개 전환
    put('fx', whoosh(0.4), t - 0.15, 0.55)
    put('fx', hp(rng.standard_normal(int(0.04 * SR)), 3000) * np.exp(-tt(0.04) * 60), t, 0.6)
put('fx', riser(2.0, 300, 7000), 14.0, 0.8)                 # 14~16 빌드업
for i in range(16):                                         # 15~16 스네어 롤
    put('drums', snare(), 14.0 + i * 0.125, 0.15 + 0.04 * i)
put('fx', riser(1.0, 400, 5000), 22.5, 0.7)
put('fx', impact(), 18.4, 1.0)                              # OVERLOAD 순간
put('fx', crash(), 18.4, 0.7)
for i in range(8):                                          # 글리치 스터터
    put('drums', hat(), 18.4 + i * 0.0625, 0.5 - i * 0.04)
put('fx', riser(1.0, 300, 6000), 26.0, 0.9)                 # 랭크 슬램 전
put('fx', impact(2.0), 27.0, 1.0)                           # SS 슬램
put('fx', crash(2.0), 27.0, 0.9)
K(27.0, big=True)
put('fx', impact(2.0), 28.0, 1.0)                           # 엔드카드
put('fx', crash(2.0), 28.0, 0.8)
put('fx', tick_snd(1200) * 2, 30.2, 0.8)                    # 버튼 등장

# ---- 노트가 맞는 시각마다 틱 (영상과 정확히 동기) ----
hits = json.load(open(sys.argv[1]))
for h in hits:
    t = h['t']
    f = {'tap': 1800, 'ln': 1500, 'flick': 2400, 'slide': 1300, 'slideEnd': 1700}[h['kind']]
    put('tick', tick_snd(f), t, 0.5, (h['lane'] - 1.5) / 3.2)

# ------------------------------ 믹스 ------------------------------
t_all = np.arange(N) / SR
duck = np.ones(N, np.float32)
for kt in kick_times:
    i = int(kt * SR)
    j = min(N, i + int(0.25 * SR))
    duck[i:j] = np.minimum(duck[i:j], 1 - 0.65 * np.exp(-np.arange(j - i) / SR / 0.09))
ir_n = int(1.4 * SR)
ir = rng.standard_normal(ir_n) * np.exp(-np.arange(ir_n) / SR / 0.35)
ir = hp(ir, 300) * 0.02
out = [np.zeros(N), np.zeros(N)]
for ch in (0, 1):
    for name, g in (('drums', 1.0), ('bass', 1.0), ('music', 0.85), ('fx', 0.8), ('tick', 0.9)):
        x = bus[name][ch].astype(np.float64)
        if name in ('bass', 'music'):
            x = x * duck
        out[ch] += x * g
    # 음악/효과 리버브 센드
    wet = fftconv((bus['music'][ch] * 0.6 + bus['fx'][ch] * 0.5).astype(np.float64), ir)
    out[ch] += wet * 0.7
y = np.stack(out, 1)
y = np.tanh(y * 0.85)
fade_in = np.clip(t_all / 0.05, 0, 1)
fade_out = np.clip((DUR - t_all) / 1.2, 0, 1)
y *= (fade_in * fade_out)[:, None]
y = y[: int(DUR * SR)]
y *= 0.89 / np.max(np.abs(y))
pcm = (y * 32767).astype('<i2')
with wave.open(sys.argv[2], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print('wrote', sys.argv[2], 'duration', len(pcm) / SR, 's')
