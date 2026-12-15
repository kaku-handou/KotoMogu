from http.server import HTTPServer, SimpleHTTPRequestHandler
import  threading
import json

#継承(SimpleHTTPRequestHandlerの改造)
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/state":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()

            kotoha = self.server.kotoha

            data = {
                "affection": kotoha.affection,
                "tension": kotoha.tension,
                "energy": kotoha.energy,
                "fullness": kotoha.fullness,
                "state": kotoha.state,
                "sleep_time": kotoha.sleep_time,
                "time": kotoha.time,
                "diary": kotoha.diary}
            
            body = json.dumps(data)
            self.wfile.write(body.encode("utf-8"))

        else:
            super().do_GET() #継承元の能力

    def log_message(self, format, *args):
        pass

def start_monitor(kotoha):
    server = HTTPServer(("localhost", 8000), Handler)
    server.kotoha = kotoha
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print("サーバー起動：http://localhost:8000")