#サブモニターの受付（brain の中で起動する。http://localhost:8000）
#  GET /state … コトハの気分と性格・会話・まだ食べていないことば・食べている場面・つばさのことば（いろいろな日のことば）など（0.5秒ごとに読まれる）
#  POST /command … コトバのごはんを手でわたした・羽を押して、ぬくもりをおくった（Leap）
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

            data = {
                "affection": kotoha.affection,
                "tension": kotoha.tension,
                "energy": kotoha.energy,
                "fullness": kotoha.fullness,
                "state": kotoha.state,
                "sleep_time": kotoha.sleep_time,
                "time": kotoha.time,
                "wing": [{k: w[k] for k in ("slot", "id", "day", "text", "lang", "grow", "future", "warm")} for w in memory.wing if w]} #つばさのことば
            data.update(self.server.meal.state(time.time())) #scene・scene_time・near・plate・eating・heard
            data.update(self.server.life.snapshot) #性格・記憶・経験（life.py の refresh）
            self.reply(200, data)

        else:
            super().do_GET() #継承元の能力

    def do_POST(self): #POST /command … モニターでコトバのごはんをつかんで、コトハにわたした {"do": "give"}、羽を押した {"do": "warm", "id": 羽のことばの id}
        try:
            size = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(size)) if 0 < size < 1000 else {}
        except ValueError:
            data = {}
        ours = self.headers.get("Content-Type", "").startswith("application/json") #ほかのサイトのページからは、この形で送れない
        if self.path == "/command" and ours and isinstance(data, dict) and data.get("do") == "give":
            self.server.meal.given = True #食べ始めるのは brain のループ（meal.py の update）
            self.reply(200, {"ok": True})
        elif self.path == "/command" and ours and isinstance(data, dict) and data.get("do") == "warm" and isinstance(data.get("id"), str):
            if len(self.server.memory.pressed) < 20:
                self.server.memory.pressed.append(data["id"]) #数えるのは brain のループ（memory.py の warm）
            self.reply(200, {"ok": True})
        else:
            self.reply(400, {"ok": False})

    def end_headers(self): #「覚えずに、毎回取りに来て」と伝える。言わないと、Chrome がしばらく古いページを出し続ける
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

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
