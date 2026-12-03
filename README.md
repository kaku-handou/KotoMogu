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

## 瞬き
通常時 -> プログラム制御
モーション時 -> モーション内臓

brainの状態により瞬き頻度、速度、ダブル瞬き確率などを調整することでコトハの緊張状態などを表す

## unityで最初にコトモグを表示させる方法
1. ""Unity を開く前に"" kotomogu3d.fbx を unity/Kotomogu/Assets/_Project/Models/ に置く
2. Unity Hub で unity/Kotomogu フォルダを追加して開く
3. Assets/Scenes/SampleScene をダブルクリックして開く

## unity 非アクティブ時の一時停止設定の解除
1. 上のメニューの Edit → Project Settings を開きます。
2. 左の一覧から Player を選びます。
3. Resolution and Presentation を開きます。
4. Run In Background にチェックを入れます。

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

## perception 担当者と決めること
- 送り方：UDP で JSON を送るか。ポート番号は何番か（Unity が 5005 を使っているので、それ以外）
- 出来事の名前："smile"、"pet"、"loud" など、どんな名前で送るか。events.py と variable.py の表にそろえる
- 送るタイミング：笑顔は「笑った瞬間に1回だけ」送るか、「笑っている間ずっと」送るか。これで variable.py の数字の大きさが変わります
- 顔の位置：コトハがその人のほうを向くために、顔の位置（x, y）をどのくらいの頻度で送れるか
- 声：話し始めた瞬間に知らせられるか（「きいてる…」の表示用）。言語（ja, en など）も送れるか
- ばいばい：「コトハばいばい」の判定は、perception がやるか、brain がことばを見てやるか