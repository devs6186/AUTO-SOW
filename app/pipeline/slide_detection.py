"""Detect slide-change frames in a video using scene-change detection."""
import logging
from pathlib import Path

from config import settings

logger = logging.getLogger("app.pipeline.slide_detection")


def detect_slide_frames(
    video_path: str,
    output_dir: str,
    max_frames: int | None = None,
) -> list[str]:
    """
    Detect and extract frames where a significant scene change occurs
    (e.g. presenter switches slides).

    Uses histogram difference between consecutive sampled frames as a
    lightweight proxy for slide changes.

    Returns:
        List of paths to extracted slide-change frames.
    """
    try:
        import cv2  # type: ignore[import]
        import numpy as np  # type: ignore[import]
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python and numpy are required. Run: pip install opencv-python numpy"
        ) from exc

    if max_frames is None:
        max_frames = settings.max_frames_per_recording

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    sample_interval = max(1, int(fps))          # 1 frame per second

    prev_hist = None
    saved: list[str] = []
    frame_idx = 0
    threshold = settings.scene_change_threshold

    while len(saved) < max_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, frame = cap.read()
        if not ok:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        cv2.normalize(hist, hist)

        if prev_hist is not None:
            diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA) * 100
            if diff >= threshold:
                ts_sec = frame_idx / fps
                fname = out_dir / f"slide_{len(saved):04d}_{ts_sec:.1f}s.jpg"
                cv2.imwrite(str(fname), frame)
                saved.append(str(fname))
                logger.debug("Slide change at %.1fs (diff=%.1f)", ts_sec, diff)

        prev_hist = hist
        frame_idx += sample_interval

    cap.release()
    logger.info("Detected %d slide frames in %s", len(saved), video_path)
    return sorted(saved)
