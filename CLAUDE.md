# KOTOHA（KotoMogu）— Claude 向けメモ

最終更新：2026-12-15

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
perception/leap_sensor.py（Leap、モニター操作用・作りかけ）
```

| ポート | 向き | 中身 |
|---|---|---|
| 5005 | brain → Unity | `{"type":"play","motion":...}`、`{"type":"bool","name":...,"value":...}` |
| 5006 | Unity → brain | `{"type":"finished","motion":"greet"}`（Unity は送る。**brain の受け取りはまだ**） |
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
※ 2026-12-12：Unity の `CommandReceiver.cs` も `action` のままで、brain の `motion` を読めず何も動いていなかった（ログに `動き '' が見つかりません`）。Claude が `motion` に直して動作確認済み。

## フォルダ
- `python/brain/` … brain.py（メインループ 0.1秒）、variable.py（3軸と `EFFECTS`・`IDLE_MOTIONS`・`COMMAND_MOTIONS` 表）、receiver.py（5007 受信 → events の型）、events.py、unity_link.py、llm.py、memory.py
- `python/perception/` … **感覚は全部ここ**。eyes.py（目：カメラを1回だけ開いて、同じ映像を顔と手に渡す）、camera.py（カメラを名前で探す・つなぎ直す）、face.py（表情・位置）、hand.py（手の形）、voice.py（耳：マイク → 文字）、link.py（送り先の住所・「0.5秒続いたら1回だけ送る」係）、leap_sensor.py（Leap）
- `python/monitor/` … server.py（brain の中で起動）、index.html（サブモニター）
- `python/models/` … hand_landmarker.task、face_landmarker.task、gesture_recognizer.task
- `unity/Kotomogu/` … Unity プロジェクト（`.fbx` は Git に入れず各 PC に手で置く）

## 動かし方
- Python は `python/.venv`（Python 3.11）に統一。`python` フォルダで `-m` を付けて起動する
  1. `python -m brain.llm`
  2. `python -m brain.brain`
  3. `python -m perception.eyes`（iPhone を使うときは、先に Camo Studio を起動しておく）
  4. `python -m perception.voice`
  - `python -m perception.leap_sensor`（モニター操作用・作りかけ）
  - `python -m perception.camera` … 見えているカメラの名前と映像を確かめる
- サブモニター：brain 起動後に http://localhost:8000/monitor/ （`/monitor/` がないとフォルダの一覧が出る）。`?demo` を付けると brain なしでにせの値で動く
- `.claude/launch.json` … プレビュー用の静的サーバー（monitor-preview、ポート 8123）

`python/.venv` の主な部品：mediapipe 0.10.21、opencv-contrib-python 4.11.0.86、webrtcvad、sounddevice、pyautogui、cffi、leap（下記）、openai。

### PC が 2台ある（2026-12-12〜）
- 前の開発 PC（ユーザー `nitro`）と、借りている PC（`MSI`、ユーザー `okanami`、プロジェクトは `C:\KotoMogu`）。**借り物なのであまりいじらない**。返すときは Python 3.11 のアンインストールと環境変数（`OPENAI_API_KEY` など）の削除を忘れずに。
- `.venv` は Git に入れない（中に PC の住所が書かれるので持ち運べない）。かわりに **`requirements.txt`（KotoMogu 直下）** から作る：`py -3.11 -m venv .venv` → `pip install -r ..\requirements.txt`。Leap の `leap` 部品だけは各 PC でビルドが要る（手順は requirements.txt の下）。
- MSI PC の状態：Python 3.11.9（winget）と `python/.venv` は準備済み・mediapipe 等の読み込み確認済み。`python` コマンドは Store の仮のものなので **`py -3.11`** を使う。`OPENAI_API_KEY` と Camo Studio も入っている。まだ無いもの：Leap（Gemini はダウンロードのみ・SDK なし）。
- カメラは camera.py の `CAMERAS`（`Camo` → `HD Webcam` → `HP`）を上から探し、見つかったものを使う。PC ごとに書き換えなくてよい。MSI PC の内蔵カメラは `HD Webcam`。
- 新しい PC で Unity を初めて開くと空のシーン（Untitled）になる。`Assets/Scenes/quadruple.unity` をダブルクリックで開く（キャラやカメラが消えたように見えるだけ）。
- Unity のビルド：File → Build Profiles → Windows → Build。exe は `Kotomogu_Data` などとフォルダごとで動く。終了は `Alt+F4`（Esc で閉じる仕組みはない）。ビルド先を Git に入れないよう `.gitignore` に `Builds/` を足すかは未決定。
- うっかり **Unity Cloud Build パッケージ（`com.unity.services.cloud-build`）が入って、コミットされている**。使わないので Package Manager から Remove してよい。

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
- 日記：llm.py の `reply` → brain の `v.write_diary()` が `v.diary`（`[{"time","text"}]`、新しい順に 6件）に足す → `/state` の `diary` → 表示（2026-12-15、Claude）。brain を止めると日記は消える。

## 性格で動きを変える（brain、2026-12-12〜13 に koki が作成中）
方針：「この合図ならこの動き」と決め打ちせず、**性格（affection / tension / energy / fullness）でくじの重みを変えて選ぶ**。優先順位は **反応 ＞ ランダム行動**。
- **重みの式**（variable.py）：`重み = base + Σ 係数 × (今の値 − 0.5)`。0.5 を「ふつう」とし、マイナスは `max(...)` で止める（マイナスの重みがあると `random.choices` がエラーを出さずにおかしな結果になる。実際に jump しか出なかった）。
- **ステップ1・2 済み：ランダム行動**（`IDLE_MOTIONS`、`random_idle_motion()`）。brain が 10秒ごとにくじ（`probability` = 0.5）。重みの下限は 0.3（どの動きもまれに出る）。1万回試して、気分によって出る動きが変わることを確認済み。
- **ステップ3 済み：反応**（`COMMAND_MOTIONS`、`random_command_motion(kind, what)`）。**2段のくじ**（koki の案）：1段目で大文字の気持ち（`JUMP` / `SALUT` / `REJECT` …）を選び、`isupper()` なら `"etc"` の表から具体的な動き（jumpV1・greet・non…）を選ぶ。1万回試して、同じ Victory でも気分で「喜ぶ」と「いやがる」に分かれることを確認済み。
- `unity_link.py`：`play` するたびに `self.last_play` に時刻を残す（覚えるだけ。判断は brain）。
- brain.py の `judge_play(motion, now, command_bool)`：眠っていない・`None` でないときだけ play。ランダム行動（`False`）は最後の play から 10秒待つ、反応（`True`）は待たない。眠る `sleepV1` は `unity.play` を直接使う。

（2026-12-15 確認：`judge_play` の引数と `awake_bool` の 2か所は koki が直し済み。）

**そのあとの候補（決めるのは koki）：**
- smile に反応しなくなった（`COMMAND_MOTIONS` に `"expression"` がない）。足すなら `"hand"` と同じ形。
- `REJECT` の中に `MEURS`（die・dieJump）がある。die・dieJump・lieDownStart のあと idle に戻ることは確認済み（2026-12-15）。いやがったときに死ぬ動きでよいかは koki が決める。
- 反応は待ち時間なしなので、手を次々変えると動きが切り替わり続ける。気になれば反応用の短い待ち時間（1〜2秒）。
- **ステップ4：Unity から `finished` を送る**（作ることは koki が決めた）
  - **Unity 側は済み**（2026-12-15、Claude）：`ActionPlayer.cs` が idle に戻ったことを見つけ、`CommandReceiver.cs` が 5006 に送る。プロジェクトのコピーで `ACTIONS` の動きを全部試し、1回ずつ届くのを確認（0.3〜7.5秒）。
  - きまり：`sitV1 → sitting → sitEnd → idle` のような続く動きは最後に 1回だけ。途中で別の動きに変えたら、新しいほうの分だけ届く。眠っている間は届かず、起きて idle に戻ると `sleepV1` で届く。**Animator にない名前には何も届かない**。
  - **brain 側はまだ**：5006 を受けて「今ひま」を覚える。Windows では送る口と受ける口（socket）を分ける。届かないこともあるので、時間切れも用意する。

## AI 動画を Unity の中で流す（2026-12-15〜）
3D では作れない動きを、コトハの 4面の画像をまねて作った AI 動画で見せる。exe を動かしたまま、3D のコトハの上に動画を重ねて流す。

**できたこと（koki が Unity で設定。Play で流れるのを koki が確認）：** `quadruple` シーンの中
- 動画：`Assets/_Project/videos/eat1.mp4`（約 8MB）
- `VideoPlayer`（空のオブジェクト＋Video Player）→ `Assets/_Project/Display/RT_Video`（1920×1080）→ `HoloCanvas` の中の `View_Video`（Raw Image、1920×1080）
- 今は試すための設定：Play On Awake がオンで、起動するとすぐ流れる。終わっても最後の絵が残る。動画の音もそのまま出る設定。

**最終的にしたいこと（koki の希望）：複数の動画を、プログラムから指示して流す。まだ作らない（koki が言うまで待つ）。** 以下は Claude の案：
- VideoPlayer・RT_Video・View_Video は 1つずつのまま使い回し、動画だけ入れ替える。Unity に「名前 → 動画」の一覧を持つ。
- brain からは今の `unity.play("名前")` のまま送る。Unity が、一覧にあれば動画、なければ 3D の動きを出す。これで `IDLE_MOTIONS` / `COMMAND_MOTIONS` のくじに動画の名前も混ぜられる。
- 動画の準備ができてから表示し、終わったら隠して 3D に戻す。Play On Awake はオフにする。
- 動画の途中で反応が来たときどうするかは未決定（案：見せ場なので最後まで流す）。brain が「動画中」と知る必要があるので、ステップ4 の `finished` と一緒に作るとよい。
- 「いつ流すか」（brain 側）は koki と相談して決める。

**動画を作るとき：** MP4（H.264）／解像度と比率を全部そろえる／背景は完全な黒（少しでも明るいとペッパーズゴーストで光って見える）／4面の位置と向きを今の `View_*` に合わせる／最初と最後のポーズを idle に近づける／短い英語の名前。GitHub は 1ファイル 100MB まで。

## 次にやること（候補）
1. 上の「性格で動きを変える」のステップ4（brain 側）← 今ここ
2. ピストルの学習（Model Maker）
3. 動きのあるサイン：撃つ・なでる・まわれ
4. Leap でグラフを回す：leap_sensor.py → 5007 に手のひらの位置 → brain が覚える → server.py に `/hand` → index.html が `dragYaw`/`dragPitch` を決める
5. 本番の位置で、カメラ（顔の近さ `NEAR_SIZE`・表情のしきい値）とマイクを調整する
6. 複数の AI 動画を brain から流す（上の「AI 動画」の章。ステップ4 と一緒がよい）
7. 展示用：全部を 1回で起動するバッチ、2台の PC での分担（送り先 IP の変数化、receiver を `0.0.0.0` で受ける、ファイアウォール）

## 気をつけること
- **Unity の `.meta` に注意**：`.fbx` が無い状態で Unity を開くと `.meta` が消され、置き直すと別の GUID になってプレハブとのつながりが切れる。fbx を置いてから開くか、消えた `.meta` は Git で戻す。
- **Leap 2台は Windows のカメラとしても数えられる。** Leap をつなぐと Web カメラの番号がずれる（Leap が 0・1番）。camera.py は名前で選ぶので、番号がずれても大丈夫。Leap をカメラとして開くと Leap のトラッキングが止まる原因になっている疑いあり。
- Leap のデータが止まる・0台になることがある。直し方：「サービス」→ UltraleapTracking を再起動（だめなら PC 再起動）。展示前に原因を調べ、自動でつなぎ直す仕組みを考えたい。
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
