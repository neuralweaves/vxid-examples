"""
VXID + Pipecat: Speaker Verification Processor

A Pipecat FrameProcessor that verifies speaker identity using VXID.
Drop it into any Pipecat pipeline to add voice biometric verification.

Requirements:
    pip install pipecat-ai requests python-dotenv
"""

import os
import io
import wave
import logging
import requests
from dotenv import load_dotenv
from pipecat.frames.frames import AudioRawFrame, Frame, SystemFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

load_dotenv()
logger = logging.getLogger("vxid-pipecat")

VXID_API_KEY = os.getenv("VXID_API_KEY")
VXID_BASE_URL = os.getenv("VXID_BASE_URL", "https://vxid.dev")

# ── Verification result frame ──────────────────────────────────

class VXIDVerificationFrame(SystemFrame):
    """Emitted downstream when VXID returns a verification result."""

    def __init__(self, subject_id: str, match: bool, score: float, enrolled: bool = False):
        super().__init__()
        self.subject_id = subject_id
        self.match = match
        self.score = score
        self.enrolled = enrolled

    def __str__(self):
        if self.enrolled:
            return f"VXIDVerification(subject={self.subject_id}, enrolled=True)"
        return f"VXIDVerification(subject={self.subject_id}, match={self.match}, score={self.score:.2f})"


# ── VXID Processor ─────────────────────────────────────────────

class VXIDVerifyProcessor(FrameProcessor):
    """
    Pipecat processor that buffers audio and verifies speaker identity.

    Usage:
        pipeline = Pipeline([
            transport.input(),
            vxid_verifier,         # ← add here
            stt,
            llm,
            tts,
            transport.output(),
        ])
    """

    def __init__(
        self,
        subject_id: str,
        api_key: str = VXID_API_KEY,
        base_url: str = VXID_BASE_URL,
        buffer_seconds: float = 5.0,
        sample_rate: int = 16000,
        verify_interval: float = 30.0,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.subject_id = subject_id
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.buffer_seconds = buffer_seconds
        self.sample_rate = sample_rate
        self.verify_interval = verify_interval

        self._audio_buffer: list[bytes] = []
        self._buffer_samples = 0
        self._target_samples = int(buffer_seconds * sample_rate)
        self._enrolled = False
        self._last_verify_samples = 0
        self._total_samples = 0

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if isinstance(frame, AudioRawFrame):
            self._audio_buffer.append(frame.audio)
            num_samples = len(frame.audio) // 2  # 16-bit = 2 bytes per sample
            self._buffer_samples += num_samples
            self._total_samples += num_samples

            # Check if we have enough audio
            if self._buffer_samples >= self._target_samples:
                # Only verify periodically after enrollment
                samples_since_last = self._total_samples - self._last_verify_samples
                interval_samples = int(self.verify_interval * self.sample_rate)

                if not self._enrolled or samples_since_last >= interval_samples:
                    await self._run_verification()
                    self._last_verify_samples = self._total_samples

                # Keep only the last buffer_seconds of audio
                self._trim_buffer()

        # Always pass the frame through — VXID is a tap, not a gate
        await self.push_frame(frame, direction)

    async def _run_verification(self):
        """Send buffered audio to VXID for enrollment or verification."""
        wav_bytes = self._buffer_to_wav()

        try:
            if not self._enrolled:
                result = self._api_call("enroll", wav_bytes)
                self._enrolled = True
                verification = VXIDVerificationFrame(
                    subject_id=self.subject_id,
                    match=True,
                    score=1.0,
                    enrolled=True,
                )
                logger.info(f"Enrolled {self.subject_id}")
            else:
                result = self._api_call("verify", wav_bytes)
                match = result.get("match", False)
                score = result.get("score", 0.0)
                verification = VXIDVerificationFrame(
                    subject_id=self.subject_id,
                    match=match,
                    score=score,
                )
                status = "MATCH" if match else "MISMATCH"
                logger.info(f"{status} for {self.subject_id}: score={score:.2f}")

            await self.push_frame(verification)

        except Exception as e:
            logger.error(f"VXID error: {e}")

    def _api_call(self, endpoint: str, wav_bytes: bytes) -> dict:
        """Make an API call to VXID."""
        resp = requests.post(
            f"{self.base_url}/v1/{endpoint}",
            headers={"X-API-Key": self.api_key},
            files={"audio": ("audio.wav", wav_bytes, "audio/wav")},
            data={"subject_id": self.subject_id},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def _buffer_to_wav(self) -> bytes:
        """Convert the audio buffer to WAV format."""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(b"".join(self._audio_buffer))
        return buf.getvalue()

    def _trim_buffer(self):
        """Keep only the last buffer_seconds of audio."""
        total = b"".join(self._audio_buffer)
        keep_bytes = self._target_samples * 2  # 16-bit
        if len(total) > keep_bytes:
            total = total[-keep_bytes:]
        self._audio_buffer = [total]
        self._buffer_samples = len(total) // 2


# ── Example usage ──────────────────────────────────────────────

if __name__ == "__main__":
    print("""
VXID Pipecat Processor — Example Usage:

    from vxid_processor import VXIDVerifyProcessor

    # Create the processor
    vxid_verifier = VXIDVerifyProcessor(
        subject_id="caller_12345",
        buffer_seconds=5.0,      # Capture 5 seconds for verification
        verify_interval=30.0,    # Re-verify every 30 seconds
    )

    # Add to your Pipecat pipeline
    pipeline = Pipeline([
        transport.input(),
        vxid_verifier,           # ← Speaker verification happens here
        stt,                     # Speech-to-text continues normally
        llm,
        tts,
        transport.output(),
    ])

The processor:
- Passes all audio frames through unchanged (it's a tap, not a gate)
- Enrolls the speaker on first sufficient audio
- Verifies periodically (default: every 30 seconds)
- Emits VXIDVerificationFrame downstream for your app to handle
""")
