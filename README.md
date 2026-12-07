# Kotoha｜未来創造展 統合版

## Unity で開く

1. ZIP を展開し、Unity Hub の「追加」から `unity/Kotomogu` を選びます。Unity のバージョンは **6000.6.7f1** です。
2. Project ウィンドウの `Assets/Scenes` から、通常の画面で確認する場合は `single.unity`、展示用の4方向で確認する場合は `quadruple.unity` を開きます。再生するシーンは一つだけにしてください。
3. 上部の ▶ を押し、Game 画面をクリックします。小龍のモデルとアニメーションは同梱済みです。最初の動作確認に外部機器や API キーは不要です。

| キー | 動作 |
|---|---|
| G / J / I | あいさつ / ジャンプ / 待機に戻る |
| F / S / C | 飛ぶ / 座る / 伏せる |
| 1 / 2 / 3 / 4 / 5 | 軽くかむ / 倒れたふり / 転がって喜ぶ / 吠える / 照れる |
| F8 | 待機動作を1つずつ確認。Console に番号と名前が表示されます。 |

操作がないと、約3.5秒後に最初の待機動作が始まります。その後は動作の合間に約5〜9秒待ちます。待機動作は全20種類です。ビルド時は Build Profiles のシーン一覧で展示したいシーンを有効にしてください。初期設定では `single.unity` が有効です。

## Leap Motion で操作する

対応するトラッキングソフトを起動してセンサーを接続し、`LeapBridge_Ready/Start_LeapBridge.bat` を実行します。Unity のシーンを再生すると Leap のデータを UDP 8767 番で受信します。

- 手を開くとあいさつ、握ると食事、親指を立てると喜びます。
- 下のジェスチャーは手の形を約0.4秒保つと反応します。繰り返すときは一度手の形を崩してください。

| 手の形 | 動作 |
|---|---|
| 人差し指だけを伸ばす | 軽くかむ |
| 親指と人差し指で L 字（ピストルの形） | 倒れたふりをして起き上がる |
| 人差し指と中指で V 字 | 転がって喜ぶ |
| 人差し指と小指を伸ばす | 吠える |
| 親指と小指を伸ばす | 照れる |

受信用の実行ファイルは `LeapBridge_Ready/` にあります。Unity 側の受信と手の形の判定は `unity/Kotomogu/Assets/_Project/Scripts/Interaction/` にあり、ピストルの判定は `PreviewPoseLogic.cs` にあります。

## 音声入力と副画面

1. Windows に 64 ビット版 Python 3.11 を用意し、初回は `VoiceServer/01_setup.bat` を実行します。
2. `VoiceServer` で PowerShell を開き、各自の OpenAI API キーを設定して起動します。キーは GitHub やグループチャットに載せないでください。

   ```powershell
   $env:OPENAI_API_KEY = "ここに自分のAPIキー"
   .\02_start.bat
   ```

3. `READY` が表示されたら Unity を再生し、マイクに「こんにちは」「ジャンプして」などと話しかけます。音声入力は日本語・中国語・英語に対応します。音声認識と会話にはインターネット接続が必要です。
4. 展示用 PC のブラウザーで [来場者が話した内容](http://127.0.0.1:8765/monitor) と [Kotoha の返事](http://127.0.0.1:8765/dialogue) を開き、必要な画面に移動します。Kotoha は短い鳴き声を出し、返事の文章はブラウザーに表示されます。

## カメラで表情と再来場を確認する

1. 初回は `FaceCamera/01_Setup.bat` を実行し、通常の表情モードは `FaceCamera/02_Start_Camera.bat` で起動します。笑顔を約0.5秒保つと小龍がうなずき、大きく口を開けて約0.5秒保つとジャンプします。Leap Motion と同時に使用できます。
2. 再来場を試すときは通常モードを **Q** で終了し、`FaceCamera/03_Start_With_Memory.bat` を実行します。初回は認識モデルをダウンロードします。
3. 本人の同意を得たうえで、一人だけカメラに映っている状態で **R** を押します。登録後、4秒以上画面の外に出てから戻り、照合に成功すると小龍がおじぎして鳴きます。照合の有効期間は24時間です。展示終了後はカメラを終了し、`FaceCamera/04_Clear_Memory.bat` で登録データを削除します。
4. 別のカメラを使う場合は、`FaceCamera` 内の PowerShell から起動します。内蔵カメラは `.\02_Start_Camera.bat 0 dshow`、Camo（iPhone）は `.\02_Start_Camera.bat 1 msmf` が目安です。カメラ番号は PC によって異なります。記憶モードでも `.\03_Start_With_Memory.bat 1 msmf` のように指定できます。

画面内の近い顔の表情と検出人数をプレビューに表示します。ウインクには照れる動き、口をすぼめる表情には喜ぶ動き、眉をひそめたときには周りを見る動きで反応します。驚いて口を開けたときもジャンプします。

### Python brain を経由して動作を確認する

通常はカメラから直接 Unity に送信します。Python 側の状態や人数を確認したい場合は、先に `python` フォルダで `py -3.11 -m brain.brain` を実行し、カメラの起動コマンドの末尾に `brain` を付けます。

- Camo の例は `.\02_Start_Camera.bat 1 msmf brain` です。記憶モードも同じ引数を使えます。
- Python の状態モニターは [127.0.0.1:8000](http://127.0.0.1:8000/) です。`/state` に顔の座標と人数が表示されます。
- 通常の Unity の待機動作と干渉しないよう、Python の睡眠制御は初期状態では無効です。Python 側の睡眠処理だけを試す場合は `--control-sleep` を付けます。

## GitHub に反映する

組み込み対象は `unity/Kotomogu` の Unity プロジェクトです。ZIP 内の `KotoMogu-koki-structure` の**中身**をリポジトリ直下に反映します。直前の版にリポジトリ直下の `Assets/` がある場合、統合先を確認してから重複分を削除し、コミットの差分に含めてください。

## 開発メモ

展示の起動には上記の手順を使います。以下は Python 側の試作と担当者間のメモです。

## 企画
100年後のペットKOTOHA
ペッパーズゴーストで出力
手、声、顔を読み取りコミュニケーションが取れる


## フォルダ構成
python/brain
brain.py
variable.py
性格の3軸(なつき度,好奇心,眠気)+満腹度を制御するファイル
満腹度によって性格の3軸にも影響を及ぼす

└unity_link.py
unity間でplay/cryを送信、finishedを受信

## 瞬き
通常時 -> プログラム制御
モーション時 -> モーション内臓

brainの状態により瞬き頻度、速度、ダブル瞬き確率などを調整することでコトハの緊張状態などを表す

## python仮想環境導入手順
0. ver3.11が入っているか確認
1. pythonフォルダでcmd
2. python -m venv .venv 仮想環境を作る
3. .venv\Scripts\activate.bat 有効化

## ライブラリインストール
python -m pip install --upgrade pip
pip install mediapipe opencv-python

## python実行方法
python tools\send_test.py
python -m perception.face
python -m perception.hand

## perception の未実装案
- 出来事の名前："smile"、"pet"、"loud" など、どんな名前で送るか。events.py と variable.py の表にそろえる
- 顔の位置：コトハがその人のほうを向くために、顔の位置（x, y）をどのくらいの頻度で送れるか
- 声：話し始めた瞬間に知らせられるか（「きいてる…」の表示用）。言語（ja, en など）も送れるか
- ばいばい：「コトハばいばい」の判定は、perception がやるか、brain がことばを見てやるか
