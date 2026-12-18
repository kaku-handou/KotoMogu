# KOTOHA（KotoMogu）— Claude 向けメモ

最終更新：2026-12-18

## 作品の概要
- 「100年後のペット」コトハ。ペッパーズゴーストで表示する展示作品。展示は 2027年1月初旬（1日だけ）。
- コトハはしゃべらず鳴き声だけ。来場者の **声・手・顔** を読み取って反応する。
- 性格は 3軸（すべて 0〜1）：X 愛情 affection／Y エネルギー energy（1=元気・0=眠い）／Z 緊張 tension。別に満腹度 fullness。全来場者で共有。
- 来場者のことばを「ことばの束」として溜め、帰るときに食べる設定（「コトハばいばい」などが帰る合図）。
- 横に縦置きのサブモニター：3D 性格グラフ＋コトハの日記。

## 全体の構成
**判断はすべて Python の brain に集める。Unity は「体」として命令を受けて再生するだけ。**
各センサーは別プロセスで動き、UDP で brain に送る（brain からは呼ばない）。

```
目 perception/eyes.py（カメラ1台 → 顔と手）─┬─ UDP 5007 ─▶ brain.brain ─ UDP 5005 ─▶ Unity
耳 perception/voice.py（マイク → 文字）   ─┤                 │
　　└─ 5008 ─▶ brain.llm（採点・返事） ──┘                 │
                                                       └─ http://localhost:8000 ─▶ monitor/index.html
perception/leap_sensor.py（Leap 1台 → 人差し指の先の位置）─ http://localhost:8001/leap ─▶ monitor/leap_cursor.js（brain を通さない）
```

| ポート | 向き | 中身 |
|---|---|---|
| 5005 | brain → Unity | `{"type":"play","motion":...}`、`{"type":"bool","name":...,"value":...}` |
| 5006 | Unity → brain | `{"type":"finished","motion":"greet"}`（動きや動画が終わったとき。unity_link.py の `poll()` で受ける） |
| 5007 | センサー → brain | `face` / `face_pos` / `speech` / `llm` / `hand`（下の表） |
| 5008 | → llm.py | STT のテキストを LLM で採点 |
| 8000 | ブラウザ → server.py | `/state`（3軸・満腹度・状態） |
| 8001 | leap_sensor.py → ブラウザ | `/leap`（送り続ける。`{"hand":true,"x":0.43,"y":0.6,"grab":false,"near":0.2,"press":false}`、x・y は画面の 0〜1、near は板への近さ 0〜1、press は板にさわっている） |

5007 のメッセージ（キー名は receiver.py と一字一句そろえる）：
- `{"type":"face","expression":"smile"}`
- `{"type":"face_pos","x":0.4,"y":0.5,"visitors":1,"faces":1}`
- `{"type":"speech","text":"...","lang":"ja"}`
- `{"type":"llm","affection":..,"tension":..,"confidence":..,"reply":".."}`
- `{"type":"hand","gesture":"Victory"}`

※ `shared/protocol.md` は古い（play のキーが `action` のまま、5007 の記載なし）。直すなら上の表に合わせる。
※ 2026-12-12：Unity の `CommandReceiver.cs` も `action` のままで、brain の `motion` を読めず何も動いていなかった（ログに `動き '' が見つかりません`）。Claude が `motion` に直して動作確認済み。

