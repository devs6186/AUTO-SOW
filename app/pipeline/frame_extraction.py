"""Extract frames from a video at regular intervals using OpenCV."""
import logging
from pathlib import Path

logger = logging.getLogger("app.pipeline.frame_extraction")


def extract_frames(
    video_path: str,
    output_dir: str,
    max_frames: int = 50,
) -> list[str]:
    """
    Sample up to *max_frames* evenly-spaced frames from *video_path*.

    Returns:
        Sorted list of saved frame file paths.
    """
    try:
        import cv2  # type: ignore[import]
    except ImportError as exc:
        raise RuntimeError(
            "opencv-python is not installed. Run: pip install opencv-python"
        ) from exc

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

    if total_frames <= 0:
        cap.release()
        return []

    step = max(1, total_frames // max_frames)
    frame_numbers = list(range(0, total_frames, step))[:max_frames]

    saved: list[str] = []
    for idx in frame_numbers:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            continue
        ts_sec = idx / fps
        fname = out_dir / f"frame_{idx:06d}_{ts_sec:.1f}s.jpg"
        cv2.imwrite(str(fname), frame)
        saved.append(str(fname))

    cap.release()
    logger.info("Extracted %d frames from %s → %s", len(saved), video_path, output_dir)
    return sorted(saved)
