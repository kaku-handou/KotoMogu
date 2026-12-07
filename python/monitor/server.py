from http.server import HTTPServer, SimpleHTTPRequestHandler
import  threading
import json
from dataclasses import asdict
from functools import partial
from pathlib import Path

#継承(SimpleHTTPRequestHandlerの改造)
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/state":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()

            kotoha = self.server.kotoha

            face = kotoha.face_position
            data = {
                "affection": kotoha.affection,
                "tension": kotoha.tension,
                "energy": kotoha.energy,
                "fullness": kotoha.fullness,
                "state": kotoha.state,
                "sleep_time": kotoha.sleep_time,
                "time": kotoha.time,
                "face_position": asdict(face) if face is not None else None,
            }
            
            body = json.dumps(data)
            self.wfile.write(body.encode("utf-8"))

        else:
            super().do_GET() #継承元の能力

    def log_message(self, format, *args):
        pass

def start_monitor(kotoha):
    handler = partial(Handler, directory=str(Path(__file__).resolve().parent))
    server = HTTPServer(("127.0.0.1", 8000), handler)
    server.kotoha = kotoha
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print("サーバー起動：http://localhost:8000")
    return server