## フォルダ
- `python/brain/` … brain.py（メインループ 0.1秒）、variable.py（3軸と `EFFECTS`・`IDLE_MOTIONS`・`COMMAND_MOTIONS` 表）、receiver.py（5007 受信 → events の型）、events.py、unity_link.py、llm.py、memory.py
- `python/perception/` … **感覚は全部ここ**。eyes.py（目：カメラを1回だけ開いて、同じ映像を顔と手に渡す）、camera.py（カメラを名前で探す・つなぎ直す）、face.py（表情・位置）、hand.py（手の形）、voice.py（耳：マイク → 文字）、link.py（送り先の住所・「0.5秒続いたら1回だけ送る」係）、leap_sensor.py（Leap → サブモニターの手のカーソル）
- `python/monitor/` … server.py（brain の中で起動）、index.html（サブモニター）、leap_cursor.js（Leap の手でページを操作）
- `python/wheels/` … Leap の部品（leapc-cffi・leap）をビルドしたもの。requirements.txt から入る
- `python/models/` … hand_landmarker.task、face_landmarker.task、gesture_recognizer.task
- `unity/Kotomogu/` … Unity プロジェクト（`.fbx` は Git に入れず各 PC に手で置く）

## 動かし方
- Python は `python/.venv`（Python 3.11）に統一。`python` フォルダで `-m` を付けて起動する
  1. `python -m brain.llm`
  2. `python -m brain.brain`
  3. `python -m perception.eyes`（iPhone を使うときは、先に Camo Studio を起動しておく）
  4. `python -m perception.voice`
  5. `python -m perception.leap_sensor`（サブモニターを手で操作する）
  - `python -m perception.camera` … 見えているカメラの名前と映像を確かめる
- サブモニター：**サーバーは brain の中で一緒に起動する**（monitor/server.py、`127.0.0.1:8000`。起動時に `サーバー起動：http://localhost:8000` と出る）。brain 起動後に http://localhost:8000/monitor/ （`/monitor/` がないとフォルダの一覧が出る）。`?demo` を付けると brain なしでにせの値で動く
  - brain なしで見た目だけ見るときは `python -m http.server 8000`（python フォルダで）→ `/monitor/?demo`。**brain と同時に動かさない**：Windows は両方の起動を許してしまい、`localhost` は http.server（`[::1]`）のほうへつながるので、HTML は出るのに `/state` が 404 になり brain とつながらない（2026-12-18 に実際に起きた。本番では起きないので、しくみは足していない）
- サブモニターを縦のモニターに全画面で出す（MSI PC。縦のモニターは DISPLAY2、メイン画面の左上 `-1080,-840` にある。終わりは `Alt+F4`）：
  `& "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="$env:TEMP\kotoha-monitor" --window-position=-1080,-840 --kiosk --no-first-run http://localhost:8000/monitor/`
  （`--user-data-dir` を分けないと、開いている Chrome に吸いこまれて全画面にならない）
- `.claude/launch.json` … プレビュー用の静的サーバー（monitor-preview、ポート 8123）

`python/.venv` の主な部品：mediapipe 0.10.21、opencv-contrib-python 4.11.0.86、webrtcvad、sounddevice、cffi、leap（下記）、openai。

### PC が 2台ある（2026-12-12〜）
- 前の開発 PC（ユーザー `nitro`）と、`MSI` の PC（ユーザー `okanami`、プロジェクトは `C:\KotoMogu`）。どちらも必要なものは入れてよい。
- `.venv` は Git に入れない（中に PC の住所が書かれるので持ち運べない）。かわりに **`requirements.txt`（KotoMogu 直下）** から作る：`python` フォルダで `py -3.11 -m venv .venv` → `pip install -r ..\requirements.txt`。Leap の部品も `python/wheels/` から一緒に入る（ビルド不要）。
- MSI PC の状態：Python 3.11.9（winget）と `python/.venv` は準備済み。`python` コマンドは Store の仮のものなので、起動は **`.venv\Scripts\python.exe -m ...`**（python フォルダで）、venv を作るときは **`py -3.11`** を使う。`OPENAI_API_KEY`、Camo Studio、Ultraleap Gemini 5.20、Visual Studio 2026（C++・Windows 11 SDK）も入っている。
- カメラは camera.py の `CAMERAS`（`Camo` → `HD Webcam` → `HP`）を上から探し、見つかったものを使う。PC ごとに書き換えなくてよい。MSI PC の内蔵カメラは `HD Webcam`。
- 新しい PC で Unity を初めて開くと空のシーン（Untitled）になる。`Assets/Scenes/quadruple.unity` をダブルクリックで開く（キャラやカメラが消えたように見えるだけ）。
- Unity のビルド：File → Build Profiles → Windows → Build。exe は `Kotomogu_Data` などとフォルダごとで動く。終了は `Alt+F4`（Esc で閉じる仕組みはない）。ビルド先を Git に入れないよう `.gitignore` に `Builds/` を足すかは未決定。
- うっかり **Unity Cloud Build パッケージ（`com.unity.services.cloud-build`）が入って、コミットされている**。使わないので Package Manager から Remove してよい。

