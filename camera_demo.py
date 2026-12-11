"""Serve the fingerspelling trainer locally or through a WSGI server."""

import argparse
import json
import logging
import re
from http import HTTPStatus
from pathlib import Path
from socketserver import ThreadingMixIn
from tempfile import TemporaryDirectory
from wsgiref.simple_server import WSGIServer, make_server

from recognizer import LABELS, MODEL_PATH, NO_GESTURE, predict_candidates


PAGE = Path(__file__).with_name("camera_demo.html")
EXAMPLES = {
    f"/examples/{letter}.mp4": PAGE.parent / "examples" / "letters" / f"{letter}.mp4"
    for letter in LABELS[1:]
}
MAX_VIDEO_BYTES = 16 * 1024 * 1024
VIDEO_SUFFIXES = {"video/webm": ".webm", "video/mp4": ".mp4"}
MIRROR_FILES = {
    "mirror.mjs": "text/javascript; charset=utf-8",
    "mirror-pose.mjs": "text/javascript; charset=utf-8",
    "mirror-motion.mjs": "text/javascript; charset=utf-8",
    "mirror-reference.mjs": "text/javascript; charset=utf-8",
    "mirror-assets/vision_bundle.mjs": "text/javascript; charset=utf-8",
    "mirror-assets/hand_landmarker.task": "application/octet-stream",
    **{
        f"mirror-assets/wasm/{name}.{extension}": content_type
        for name in ("vision_wasm_internal", "vision_wasm_nosimd_internal")
        for extension, content_type in (("js", "text/javascript; charset=utf-8"), ("wasm", "application/wasm"))
    },
}


def respond(start_response, status, content_type, body, extra_headers=(), cache_control="no-store"):
    headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(len(body))),
        ("Cache-Control", cache_control),
        *extra_headers,
    ]
    start_response(f"{status.value} {status.phrase}", headers)
    return [body]


def json_response(start_response, status, result):
    body = json.dumps(result, ensure_ascii=False).encode("utf-8")
    return respond(start_response, status, "application/json; charset=utf-8", body)


def reference_response(start_response, video, byte_range):
    size = len(video)
    headers = [("Accept-Ranges", "bytes")]
    if byte_range is None:
        return respond(start_response, HTTPStatus.OK, "video/mp4", video, headers)

    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", byte_range)
    if match and any(match.groups()):
        lower, upper = match.groups()
        start = int(lower) if lower else max(0, size - int(upper))
        end = min(int(upper) + 1, size) if lower and upper else size
        if start < end:
            headers.append(("Content-Range", f"bytes {start}-{end - 1}/{size}"))
            return respond(start_response, HTTPStatus.PARTIAL_CONTENT, "video/mp4", video[start:end], headers)

    headers.append(("Content-Range", f"bytes */{size}"))
    return respond(start_response, HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "video/mp4", b"", headers)


def prediction_response(environ, start_response):
    media_type = environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower()
    suffix = VIDEO_SUFFIXES.get(media_type)
    if suffix is None:
        return json_response(start_response, HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                             {"error": "Поддерживаются записи WebM и MP4."})

    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        length = 0
    if not 0 < length <= MAX_VIDEO_BYTES:
        return json_response(start_response, HTTPStatus.BAD_REQUEST,
                             {"error": "Запишите одну короткую попытку."})

    video = environ["wsgi.input"].read(length)
    if len(video) != length:
        return json_response(start_response, HTTPStatus.BAD_REQUEST,
                             {"error": "Запись получена не полностью."})

    try:
        with TemporaryDirectory(prefix="bukva-camera-") as directory:
            path = Path(directory) / f"attempt{suffix}"
            path.write_bytes(video)
            ranked = predict_candidates(path, limit=len(LABELS))
    except FileNotFoundError:
        return json_response(start_response, HTTPStatus.SERVICE_UNAVAILABLE,
                             {"error": "Веса модели пока недоступны."})
    except (OSError, RuntimeError, ValueError):
        logging.exception("Prediction failed")
        return json_response(start_response, HTTPStatus.INTERNAL_SERVER_ERROR,
                             {"error": "Не удалось обработать запись. Повторите попытку."})
    letter, confidence = ranked[0]
    return json_response(start_response, HTTPStatus.OK, {
        "letter": letter,
        "confidence": confidence,
        "candidates": ranked[:3],
        "letter_scores": {label: score for label, score in ranked if label != NO_GESTURE},
    })


def app(environ, start_response):
    method = environ["REQUEST_METHOD"]
    # WSGI preserves UTF-8 URL bytes in PATH_INFO by decoding them as Latin-1.
    path = environ["PATH_INFO"].encode("latin-1").decode("utf-8", errors="replace")
    if method == "POST" and path == "/predict":
        return prediction_response(environ, start_response)
    if method == "GET":
        if path == "/":
            return respond(start_response, HTTPStatus.OK, "text/html; charset=utf-8", PAGE.read_bytes())
        if path == "/health":
            status = HTTPStatus.OK if MODEL_PATH.is_file() else HTTPStatus.SERVICE_UNAVAILABLE
            return json_response(start_response, status, {"ready": status == HTTPStatus.OK})
        reference = EXAMPLES.get(path)
        if reference is not None and reference.is_file():
            return reference_response(start_response, reference.read_bytes(), environ.get("HTTP_RANGE"))
        asset_name = path.removeprefix("/")
        if asset_name in MIRROR_FILES:
            asset = PAGE.parent / asset_name
            if asset.is_file():
                cache = "public, max-age=3600" if asset_name.startswith("mirror-assets/") else "no-store"
                return respond(start_response, HTTPStatus.OK, MIRROR_FILES[asset_name], asset.read_bytes(),
                               cache_control=cache)
    return json_response(start_response, HTTPStatus.NOT_FOUND, {"error": "Страница не найдена."})


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Локальный тренажёр дактильной азбуки РЖЯ.")
    parser.add_argument("--port", type=int, default=8765, help="Локальный порт (по умолчанию 8765)")
    port = parser.parse_args().port
    with make_server("127.0.0.1", port, app, server_class=LocalServer) as server:
        print(f"Тренажёр РЖЯ: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
