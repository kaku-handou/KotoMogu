# KOTOHA（KotoMogu）— Claude 向けメモ

最終更新：2026-12-12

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
perception/hand.py（カメラ＋MediaPipe）─┐
FaceCamera/run_camera.py（顔）       ─┼─ UDP 5007 ─▶ brain.brain ─ UDP 5005 ─▶ Unity
声（VoiceServer）→ llm.py（5008）    ─┘                 │
                                                       └─ http://localhost:8000 ─▶ monitor/index.html
perception/leap_sensor.py（Leap、モニター操作用・作りかけ）
```

| ポート | 向き | 中身 |
|---|---|---|
| 5005 | brain → Unity | `{"type":"play","motion":...}`、`{"type":"bool","name":...,"value":...}` |
| 5006 | Unity → brain | `{"type":"finished",...}` |
| 5007 | センサー → brain | `face` / `face_pos` / `speech` / `llm` / `hand`（下の表） |
| 5008 | → llm.py | STT のテキストを LLM で採点 |
| 8000 | ブラウザ → server.py | `/state`（3軸・満腹度・状態） |

5007 のメッセージ（キー名は receiver.py と一字一句そろえる）：
- `{"type":"face","expression":"smile"}`
- `{"type":"face_pos","x":0.4,"y":0.5,"visitors":1,"faces":1}`
- `{"type":"speech","text":"...","lang":"ja"}`
- `{"type":"llm","affection":..,"tension":..,"confidence":..,"reply":".."}`
- `{"type":"hand","gesture":"Victory"}`

※ `shared/protocol.md` は古い（play のキーが `action` のまま、5007 の記載なし）。直すなら上の表に合わせる。

## フォルダ
- `python/brain/` … brain.py（メインループ 0.1秒）、variable.py（3軸と `EFFECTS` 表）、receiver.py（5007 受信 → events の型）、events.py、unity_link.py、llm.py、memory.py
- `python/perception/` … camera.py（`find_port(名前)` でカメラを名前から選ぶ）、hand.py（Gesture Recognizer）、face.py（まだ点を出すだけ）、leap_sensor.py（Leap）
- `python/monitor/` … server.py（brain の中で起動）、index.html（サブモニター）
- `python/models/` … hand_landmarker.task、face_landmarker.task、gesture_recognizer.task
- `FaceCamera/` … 顔の担当の人のコード（run_camera.py、visitor_memory.py）。**触らない**。専用の `FaceCamera/.venv` で動く
- `unity/Kotomogu/` … Unity プロジェクト（`.fbx` は Git に入れず各 PC に手で置く）
- `LeapBridge_Ready/` … 尹さんの旧 Leap ブリッジ（Orion 用）。**もう使わない**

## 動かし方
- Python は `python/.venv`（Python 3.11）に統一。`python` フォルダで `-m` を付けて起動する
  - `python -m brain.brain`
  - `python -m perception.hand`
  - `python -m perception.leap_sensor`
- 顔：`FaceCamera` フォルダで `.\02_Start_Camera.bat <番号>`（番号は Leap の接続状態で変わる）
- サブモニター：brain 起動後に http://localhost:8000 。`?demo` を付けると brain なしでにせの値で動く
- `.claude/launch.json` … プレビュー用の静的サーバー（monitor-preview、ポート 8123）

`python/.venv` の主な部品：mediapipe 0.10.21、opencv-contrib-python 4.11.0.86（FaceCamera と同じ版）、pygrabber、pyautogui、cffi、leap（下記）、openai。

## Leap Motion
- Leap Motion **1 が 2台**。1台の PC で 2台とも使える。ソフトは **Ultraleap Gemini 5.20（Steam 版）**。サービス `UltraleapTracking` は Steam を開かなくても自動で動く。
- SDK の場所（標準と違う）：`C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK`。ユーザー環境変数 `LEAPSDK_INSTALL_LOCATION` に設定済み。
- Python からは Ultraleap 公式の leapc-python-bindings を使う。`C:\Users\nitro\Documents\GitHub\leapc-python-bindings` に置き、Python 3.11 用にビルドして `python/.venv` に入れた（ビルドには VS の C++ と Windows 11 SDK が必要）。
- 役割は製造番号で固定（`device_id` は再起動で入れ替わるので使わない）
  - コトハ用：`LP39804972556`
  - モニター用：`LP64807083098`
- ファイル名を `leap.py` にしない（部品名 `leap` とぶつかる）。
- Leap 1 の分かったこと：指先の点や `is_extended` は指が重なると当てにならない。`pinch_strength` はつまんだまま動かすと落ちるのでクリック・ドラッグには使えなかった。信用できるのは手のひら全体の位置・速さ。
- **今の方針：Leap はモニター操作専用。** つまみはやめ、TouchFree の Air Push（手を画面へ押し出す）の考え方で作る案。TouchFree 本体は入手不可・2023年に更新停止。

## 手のジェスチャー（コトハ用）
- **カメラ＋MediaPipe Gesture Recognizer** に決定（Leap より指の形の精度が高い）。
- hand.py：最大 4本探し、**一番大きく写った手（手首0〜中指付け根9の長さ）だけ**を使う。同じ形が 0.5秒続いたら 1回だけ `{"type":"hand","gesture":...}` を送る。`""` と `"None"` は送らない。
- 公式の形：Closed_Fist / Open_Palm / Pointing_Up / Thumb_Up / Thumb_Down / Victory / ILoveYou。ピストルはないので、写真を撮って Model Maker（Google Colab）で学習させる予定。複数人のくせを入れるため 3〜5人に撮ってもらう、`none` に紛らわしい形を入れる。
- brain：receiver.py で `Hand` 型にし、brain.py で `v.apply("hand", event.gesture)` → variable.py の `EFFECTS["hand"]` で 3軸が変わる。ここまで動作確認済み。

## サブモニター（monitor/index.html）
- Claude がデザインした（本人が任せた）。縦 9:16・黒背景。上 68% が 3D グラフ、下が日記（`--graph-h` で割合を変えられる）。
- グラフは原点 0.5 の十字（プラス側は明るく矢印、マイナス側は暗め）、枠なし、中心の水平面に同心円。マウスで 360° 回せる（`dragYaw` / `dragPitch`）。`CAMERA`（近さ）と `ZOOM`（大きさ）で調整。
- 満腹度はコトハの点のまわりの輪、状態は左上と点の色。あしあと（軌跡）あり。
- 日記は `/state` の `diary`（`[{"time","text"}]`、新しい順）が来たら表示。まだ brain から送っていない。

## 次にやること（候補）
1. 手の形を見たらコトハが Unity で動く（`unity.play(...)`）← おすすめ
2. ピストルの学習（Model Maker）
3. 動きのあるサイン：撃つ・なでる・まわれ
4. Leap でグラフを回す：leap_sensor.py → 5007 に手のひらの位置 → brain が覚える → server.py に `/hand` → index.html が `dragYaw`/`dragPitch` を決める（index.html 側は Claude が書く約束）
5. face.py に run_camera.py の機能を移す（顔を覚える機能は今は移さない）。手順案：5-1 4人・表情数値 → 5-2 一番近い顔 → 5-3 `expression()` → 5-4 0.5秒で送信 → 5-5 位置を 0.1秒ごとに送信
6. 展示用：全部を 1回で起動するバッチ、2台の PC での分担（送り先 IP の変数化、receiver を `0.0.0.0` で受ける、ファイアウォール）

## 気をつけること
- **Leap 2台は Windows のカメラとしても数えられる。** Leap をつなぐと Web カメラの番号がずれる（Leap が 0・1番）。カメラは必ず `find_port("hp")` などの名前で選ぶ。Leap をカメラとして開くと Leap のトラッキングが止まる原因になっている疑いあり。
- Leap のデータが止まる・0台になることがある。直し方：「サービス」→ UltraleapTracking を再起動（だめなら PC 再起動）。展示前に原因を調べ、自動でつなぎ直す仕組みを考えたい。
- Steam の自動更新で Gemini が変わらないよう、展示前に更新を止める。
- Unity を開いたまま PC を再起動すると Library が壊れる（「Rebuild」で直る。Library はキャッシュで Git に入っていない）。
- MediaPipe はカメラなので、ペッパーズゴーストの暗い会場では手元・顔に光が要る。

## Claude との進め方（koki）
- koki はプログラミング初心者。`python/brain`、`python/perception/hand.py`・`camera.py`・`leap_sensor.py` は **koki が自分で書いて学んでいる**。頼まれない限りコードを丸ごと書かない。
- 1ステップを小さく区切り、「やりたいこと＋ヒント」だけ出す → 本人が書く → 動かして、違うところは「どこが・なぜ」をヒントで返す。お手本は「わからない」「書いて」と言われたときだけ。予想クイズは出さない。
- 説明は専門用語を避け、たとえ話と実際に動かした結果で。
- 道具の準備（ライブラリのビルド・インストール、調査）やデザインを任されたページは Claude がやってよい。