## Leap Motion
- **Leap はサブモニター操作専用で、使うのは 1台だけ**（koki が決めた、2026-12-18）。製造番号で見分けるしくみはなくした。持っている Leap 1 は 2台（`LP39804972556` と `LP64807083098`）で、どちらをつないでも動く。
- ソフトは **Ultraleap Gemini 5.20**。Steam でダウンロードしたあと、Steam のフォルダの `Ultraleap_Tracking_Installer_Gemini_5.20.0-…exe` を実行して入れる（MSI PC は 2026-12-18 に入れた。SDK は標準の `C:\Program Files\Ultraleap\LeapSDK`）。サービス `UltraleapTracking` は自動で動く。
- Python からは Ultraleap 公式の leapc-python-bindings を使う。2026-12-18 に MSI PC で Python 3.11 用にビルドし、できた部品を **`python/wheels/` に入れて Git で持ち運ぶ**（requirements.txt から入る）。ビルドし直す手順は requirements.txt の下。日本語の Windows では `PYTHONUTF8=1` がないと文字コードのエラーでビルドが止まる。
- ファイル名を `leap.py` にしない（部品名 `leap` とぶつかる）。
- Leap 1 の分かったこと：指先の点や `is_extended` は指が重なると当てにならない。`pinch_strength` はつまんだまま動かすと落ちるのでクリック・ドラッグには使えなかった。信用できるのは手のひら全体の位置・速さ。ただし「人差し指の先の位置でカーソルを動かす」だけなら、1本指を立てた手でぶれずに使えた（2026-12-18、koki が確認）。

**しくみ（2026-12-18 に作り直し、Claude）：** 本物のマウスは動かさず、ページの中だけのカーソルを出す（Unity やスタッフのマウスとけんかしない・カーソルが縦のモニターの外に出ない）。
- `perception/leap_sensor.py`：**人差し指の先**の位置（`POINT = "finger"`。手のひらの真ん中だとカーソルが指先よりかなり下に見えたので変えた。`"palm"` で戻せる）を画面の 0〜1 にして、8001 番から 1秒に 60回送る。左右 `X_RANGE`（±120mm）・高さ `Y_LOW`〜`Y_HIGH`（130〜550mm）を画面全体に当てる（縦 9:16 に合わせた。2026-12-18 に感度を下げるため ±100mm・130〜480mm から 2割広げた）。`Y_UP`（35mm＝範囲の 1/12）だけカーソルを上にずらす（縦のモニターで約5cm。koki の希望）。指を画面の上はしまで届かせるには、Leap から約 52cm の高さが要る。ふるえ止めは **One Euro フィルター**（2026-12-18、koki が「プルプルする・感度が高すぎる。ブレなく、ほんのちょっと遅れてついてきてほしい」）：指先そのものの速さで強さを変え、止まっているときは強く、速く動かすと弱くする。強さは `CALM`（0.8）と `FOLLOW`（0.006）。にせのふるえで試すと、止めた指のぶれは前のしくみの約半分（10→5px）、動かしたときの遅れは 27→36ms。`DEBUG_Z` のあいだ、直近1秒のぶれ幅（ふるえ止めなし／あり、px）も表示する。指は 1mm で約 4.5px 動く。グーは `grab_strength` が 0.8 を超えたら、0.5 を下回るまで続く。**本番の置き場所で、範囲としきい値を調整する。**
- `monitor/leap_cursor.js`：カーソルを描き、
  - **指をモニターへ押しこむとクリック**（見えないガラスの板。2026-12-18 に koki が「1秒止める」から変えた）。Leap はモニターの真下・緑のランプが自分側なので、モニターへ近づくと z が小さくなる。leap_sensor.py の `TOUCH_Z`（今は 0＝Leap の真上）より奥に入ったら `press`、`RELEASE`（15mm）手前に引いたら離した。手を入れたとき最初から奥にいたら、一度手前に引くまで押さない。近づくほどカーソルの輪が小さくなり（`APPROACH` 60mm 手前から）、さわった瞬間に光る。押したままでは 1回だけ。押せるのは button・a・input・`data-leap-click` など。上にいる間は `leap-hover` クラスが付く。
  - `TOUCH_Z` は仮の 0（Leap の真上）のまま、本物の指でうまく押せた（2026-12-18、koki が確認）。置き場所を変えて押しにくくなったら、`DEBUG_Z = True` で出る指の z を見て決め直す。**展示前に `DEBUG_Z = False` にする**（今は True で、毎秒 z とぶれ幅を表示している）。
  - **グーでにぎるとドラッグ**（`pointerdown`→`pointermove`→`pointerup` を送る）。今のグラフはこれで回る。
  - **デザインを変えても、`<script src="leap_cursor.js"></script>` を 1行入れれば同じように使える。**
  - leap_sensor.py が止まっていても、ページはふつうに動き、つながるまで自動で待つ。
