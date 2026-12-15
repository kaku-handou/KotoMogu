# KOTOHA｜食语兽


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

## unityで最初にコトモグを表示させる方法
1. ""Unity を開く前に"" kotomogu3d.fbx を unity/Kotomogu/Assets/_Project/Models/ に置く
2. Unity Hub で unity/Kotomogu フォルダを追加して開く
3. Assets/Scenes/SampleScene をダブルクリックして開く

## 起動方法
pythonフォルダで、PowerShellの窓を4つ開いて、上から順に動かす（pythonは .venv\Scripts\python.exe）
1. python -m brain.llm
2. python -m brain.brain
3. python -m perception.eyes　（顔と手。iPhoneのカメラを使うときは先にCamo Studioを起動しておく）
4. python -m perception.voice　（声）
- サブモニター：brainの起動後に http://localhost:8000/monitor/
- カメラが見えているか確かめる：python -m perception.camera

## unity 非アクティブ時の一時停止設定の解除
1. 上のメニューの Edit → Project Settings を開きます。
2. 左の一覧から Player を選びます。
3. Resolution and Presentation を開きます。
4. Run In Background にチェックを入れます。

## python仮想環境導入手順
0. ver3.11が入っているか確認
1. pythonフォルダでcmd
2. python -m venv .venv 仮想環境を作る
3. .venv\Scripts\activate 有効化

## ライブラリインストール
python -m pip install --upgrade pip
pip install -r ..\requirements.txt

# 進捗管理

## brain
- [x] 変数によって通常行動を変える機能
- [x] 変数によって命令行動を変える機能
- [ ] 状況によって変数を変える機能(お腹すいてるとエネルギー下がる)
- [ ] 鳴き声の設定
- [ ] 瞬き
- [ ] 首の向き

## face
- [x] 顔の距離を測る
- [x] 表情がわかる
- 顔を記憶する機能は使わないことにした
- [x] ファイルをperception/face.pyに移す

## hand
- [x] steamからultraleap geminiをインストール
- [x] vscode2026 installerからwindows11 sdkをインストール
- [x] 一番近い人の手を特定する
- [x] google基本ジェスチャーを認識可能にする
- [x] jsonでbrainに送信する
- [x] brainが受信して変数が変わる
- [ ] brainが受信してコトハが動く
- [ ] 画像学習(ピストル)
- [ ] ハンドジェスチャー(kotoha用)
- [ ] ハンドジェスチャー(motitor用)
- [ ] brainとの接続
- [ ] variableとの接続
- 本番はデュアルディスプレイにするからカーソルの範囲を変える必要がある
詳しくはclaudeの"LeapMotion"チャットで"ステップ 1-8-3：縦置きのモニターでカーソルを動かす"を検索

リープモーションで行く
バージョンはそのままの状態で、LeapBridge.exeを使わずにpythonで自作する

## voice
- [x] voiceから届いたメッセージをspeechに変えてbrainに渡す
- [x] 特定のワードが届いたら、特定のモーションを起こす
- [x] LLMの分析を裏で進め、変数を増減させて返信を考える
- [x] 変数を反映させる

## network
unity, 手の認識, 顔認識, 声認識, 脳をすべてひとつのpcで動かすとかなり熱を帯びてしまって途中で止まる可能性が高い。だから、このパソコンはunity, このパソコンは手の認識のように役割分担して、pcをlanポートでつないで通信させる。

## やることリスト
今日
- 瞬きが出来るかどうか
- 変数によって行動が変わる

明日
- マイクテスト
