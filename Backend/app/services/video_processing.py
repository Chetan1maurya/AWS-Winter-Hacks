import subprocess
import tempfile
import time
from pathlib import Path
from typing import Callable, Optional
from uuid import UUID

from app.ai.base import AIProvider, VideoFrameInput
from app.core.exceptions import VideoProcessingError
from app.core.logging import get_logger, recipe_id_ctx
from app.models.recipe import RecipeRecord, RecipeStatus
from app.services.recipe_service import RecipeService
from app.services.storage import StorageService
from app.services.transcribe import TranscribeService

logger = get_logger(__name__)

_VIDEO_EXTENSIONS = {"mp4", "mov"}


def _format_timestamp(seconds: int) -> str:
    mins, secs = divmod(max(0, seconds), 60)
    return f"{mins:02d}:{secs:02d}"


def extract_keyframes_ffmpeg(
    video_path: str,
    output_dir: str,
    *,
    max_frames: int = 6,
    interval_seconds: int = 15,
) -> list[VideoFrameInput]:
    """Extract evenly spaced JPEG keyframes from a video using FFmpeg."""
    out_pattern = str(Path(output_dir) / "frame_%03d.jpg")
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        video_path,
        "-vf",
        f"fps=1/{interval_seconds}",
        "-frames:v",
        str(max_frames),
        "-q:v",
        "3",
        out_pattern,
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except FileNotFoundError as exc:
        raise VideoProcessingError("FFmpeg binary is not installed or not on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise VideoProcessingError("FFmpeg frame extraction timed out.") from exc

    if proc.returncode != 0:
        logger.error("FFmpeg failed", extra={"returncode": proc.returncode})
        raise VideoProcessingError("FFmpeg failed to extract video frames.")

    frame_files = sorted(Path(output_dir).glob("frame_*.jpg"))
    frames: list[VideoFrameInput] = []
    for idx, frame_path in enumerate(frame_files):
        frames.append(
            VideoFrameInput(
                timestamp=_format_timestamp(idx * interval_seconds),
                format="jpeg",
                data=frame_path.read_bytes(),
            )
        )
    return frames


class VideoProcessingService:
    """
    Orchestrates the end-to-end background recipe generation workflow:
    S3 download -> Whisper transcription -> FFmpeg keyframes -> AIProvider -> Repository.
    """

    def __init__(
        self,
        *,
        recipe_service: RecipeService,
        storage_service: StorageService,
        transcribe_service: TranscribeService,
        ai_provider: AIProvider,
        frame_extractor: Callable[[str, str], list[VideoFrameInput]] = extract_keyframes_ffmpeg,
        poll_interval_seconds: float = 2.0,
        max_wait_seconds: float = 600.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self._recipe_service = recipe_service
        self._storage_service = storage_service
        self._transcribe_service = transcribe_service
        self._ai_provider = ai_provider
        self._frame_extractor = frame_extractor
        self._poll_interval = poll_interval_seconds
        self._max_wait = max_wait_seconds
        self._sleep = sleep_fn

    def _run_transcription(self, recipe: RecipeRecord) -> tuple[Optional[str], str]:
        job_name = self._transcribe_service.start_transcription_job(
            recipe_id=recipe.recipe_id,
            video_s3_key=recipe.video_s3_key,
            language=recipe.language,
        )

        elapsed = 0.0
        while True:
            job_status = self._transcribe_service.get_job_status(job_name)
            if job_status.status == "COMPLETED":
                if not job_status.transcript_s3_key:
                    raise VideoProcessingError("Transcription completed without a transcript key.")
                transcript_json = self._transcribe_service.get_transcription_json(
                    job_status.transcript_s3_key
                )
                transcripts = transcript_json.get("results", {}).get("transcripts", [])
                text = transcripts[0].get("transcript", "") if transcripts else ""
                return job_status.transcript_s3_key, text

            if job_status.status == "FAILED":
                raise VideoProcessingError(
                    job_status.failure_reason or "Transcription job failed."
                )

            if elapsed >= self._max_wait:
                raise VideoProcessingError("Transcription job timed out.")

            self._sleep(self._poll_interval)
            elapsed += self._poll_interval

    def process_recipe(self, recipe_id: UUID) -> RecipeRecord:
        """Execute full multimodal recipe extraction and update recipe status at each stage."""
        token = recipe_id_ctx.set(str(recipe_id))
        try:
            recipe = self._recipe_service._repository.get(recipe_id)
            if not recipe:
                raise VideoProcessingError(f"Recipe '{recipe_id}' not found for processing.")

            # Stage 1: Transcribing
            self._recipe_service.advance_status(recipe_id, RecipeStatus.TRANSCRIBING)
            transcript_s3_key, transcript_text = self._run_transcription(recipe)

            # Stage 2: Analyzing (download media & extract video keyframes)
            self._recipe_service.advance_status(recipe_id, RecipeStatus.ANALYZING)
            ext = (
                recipe.video_s3_key.rsplit(".", 1)[-1].lower()
                if "." in recipe.video_s3_key
                else ""
            )
            frames: list[VideoFrameInput] = []
            with tempfile.TemporaryDirectory() as tmp_dir:
                if ext in _VIDEO_EXTENSIONS:
                    local_media = str(Path(tmp_dir) / f"input.{ext}")
                    self._storage_service.download_file(recipe.video_s3_key, local_media)
                    frames_dir = Path(tmp_dir) / "frames"
                    frames_dir.mkdir(parents=True, exist_ok=True)
                    frames = self._frame_extractor(local_media, str(frames_dir))

            # Stage 3: Generating structured recipe via injected AIProvider
            self._recipe_service.advance_status(recipe_id, RecipeStatus.GENERATING)
            generated = self._ai_provider.generate_structured_recipe(
                recipe_name=recipe.recipe_name,
                cook_name=recipe.cook_name,
                language=str(recipe.language),
                transcript_text=transcript_text,
                frames=frames,
            )

            # Stage 4: Save structured recipe & transition to REVIEW
            return self._recipe_service.save_generated_recipe(
                recipe_id,
                generated=generated,
                transcript_s3_key=transcript_s3_key,
                transcript_text=transcript_text,
            )
        except Exception as exc:
            logger.exception(
                "Recipe processing pipeline failed",
                extra={"recipe_id": str(recipe_id), "ai_provider": self._ai_provider.provider_name},
            )
            self._recipe_service.mark_failed(
                recipe_id,
                str(exc) or "Unexpected error during recipe processing.",
            )
            raise
        finally:
            recipe_id_ctx.reset(token)