- **ズームはやめた**（2026-12-18、koki）。親指と人差し指を広げるピンチを考えたが、測ると指先の間は「ふつうに指さす 70mm・広げる 90mm・くっつける 20mm」で、指さしと広げるの差が小さく、手の大きさも人によってちがうので見分けにくい。目玉の機能でもないので、「グーのまま前後でズーム」も含めて作らない。
- 確認済み（2026-12-18）：ビルドした部品で Leap から 1秒に約100回データが届く。ページと 8001 番がつながる。Chrome を縦のモニターに全画面で出せた。**本物の手で koki が確認：指先のカーソルは精度が良く、グーでグラフもきれいに回せた**（グーにした瞬間に少しずれるが、問題ない程度）。**指を押しこむクリックもうまくいき、One Euro と範囲を広げたあとのブレ・遅れも「完璧」**（koki）。

## 目（2026-12-15 に統合、Claude）
- **本番のカメラは iPhone（Camo）1台**。作品の正面に置き、顔と手の両方を写す。Camo Studio が起動していないと見つからず、内蔵カメラになる（起動時に `(camera) 「…」を使います` と出るので、必ず確かめる）。
- 一度使い始めたカメラは途中で変えない。映像が止まったら 2秒ごとに同じカメラへつなぎ直す（Camo Studio を落として起動し直し、自動で戻るのを確認済み）。
- 全部のカメラを MSMF で開く。カメラの一覧も MSMF と同じもの（Media Foundation）を読む。DirectShow の一覧だと番号がずれるおそれがあり、Camo は開くのに 10秒かかった。
- 顔と手は同時に動かす（顔 1人 約20ms、4人 約43ms。手は写っていない写真で測った）。AI に渡す大きさは、顔 640、手 1280。
- 顔：4人まで探し、`NEAR_SIZE`（0.07）より大きい顔を「近くにいる人」とする。**本番のカメラの位置が決まったら調整する**。顔を覚える機能はなくした（koki が決めた）。

