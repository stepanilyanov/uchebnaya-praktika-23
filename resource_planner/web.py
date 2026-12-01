"""Небольшой HTTP-интерфейс чтения для проверки мониторинга и балансировки."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
from .core import calculate


def make_handler(input_path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                result = calculate(json.loads(Path(input_path).read_text(encoding="utf-8")))
            except (OSError, ValueError):
                self.send_error(503, "Input unavailable")
                return
            if self.path == "/health":
                body = json.dumps({"status": "ok", "instance": os.environ.get("INSTANCE_ID", "local")}).encode()
                kind = "application/json"
            elif self.path in ("/", "/plan"):
                body = json.dumps(result, ensure_ascii=False).encode()
                kind = "application/json; charset=utf-8"
            elif self.path == "/metrics":
                body = ("# TYPE planner_proposed gauge\n"
                        f"planner_proposed {result['summary']['proposed']}\n"
                        "# TYPE planner_deferred gauge\n"
                        f"planner_deferred {result['summary']['deferred']}\n"
                        "# TYPE planner_model_energy_kwh gauge\n"
                        f"planner_model_energy_kwh {result['summary']['model_energy_kwh']}\n").encode()
                kind = "text/plain; version=0.0.4"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Instance-ID", os.environ.get("INSTANCE_ID", "local"))
            self.end_headers()
            self.wfile.write(body)
    return Handler


def serve(input_path, port):
    host = os.environ.get("PLANNER_BIND", "127.0.0.1")
    print(f"Planner listening on {host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), make_handler(input_path)).serve_forever()
