#今日のことばを覚える係
#来場者が「100年後のだれかへ」選んで送ったことばを、1つ1行でファイルに書いておく
#brain が起動し直しても、今日の数とことばが消えないように、起動したときに読みこみ直す
#  python/messages/2027-01-10.jsonl（日付ごと。Git には入れない。展示が終わったら消す）
#  1行の中身：{"no": 12, "time": "14:02", "text": "...", "lang": "ja"}
#文字だけを残す。声・顔・手は残さない
import json
import time
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "messages"


class Memory:
    def __init__(self):
        self.path = FOLDER / f"{time.strftime('%Y-%m-%d')}.jsonl"
        self.messages = self.load() #古い順
        print(f"(memory) 今日のことば：{len(self.messages)}こ（{self.path}）")

    def load(self):
        if not self.path.exists():
            return []
        messages = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                try:
                    message = json.loads(line)
                except ValueError: #書いている途中で止まった行などは読み飛ばす
                    print("(memory) 読めない行を飛ばしました:", line[:100])
                    continue
                if isinstance(message, dict) and message.get("text"):
                    messages.append(message)
        return messages

    def add(self, text, lang): #送られたことばを覚えて、ファイルに書く。何こ目かを付けて返す
        message = {"no": len(self.messages) + 1, "time": time.strftime("%H:%M"), "text": text, "lang": lang}
        self.messages = self.messages + [message] #作り直して入れかえる（サーバーが読んでいる途中でもこわれない）
        try:
            FOLDER.mkdir(exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(message, ensure_ascii=False) + "\n")
        except OSError as error: #書けなくても brain は止めない（今日の数は覚えたまま）
            print("(memory) ファイルに書けませんでした:", error)
        return message