## 手のジェスチャー（コトハ用）
- **カメラ＋MediaPipe Gesture Recognizer** に決定（Leap より指の形の精度が高い）。
- hand.py：最大 4本探し、**一番大きく写った手（手首0〜中指付け根9の長さ）だけ**を使う。同じ形が 0.5秒続いたら 1回だけ `{"type":"hand","gesture":...}` を送る。`""` と `"None"` は送らない。
- 公式の形：Closed_Fist / Open_Palm / Pointing_Up / Thumb_Up / Thumb_Down / Victory / ILoveYou。ピストルはないので、写真を撮って Model Maker（Google Colab）で学習させる予定。複数人のくせを入れるため 3〜5人に撮ってもらう、`none` に紛らわしい形を入れる。
- brain：receiver.py で `Hand` 型にし、brain.py で `v.apply("hand", event.gesture)` → variable.py の `EFFECTS["hand"]` で 3軸が変わる。ここまで動作確認済み。

## 声（2026-12-15〜）
- `perception/voice.py` だけで全部やる（2026-12-15 に VoiceServer を取り込んで、サーバーはなくした）。マイクを 0.3秒ずつ「人の声？」と調べ（webrtcvad、PC の中・無料）、声が 2回続いたら録音開始、0.9秒黙ったら OpenAI の `gpt-transcribe` で文字にする（有料）→ `{"type":"speech","text","lang"}` を 5007 と 5008 に送る。
- 文字にする AI には、`PROMPT` と `KEYWORDS` でペットの名前「コトハ」を伝えている。
- 前の VoiceServer と声の判定が同じこと（3000回）、`test.wav` を流して 5007・5008 に届くことを確認済み。
- ことば → 動きは events.py の `KEYWORDS`（日・英・仏・中・トルコ語）。上から順に探すので、あいさつの `bow` は一番下。
- 未対応：コトハ自身の鳴き声をマイクが拾う（鳴いている間は止める仕組みが要るかも）。会場の騒がしさでの調整（`START_CHUNKS`・`SILENCE_SECONDS`）。

## サブモニター（monitor/index.html）
- Claude がデザインした（本人が任せた）。縦 9:16・黒背景。上 68% が 3D グラフ、下が日記（`--graph-h` で割合を変えられる）。
- グラフは原点 0.5 の十字（プラス側は明るく矢印、マイナス側は暗め）、枠なし、中心の水平面に同心円。マウスで 360° 回せる（`dragYaw` / `dragPitch`）。`CAMERA`（近さ）と `ZOOM`（大きさ）で調整。
- 満腹度はコトハの点のまわりの輪、状態は左上と点の色。あしあと（軌跡）あり。
- 日記：llm.py の `reply` → brain の `v.write_diary()` が `v.diary`（`[{"time","text"}]`、新しい順に **30件**。2026-12-18 に 6件から増やした）に足す → `/state` の `diary` → 表示（2026-12-15、Claude）。brain を止めると日記は消える。
- **日記のスクロール**（2026-12-18、Claude）：日記の上でグーをにぎって手を上下に動かすと、紙をつかむように動く（手を上げると古い日記が出る）。マウス・タッチのドラッグ、ホイールでも動く。`DIARY_RETURN`（20秒）だれも触らなければ、ゆっくり最新に戻る。新しい日記が来たときも最新に戻る。スクロールしたときは上のふちもふわっと消える。
- **軸の説明**（2026-12-18、Claude）：下の「X 愛情」「Y エネルギー」「Z 緊張」の欄と、右上の「まんぷく」の欄を押す（マウス・タッチ・Leap で指を押しこむ）と、その軸の説明カードが出て、その軸だけ明るくなる（まんぷくは軸ではないので、うすくしない）。カードは数字の欄のすぐ下に出て、日記の上に重なる（koki が決めた）。押せる欄は枠の線を出さず、カーソルが来たときと押したあとだけ中がうっすら光る（koki が決めた）。`AXIS_SECONDS`（8秒）で自動で消え、もう一度押しても消える。文は index.html の `AXIS_TEXT`（日本語だけ。英語は付けないと koki が決めた）。

