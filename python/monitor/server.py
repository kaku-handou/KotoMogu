#サブモニターの受付（brain の中で起動する。http://localhost:8000）
#  GET  /state    … コトハの気分と、旅立ちの場面・今日のことばなど（0.5秒ごとに読まれる）
#  POST /command  … モニターのボタン {"action": "start" | "send" | "cancel"}（始める・送る・やめる）
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import threading
import queue
import json
import time

ACTIONS = {"start", "send", "cancel"}
commands = queue.Queue() #ボタンの合図。受付（別の糸）が入れて、brain が 0.1秒ごとに取り出す

#継承(SimpleHTTPRequestHandlerの改造)
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/state":
            kotoha = self.server.kotoha
            messages = list(self.server.memory.messages) #今日のことば（古い順）

            data = {
                "affection": kotoha.affection,
                "tension": kotoha.tension,
                "energy": kotoha.energy,
                "fullness": kotoha.fullness,
                "state": kotoha.state,
                "sleep_time": kotoha.sleep_time,
                "time": kotoha.time,
                "today": len(messages),
                "messages": messages}
            data.update(self.server.journey.state(time.time())) #scene・scene_time・draft・sent・near・heard
            self.reply(200, data)

        else:
            super().do_GET() #継承元の能力

    def do_POST(self):
        if self.path != "/command":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            action = json.loads(self.rfile.read(length) or b"{}").get("action")
        except (ValueError, AttributeError): #読めない・形がちがう
            action = None
        if action not in ACTIONS:
            self.reply(400, {"ok": False})
            return
        commands.put(action)
        self.reply(200, {"ok": True})

    def reply(self, code, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass

def take_commands(): #届いたボタンの合図を全部取り出す
    actions = []
    while True:
        try:
            actions.append(commands.get_nowait())
        except queue.Empty:
            return actions

def start_monitor(kotoha, journey, memory):
    #受付を何人でも出せる版。1人だけの版だと、Chrome が先にあけておく空の接続で /state が止まる
    server = ThreadingHTTPServer(("localhost", 8000), Handler)
    server.daemon_threads = True #brain を止めたら、受付もいっしょに終わる
    server.kotoha = kotoha
    server.journey = journey
    server.memory = memory
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print("サーバー起動：http://localhost:8000")
