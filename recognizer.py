"""Classify one recorded Russian fingerspelling attempt with Bukva."""

import argparse
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple, Union

import cv2
import numpy as np
import onnxruntime as ort


MODEL_PATH = Path(__file__).resolve().parent / "models" / "MobileNetV2_TSM.onnx"
NO_GESTURE = "no_event"
# Same class order and RGB normalization as the official ai-forever/bukva demo.
LABELS = (NO_GESTURE, *"ЁАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")
MEAN = np.array([123.675, 116.28, 103.53], dtype=np.float32)
STD = np.array([58.395, 57.12, 57.375], dtype=np.float32)
FRAME_SIZE = 224


@lru_cache(maxsize=1)
def _session() -> ort.InferenceSession:
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Веса Bukva не найдены: {MODEL_PATH}")
    return ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])


def _prepare_frame(frame: np.ndarray) -> np.ndarray:
    height, width = frame.shape[:2]
    ratio = FRAME_SIZE / max(height, width)
    scaled_width = max(1, round(width * ratio))
    scaled_height = max(1, round(height * ratio))
    resized = cv2.resize(frame, (scaled_width, scaled_height))
    top = (FRAME_SIZE - scaled_height) // 2
    left = (FRAME_SIZE - scaled_width) // 2
    square = np.full((FRAME_SIZE, FRAME_SIZE, 3), 114, dtype=np.uint8)
    square[top : top + scaled_height, left : left + scaled_width] = resized
    rgb = cv2.cvtColor(square, cv2.COLOR_BGR2RGB).astype(np.float32)
    return ((rgb - MEAN) / STD).transpose(2, 0, 1)


def _sample_clip(video_path: Path, sample_count: int) -> Optional[np.ndarray]:
    # Count readable frames because camera WebM files can lack a reliable frame count.
    capture = cv2.VideoCapture(str(video_path))
    try:
        frame_count = 0
        while capture.grab():
            frame_count += 1
    finally:
        capture.release()

    if frame_count < sample_count:
        return None

    # Pick the center of each equal time interval across the short attempt.
    positions = [((2 * i + 1) * frame_count) // (2 * sample_count) for i in range(sample_count)]
    frames = []
    capture = cv2.VideoCapture(str(video_path))
    try:
        for index in range(positions[-1] + 1):
            if not capture.grab():
                return None
            if index == positions[len(frames)]:
                ok, frame = capture.retrieve()
                if not ok:
                    return None
                frames.append(_prepare_frame(frame))
    finally:
        capture.release()

    return np.expand_dims(np.stack(frames), axis=0)


def predict_candidates(
    video_path: Union[str, Path, None], *, limit: int = 3
) -> List[Tuple[str, float]]:
    """Return up to limit Bukva labels and confidences, from strongest to weakest."""
    if not video_path or not Path(video_path).is_file():
        return [(NO_GESTURE, 0.0)]

    session = _session()
    model_input = session.get_inputs()[0]
    frames = _sample_clip(Path(video_path), model_input.shape[1])
    if frames is None:
        return [(NO_GESTURE, 0.0)]

    # The published ONNX model already applies softmax over its 34 classes.
    scores = session.run(None, {model_input.name: frames})[0].reshape(-1)
    if len(scores) != len(LABELS) or not np.all((0 <= scores) & (scores <= 1)):
        raise ValueError("Модель Bukva вернула недопустимые вероятности классов.")
    ranked = np.argsort(-scores, kind="stable")[:limit]
    return [(LABELS[index], float(scores[index])) for index in ranked]


def predict(video_path: Union[str, Path, None]) -> Tuple[str, float]:
    """Return Bukva's top label and confidence."""
    return predict_candidates(video_path)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Распознать одну букву РЖЯ в видеоклипе.")
    parser.add_argument("video_path", type=Path, help="Путь к короткому видео с одной буквой")
    letter, confidence = predict(parser.parse_args().video_path)
    print(f"{letter}\t{confidence:.4f}")