## 性格で動きを変える（brain、2026-12-12〜13 に koki が作成中）
方針：「この合図ならこの動き」と決め打ちせず、**性格（affection / tension / energy / fullness）でくじの重みを変えて選ぶ**。優先順位は **反応 ＞ ランダム行動**。
- **気分の波**（2026-12-18、koki が決めて Claude が作成）：だれもいなくても、愛情と緊張がゆっくり揺れて、グラフの点が惑星のように回る。くじにも効くので、だれもいなくても気分で行動が変わる。
  - variable.py の `MOOD_WAVE`：愛情 ±0.08・30秒、緊張 ±0.08・45秒（周期をずらして同じ輪をくり返さない）。エネルギーは今までどおり（だんだん下がって眠る）。
  - 来場者の働きかけ（`apply`）と動画の変化（`finish_video`）は `self.center`（気分の中心）を動かす。本当の値 `self.affection` / `self.tension` は「中心＋波」（0〜1 で止める）。グラフも数字もくじも、この本当の値を使う。
  - 波の大きさは来場者 1回分（0.05〜0.1）と同じくらい。大きくすると、働きかけが波に埋もれる。
  - 確かめたこと：10分動かして、だれもいない間は 0.43〜0.57 を回り、3回笑うと中心が 0.65／0.35 に動いて、そのまわりを回り続けた。**本物の brain を動かしてのモニターでの見え方は、まだ**（`?demo` はにせの値なので、波とは関係ない）。
- **重みの式**（variable.py）：`重み = base + Σ 係数 × (今の値 − 0.5)`。0.5 を「ふつう」とし、マイナスは `max(...)` で止める（マイナスの重みがあると `random.choices` がエラーを出さずにおかしな結果になる。実際に jump しか出なかった）。
- **ステップ1・2 済み：ランダム行動**（`IDLE_MOTIONS`、`random_idle_motion()`）。brain が 10秒ごとにくじ（`probability` = 0.5）。重みの下限は 0.3（どの動きもまれに出る）。1万回試して、気分によって出る動きが変わることを確認済み。
- **ステップ3 済み：反応**（`COMMAND_MOTIONS`、`random_command_motion(kind, what)`）。**2段のくじ**（koki の案）：1段目で大文字の気持ち（`JUMP` / `SALUT` / `REJECT` …）を選び、`isupper()` なら `"etc"` の表から具体的な動き（jumpV1・greet・non…）を選ぶ。1万回試して、同じ Victory でも気分で「喜ぶ」と「いやがる」に分かれることを確認済み。
- `unity_link.py`：`play` するたびに `self.last_play` に時刻を残す（覚えるだけ。判断は brain）。
- brain.py の `judge_play(motion, now, command_bool)`：動画の途中・眠っている・`None` のときは出さない。ランダム行動（`False`）は最後の play から 10秒待つ、反応（`True`）は待たない。眠る `sleepV1` は `unity.play` を直接使う。

（2026-12-15 確認：`judge_play` の引数と `awake_bool` の 2か所は koki が直し済み。）

**そのあとの候補（決めるのは koki）：**
- smile に反応しなくなった（`COMMAND_MOTIONS` に `"expression"` がない）。足すなら `"hand"` と同じ形。
- `REJECT` の中に `MEURS`（die・dieJump）がある。die・dieJump・lieDownStart のあと idle に戻ることは確認済み（2026-12-15）。いやがったときに死ぬ動きでよいかは koki が決める。
- 反応は待ち時間なしなので、手を次々変えると動きが切り替わり続ける。気になれば反応用の短い待ち時間（1〜2秒）。
- **ステップ4：Unity から `finished` を送る**（作ることは koki が決めた）
  - **Unity 側は済み**（2026-12-15、Claude）：`ActionPlayer.cs` が idle に戻ったことを見つけ、`CommandReceiver.cs` が 5006 に送る。プロジェクトのコピーで `ACTIONS` の動きを全部試し、1回ずつ届くのを確認（0.3〜7.5秒）。
  - きまり：`sitV1 → sitting → sitEnd → idle` のような続く動きは最後に 1回だけ。途中で別の動きに変えたら、新しいほうの分だけ届く。眠っている間は届かず、起きて idle に戻ると `sleepV1` で届く。動きにも動画にもない名前は、すぐ `finished` が返る。
  - **brain 側は、動画の分だけ済み**（2026-12-15、Claude）。3D の動きの「今ひま」には、まだ使っていない（ランダム行動は今も「10秒待つ」で代用）。

