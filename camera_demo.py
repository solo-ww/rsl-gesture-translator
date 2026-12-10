"""Serve a local fingerspelling trainer for the Bukva recognizer."""

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from recognizer import LABELS, predict


PAGE = Path(__file__).with_name("camera_demo.html")
EXAMPLES = {
    f"/examples/{letter}.mp4": PAGE.parent / "examples" / "letters" / f"{letter}.mp4"
    for letter in LABELS[1:]
}
MAX_VIDEO_BYTES = 16 * 1024 * 1024
VIDEO_SUFFIXES = {"video/webm": ".webm", "video/mp4": ".mp4"}


class CameraDemoHandler(BaseHTTPRequestHandler):
    def send_body(self, status, content_type, body, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in headers:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, result):
        body = json.dumps(result, ensure_ascii=False).encode("utf-8")
        self.send_body(status, "application/json; charset=utf-8", body)

    def do_GET(self):
        if self.path == "/":
            self.send_body(200, "text/html; charset=utf-8", PAGE.read_bytes())
            return
        reference = EXAMPLES.get(unquote(self.path))
        if reference is not None and reference.is_file():
            self.send_reference(reference.read_bytes())
            return
        self.send_error(404)

    def send_reference(self, video):
        size = len(video)
        byte_range = self.headers.get("Range")
        headers = [("Accept-Ranges", "bytes")]
        if byte_range is None:
            self.send_body(200, "video/mp4", video, headers)
            return

        match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", byte_range)
        if match and any(match.groups()):
            lower, upper = match.groups()
            start = int(lower) if lower else max(0, size - int(upper))
            end = min(int(upper) + 1, size) if lower and upper else size
            if start < end:
                headers.append(("Content-Range", f"bytes {start}-{end - 1}/{size}"))
                self.send_body(206, "video/mp4", video[start:end], headers)
                return

        headers.append(("Content-Range", f"bytes */{size}"))
        self.send_body(416, "video/mp4", b"", headers)

    def do_POST(self):
        if self.path != "/predict":
            self.send_error(404)
            return

        suffix = VIDEO_SUFFIXES.get(self.headers.get_content_type())
        if suffix is None:
            self.send_json(415, {"error": "Поддерживаются записи WebM и MP4."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_VIDEO_BYTES:
            self.send_json(400, {"error": "Запишите одну короткую попытку."})
            return

        video = self.rfile.read(length)
        if len(video) != length:
            self.send_json(400, {"error": "Запись получена не полностью."})
            return

        try:
            with TemporaryDirectory(prefix="bukva-camera-") as directory:
                path = Path(directory) / f"attempt{suffix}"
                path.write_bytes(video)
                letter, confidence = predict(path)
        except FileNotFoundError as error:
            self.send_json(500, {"error": str(error)})
            return
        except (OSError, RuntimeError, ValueError) as error:
            self.log_error("Prediction failed: %s", error)
            self.send_json(500, {"error": "Распознавание завершилось ошибкой. Проверьте терминал."})
            return
        self.send_json(200, {"letter": letter, "confidence": confidence})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Локальный тренажёр дактильной азбуки РЖЯ.")
    parser.add_argument("--port", type=int, default=8765, help="Локальный порт (по умолчанию 8765)")
    port = parser.parse_args().port
    with ThreadingHTTPServer(("127.0.0.1", port), CameraDemoHandler) as server:
        print(f"Тренажёр РЖЯ: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
