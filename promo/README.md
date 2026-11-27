# RYTHM 광고 영상 (모션그래픽)

`rythm-ad.mp4` — 1920×1080, 30fps, 32초 (120 BPM, 박자마다 컷). 게임의 실제 화면·노트·배경 장면을 그대로 써서 만들었고, 음악은 직접 합성한 오리지널 트랙이라 저작권 걱정이 없어요.

| 시간 | 내용 |
|---|---|
| 0–2s | 글리치 로고 |
| 2–6s | 하이웨이 플레이 "네 개의 키, 하나의 박자" |
| 6–10s | 곡마다 다른 세계 (박자마다 배경 컷 전환) |
| 10–16s | 노트 5종 (TAP / HOLD / FLICK / SLIDE / BOMB) |
| 16–20s | 5단계 난이도, 초당 노트 수 상승, 극악 |
| 20–24s | PC · 모바일 |
| 24–28s | 콤보, 점수, SS 랭크 |
| 28–32s | 엔드카드 |

## 다시 만들기

`ad.html` 은 시간 `t` 를 넣으면 그 순간의 화면이 결정되는 순수 함수라서 프레임을 정확히 뽑을 수 있어요. 프로젝트 루트에서 정적 서버를 띄운 뒤:

```bash
python3 -m http.server 8766 &
# 1) 노트 적중 시각 -> 효과음 동기용
node -e "..."   # window.__hitTimes() 를 hits.json 으로 저장 (이미 hits.json 포함)
# 2) 음악 합성
python3 promo/make_music.py promo/hits.json music.wav
# 3) 프레임 렌더링 (4프로세스 병렬 예시)
for i in 0 1 2 3; do node promo/render.js $((i*240)) $(((i+1)*240)) frames 30 1.5 & done; wait
# 4) 인코딩
ffmpeg -framerate 30 -i frames/%05d.jpg -i music.wav -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest promo/rythm-ad.mp4
```

문구·색·타이밍은 `ad.html` 의 `addTx(...)` 와 `__seek(t)` 에서, 음악은 `make_music.py` 에서 바꾸면 돼요.