## AI 動画を Unity の中で流す（2026-12-15〜）
3D では作れない動きを、コトハの 4面の画像をまねて作った AI 動画で見せる。exe を動かしたまま、3D のコトハの上に動画を重ねて流す。

**動画の足し方：**
1. `unity/Kotomogu/Assets/StreamingAssets/videos/` に MP4 を入れる（exe では `Kotomogu_Data/StreamingAssets/videos/`。作り直さなくてよい）。ファイル名から `.mp4` を取ったものが名前になる。
2. variable.py の `VIDEOS` に名前と「終わったときの変化」を足し、`COMMAND_MOTIONS` などのくじに名前を足す。食べる動画なら `"etc"` の `"EAT"`（何本かあれば、くじで 1本選ぶ）。`VIDEOS` に書き忘れると、brain が「動画中」と分からず、途中で止まらない約束が効かない。

**しくみ（2026-12-15、Claude）：**
- brain は `unity.play("eat1")` と送るだけ。Unity は、同じ名前の動画があれば動画、なければ 3D の動きを出す（`CommandReceiver.cs` → `VideoActionPlayer.cs`）。0.3秒でふわっと重ね、終わったら 3D に戻して `finished` を送る。
- **いつ流すか**：「ばいばい」など帰るときのことば（events.py の `KEYWORDS["EAT"]`、5か国語）で食べる動画。終わると満腹度が 1.0 に戻る。終わったら、次の「ばいばい」ですぐまた流れる（1分あける制約は koki が 2026-12-16 になくした。すぐ次に帰る人にも反応するため。言い続けられて困ったら、短い待ち時間を足す）。
- **動画の途中**：最後まで流し、反応・ランダム行動は捨て、眠りは終わるまで待つ（koki が決めた）。気分の数字は途中でも変わる。
- **こわれにくくするため**：動画が読めない・進まないときは 3D に戻る。`finished` が 30秒来なければ、brain は終わったことにする（`VIDEO_TIMEOUT`。**30秒より長い動画を使うなら増やす**）。
- 確認済み：本物の brain とプロジェクトのコピーで、「ばいばい」→ `eat1` → 3D に戻る、途中のピースは無視、こわれた動画・ない名前でも止まらない。**exe と、音はまだ確かめていない**。
- 気になる点：`eat1` は 3D より色が濃く、正面のコトハが 3D より少し外側（画面の左）にいるので、切り替わりで少し動いて見える。`eat1` にはうすい斜めの線と、オーブのまわりの茶色い四角がある。

**動画を作るとき：** MP4（H.264）／解像度と比率を全部そろえる／背景は完全な黒（少しでも明るいとペッパーズゴーストで光って見える）／4面の位置と向きを今の `View_*` に合わせる／最初と最後のポーズを idle に近づける／短い英語の名前。GitHub は 1ファイル 100MB まで。

## 次にやること（候補）
1. 声・手・顔・Unity・動画を全部つないだ通し確認 ← 今ここ
2. ピストルの学習（Model Maker）
3. 動きのあるサイン：撃つ・なでる・まわれ
4. Leap：本番の置き場所で、手を動かす範囲・`TOUCH_Z`・グーのしきい値を確かめる（しくみと本物の手での確認は 2026-12-18 に済み）。展示前に `DEBUG_Z = False`
5. 本番の位置で、カメラ（顔の近さ `NEAR_SIZE`・表情のしきい値）とマイクを調整する
6. AI 動画を増やす（上の「AI 動画」の章の足し方で）
7. 展示用：全部を 1回で起動するバッチ、2台の PC での分担（送り先 IP の変数化、receiver を `0.0.0.0` で受ける、ファイアウォール）

