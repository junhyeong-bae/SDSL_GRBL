"""Run the Probe Station LAN interface on the equipment PC."""
import argparse
from concurrent.futures import Future, TimeoutError
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
import json
import mimetypes
import os
from pathlib import Path
from queue import Empty, Full, Queue
import secrets
import shutil
import signal
import subprocess
import sys
from time import monotonic
from urllib.parse import unquote, urlsplit

CORE_REVISION = "505ae56673da781d5a59e798ef454321548213f4"
STATIC = Path(__file__).resolve().parent / "static"
STATIC_FILES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
LAN_NETWORKS = ("10.", "192.168.")
IDLE_TIMEOUT = 20


class Api:
    def __init__(self, controls, token, host):
        self.controls = controls
        self.token = f"Bearer {token}"
        self.host = host
        self.pending = Queue(maxsize=32)
        self.last_contact = None

    def call(self, operation, payload):
        answer = Future()
        self.pending.put_nowait((answer, operation, payload))
        try:
            return answer.result(timeout=5)
        except TimeoutError:
            answer.cancel()
            raise

    def tick(self):
        if self.last_contact is not None and monotonic() - self.last_contact > IDLE_TIMEOUT:
            self.last_contact = None
            self.controls.disarm()
        for _ in range(8):
            try:
                answer, operation, payload = self.pending.get_nowait()
            except Empty:
                break
            if not answer.set_running_or_notify_cancel():
                continue
            try:
                self.last_contact = monotonic()
                if operation == "field":
                    self.controls.set_field(payload.get("name"), payload.get("value"))
                elif operation == "action":
                    self.controls.action(payload.get("name"), payload.get("confirmed"))
                elif operation == "disarm":
                    self.controls.disarm()
                    self.last_contact = None
                elif operation == "file":
                    answer.set_result(self.controls.files().get(payload))
                    continue
                answer.set_result(self.controls.state())
            except Exception as exc:
                answer.set_exception(exc)


class Server(ThreadingHTTPServer):
    request_queue_size = 8

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(8)
        return connection, address


class Handler(BaseHTTPRequestHandler):
    def headers_for(self, status, kind, size, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()

    def send_bytes(self, status, kind, body):
        self.headers_for(status, kind, len(body))
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send_bytes(status, "application/json; charset=utf-8",
                        json.dumps(data, ensure_ascii=False).encode())

    def valid_host(self):
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        return host == self.server.api.host and (origin is None or origin == f"http://{host}")

    def authorized(self):
        supplied = self.headers.get("Authorization", "").encode()
        return secrets.compare_digest(supplied, self.server.api.token.encode())

    def do_GET(self):
        self.route(False)

    def do_POST(self):
        self.route(True)

    def route(self, post):
        if not self.valid_host():
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "서버 주소로 직접 접속하세요."})
            return
        path = urlsplit(self.path).path
        if not post and path in STATIC_FILES:
            asset = STATIC / STATIC_FILES[path]
            self.send_bytes(HTTPStatus.OK, mimetypes.guess_type(asset)[0], asset.read_bytes())
            return
        if not self.authorized():
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "터미널에 표시된 접속 키를 입력하세요."})
            return
        try:
            if not post and path == "/api/state":
                result = self.server.api.call("state", None)
            elif not post and path.startswith("/api/files/"):
                name = unquote(path.removeprefix("/api/files/"))
                result = self.server.api.call("file", name)
                if result is None:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "저장된 파일을 찾을 수 없습니다."})
                    return
                with result.open("rb") as source:
                    self.headers_for(HTTPStatus.OK, "application/octet-stream",
                                     os.fstat(source.fileno()).st_size, result.name)
                    shutil.copyfileobj(source, self.wfile)
                return
            elif post and path == "/api/disarm":
                result = self.server.api.call("disarm", None)
            elif post and path in ("/api/field", "/api/action"):
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("JSON 요청이 필요합니다.")
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 2048:
                    raise ValueError("요청 크기를 확인하세요.")
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict) or not isinstance(payload.get("name"), str):
                    raise ValueError("요청 형식이 올바르지 않습니다.")
                result = self.server.api.call(path.split("/")[-1], payload)
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "요청한 경로가 없습니다."})
                return
        except ValueError as exc:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except (TimeoutError, Full):
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "제어 서버가 응답하지 않습니다."})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            print(f"Control request failed: {exc}", file=sys.stderr)
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "서버 콘솔을 확인하세요."})
        else:
            self.send_json(HTTPStatus.OK, result)

    def log_message(self, *_args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True, help="Pinned Probe Station Git checkout")
    parser.add_argument("--listen", default="127.0.0.1", help="PC IPv4 address")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--mock", action="store_true", help="Use simulation adapters only")
    args = parser.parse_args()
    try:
        address = IPv4Address(args.listen)
    except ValueError:
        parser.error("--listen must be an IPv4 address")
    lan = args.listen.startswith(LAN_NETWORKS) or (
        address.packed[0] == 172 and 16 <= address.packed[1] <= 31
    )
    if not (address.is_loopback or lan) or not 1024 <= args.port <= 65535:
        parser.error("Use localhost or the equipment PC's private LAN address and an unprivileged port")
    if not args.mock and sys.platform != "win32":
        parser.error("Real hardware mode runs on the Windows equipment PC")
    core = args.core.resolve()
    revision = subprocess.check_output(["git", "-C", str(core), "rev-parse", "HEAD"], text=True).strip()
    if revision != CORE_REVISION:
        parser.error(f"Probe Station core must be checked out at {CORE_REVISION}")
    if subprocess.check_output(
        ["git", "-C", str(core), "status", "--porcelain", "--untracked-files=no"], text=True
    ).strip():
        parser.error("Use a dedicated core checkout with no tracked modifications")
    sys.path.insert(0, str(core / "src"))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from threading import Thread
    from PySide6.QtCore import QTimer
    from probe_station.app import build_application
    from control import Controls

    application, window = build_application(test_backend=args.mock)
    application.setQuitOnLastWindowClosed(False)
    controls = Controls(window)
    token = secrets.token_urlsafe(24)
    host = f"{args.listen}:{args.port}"
    with Server((args.listen, args.port), Handler) as server:
        server.api = Api(controls, token, host)
        timer = QTimer()
        timer.timeout.connect(server.api.tick)
        timer.start(30)
        shutdown = QTimer()

        def finish():
            if window.close():
                application.quit()

        def stop(*_args):
            if not shutdown.isActive():
                controls.disarm()
                timer.stop()
                shutdown.start(300)

        shutdown.timeout.connect(finish)
        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print(f"{'MOCK' if args.mock else 'REAL'}  http://{host}\n접속 키: {token}", flush=True)
        try:
            return application.exec()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    sys.exit(main())
