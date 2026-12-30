"""
VXID + LiveKit: Real-time Speaker Verification

Verifies that the person speaking in a LiveKit room matches their
enrolled voiceprint. Language-agnostic — works in any language.

Requirements:
    pip install livekit-agents livekit-plugins-silero requests python-dotenv
"""

import os
import io
import wave
import asyncio
import logging
import requests
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    AutoSubscribe,
    JobContext,
    WorkerOptions,
    cli,
)
from livekit.plugins import silero

load_dotenv()
logger = logging.getLogger("vxid-verify")
logger.setLevel(logging.INFO)

VXID_API_KEY = os.getenv("VXID_API_KEY")
VXID_BASE_URL = os.getenv("VXID_BASE_URL", "https://vxid.dev")

# ── VXID Helper ─────────────────────────────────────────────────

class VXIDVerifier:
    """Thin wrapper around the VXID API — enroll and verify."""

    def __init__(self, api_key: str, base_url: str = "https://vxid.dev"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.headers = {"X-API-Key": api_key}

    def enroll(self, subject_id: str, audio_bytes: bytes, filename: str = "audio.wav") -> dict:
        """Enroll a voiceprint for a subject."""
        resp = requests.post(
            f"{self.base_url}/v1/enroll",
            headers=self.headers,
            files={"audio": (filename, audio_bytes, "audio/wav")},
            data={"subject_id": subject_id},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def verify(self, subject_id: str, audio_bytes: bytes, filename: str = "audio.wav") -> dict:
        """Verify a speaker against their enrolled voiceprint."""
        resp = requests.post(
            f"{self.base_url}/v1/verify",
            headers=self.headers,
            files={"audio": (filename, audio_bytes, "audio/wav")},
            data={"subject_id": subject_id},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()


vxid = VXIDVerifier(VXID_API_KEY, VXID_BASE_URL)
enrolled_subjects: set[str] = set()

# ── Audio buffer ────────────────────────────────────────────────

def frames_to_wav(frames: list[rtc.AudioFrame], sample_rate: int = 16000) -> bytes:
    """Convert LiveKit audio frames to a WAV byte buffer."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        for frame in frames:
            wf.writeframes(frame.data)
    return buf.getvalue()

# ── Agent entrypoint ────────────────────────────────────────────

async def entrypoint(ctx: JobContext):
    logger.info("VXID speaker verification agent started")

    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

    # Wait for a participant to join
    participant = await ctx.wait_for_participant()
    subject_id = participant.identity
    logger.info(f"Participant joined: {subject_id}")

    # Set up VAD to detect speech segments
    vad = silero.VAD.load()
    audio_stream = rtc.AudioStream(
        ctx.room.local_participant
        if participant.identity == ctx.room.local_participant.identity
        else participant
    )

    speech_frames: list[rtc.AudioFrame] = []
    collecting = False
    MIN_SPEECH_FRAMES = 80  # ~5 seconds at 16kHz / 1024 samples per frame

    async for event in vad.stream(audio_stream):
        if event.type == silero.VADEventType.START_OF_SPEECH:
            collecting = True
            speech_frames = []
            logger.debug("Speech started")

        elif event.type == silero.VADEventType.END_OF_SPEECH and collecting:
            collecting = False

            if len(speech_frames) < MIN_SPEECH_FRAMES:
                logger.debug(f"Speech too short ({len(speech_frames)} frames), skipping")
                continue

            wav_bytes = frames_to_wav(speech_frames)
            logger.info(f"Captured {len(speech_frames)} frames, sending to VXID...")

            try:
                if subject_id not in enrolled_subjects:
                    # First speech segment → enroll
                    result = vxid.enroll(subject_id, wav_bytes)
                    enrolled_subjects.add(subject_id)
                    logger.info(f"ENROLLED {subject_id}: {result}")
                else:
                    # Subsequent segments → verify
                    result = vxid.verify(subject_id, wav_bytes)
                    match = result.get("match", False)
                    score = result.get("score", 0)

                    if match:
                        logger.info(f"VERIFIED {subject_id}: score={score:.2f}")
                    else:
                        logger.warning(
                            f"MISMATCH for {subject_id}: score={score:.2f} — "
                            "speaker may not be the enrolled person!"
                        )
            except requests.RequestException as e:
                logger.error(f"VXID API error: {e}")

        if collecting and hasattr(event, "frames"):
            speech_frames.extend(event.frames)


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