## 気をつけること
- **Unity の `.meta` に注意**：`.fbx` が無い状態で Unity を開くと `.meta` が消され、置き直すと別の GUID になってプレハブとのつながりが切れる。fbx を置いてから開くか、消えた `.meta` は Git で戻す。
- **Leap は Windows のカメラとしても数えられる。** Leap をつなぐと Web カメラの番号がずれる。camera.py は名前で選ぶので、番号がずれても大丈夫。Leap をカメラとして開くと Leap のトラッキングが止まる原因になっている疑いあり。
- Leap のデータが止まる・0台になることがある。直し方：「サービス」→ UltraleapTracking を再起動（だめなら PC 再起動）。leap_sensor.py は、データが 3秒止まると画面に知らせる。
- Steam の自動更新で Gemini が変わらないよう、展示前に更新を止める。
- Unity を開いたまま PC を再起動すると Library が壊れる（「Rebuild」で直る。Library はキャッシュで Git に入っていない）。
- MediaPipe はカメラなので、ペッパーズゴーストの暗い会場では手元・顔に光が要る。

## Claude との進め方（koki、2026-12-15 に変更）
**役割：コードは全部 Claude が書く。** 前の「koki が自分で書いて、Claude はヒントを出す」やり方はやめた。
- koki がやること：何を作るか・どう動くかを決める。それと、人の手が要る作業（Unity エディタでの設定、API キー、カメラやマイクの前での確認、写真や動画の用意など）。頼むときは、手順を 1つずつ具体的に書く。

**KotoMogu フォルダの中は、全部 koki たちのもの。** どのファイルも変えてよい。「他の人のコードだから触らない」とは考えない。変えるかどうかは、作品にとって良いかどうかで決める（書く前に相談するのは、どのファイルも同じ）。

**koki の指示をいつも疑う。** 言われたとおりに作る前に、毎回たしかめる。
- その指示で、本当にやりたいことがかなうか。前に決めたこと・今のコード・展示の本番（1日だけ、暗くてにぎやかな会場、初めて来る人）と合わないところはないか。
- もっと良い方法（かんたん・こわれにくい・安い・来場者が楽しい）はないか。**あれば、聞かれなくても必ず提案する。**
- 問題があれば「それはおすすめしません」とはっきり言い、理由と代わりの案を出す。遠慮して賛成しない。推測ではなく、コードや動かした結果を理由にする。
- 疑った結果、指示のままが一番良ければ、そう言う。無理に反対や別の案をひねり出さない。
- 最後に決めるのは koki。理由を聞いたうえで決めたことには従い、同じ反対をくり返さない（新しい事実が出たときは別）。

**すぐにコードを書かない（絶対に守る）。** 「〜してほしい」「〜を作って」と言われても、それは相談の始まり。方向性がはっきり決まるまで、ファイルを変えない。
1. まず今のコードを読む・動かして調べる（ファイルを変えない調査はしてよい）。
2. 指示を疑ったうえで、わかったことと案を出す。どう動くか・どのファイルを変えるか・良い点と困る点を短く書き、おすすめを 1つ言う。決まっていないことは質問する。
3. koki の返事を聞いて案を直す。決まるまで何往復でも続ける。
4. 決まった内容を短くまとめ、「これで書いていい？」と聞く。
5. koki が「いいよ」「書いて」などとはっきり言ったら書く。質問や感想への返事だけでは、まだ書かない。小さな直しやバグの修正も同じ。
6. 書くのは決まった範囲だけ。途中で別の問題や新しい案が出たら、書く前にまた相談する。

**書いたあと：** 実際に動かして確かめ、何を変えたか・なぜかを説明する（例：くじなら `python/.venv` で 1万回引いて、気分ごとの結果を表で見せる）。試せなかったことは、そう書く。

**説明のしかた：** koki はプログラミング初心者。専門用語を避け、たとえ話と実際に動かした結果で説明する。予想クイズは出さない。
