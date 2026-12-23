#サブモニターの受付（brain の中で起動する。http://localhost:8000）
#  GET /state … コトハの気分と、おさら・食べている場面・コトハのからだ（今日のことば）・今日来てくれた人の数など（0.5秒ごとに読まれる）
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import threading
import json
import time

#継承(SimpleHTTPRequestHandlerの改造)
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/state":
            kotoha = self.server.kotoha
            memory = self.server.memory
            messages = list(memory.messages) #コトハのからだ＝今日食べたことば（古い順）

            data = {
                "affection": kotoha.affection,
                "tension": kotoha.tension,
                "energy": kotoha.energy,
                "fullness": kotoha.fullness,
                "state": kotoha.state,
                "sleep_time": kotoha.sleep_time,
                "time": kotoha.time,
                "today": len(messages),
                "people": memory.people,
                "messages": messages}
            data.update(self.server.meal.state(time.time())) #scene・scene_time・near・plate・eating・heard
            data.update(self.server.life.snapshot) #性格・記憶・経験（life.py の refresh）
            self.reply(200, data)

        else:
            super().do_GET() #継承元の能力

    def reply(self, code, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass

def start_monitor(kotoha, meal, memory, life):
    #受付を何人でも出せる版。1人だけの版だと、Chrome が先にあけておく空の接続で /state が止まる
    server = ThreadingHTTPServer(("localhost", 8000), Handler)
    server.daemon_threads = True #brain を止めたら、受付もいっしょに終わる
    server.kotoha = kotoha
    server.meal = meal
    server.memory = memory
    server.life = life
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print("サーバー起動：http://localhost:8000")
