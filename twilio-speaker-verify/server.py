"""
VXID + Twilio: Real-time Caller Verification

Answers a Twilio Voice call, streams audio via WebSocket,
captures speech, and verifies the caller against their VXID voiceprint.

Requirements:
    pip install flask twilio requests python-dotenv

Usage:
    python server.py
    # Then expose via ngrok: ngrok http 5000
    # Set your Twilio number webhook to https://your-ngrok-url/voice
"""

import os
import io
import wave
import json
import base64
import logging
import requests
from threading import Thread
from dotenv import load_dotenv
from flask import Flask, request, Response
from twilio.twiml.voice_response import VoiceResponse, Connect

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vxid-twilio")

app = Flask(__name__)

VXID_API_KEY = os.getenv("VXID_API_KEY")
VXID_BASE_URL = os.getenv("VXID_BASE_URL", "https://vxid.dev")
SERVER_URL = os.getenv("SERVER_URL", "http://localhost:5000")

# ── VXID Helper ─────────────────────────────────────────────────

def vxid_enroll(subject_id: str, audio_bytes: bytes) -> dict:
    """Enroll a voiceprint."""
    resp = requests.post(
        f"{VXID_BASE_URL}/v1/enroll",
        headers={"X-API-Key": VXID_API_KEY},
        files={"audio": ("call.wav", audio_bytes, "audio/wav")},
        data={"subject_id": subject_id},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def vxid_verify(subject_id: str, audio_bytes: bytes) -> dict:
    """Verify a speaker against their enrolled voiceprint."""
    resp = requests.post(
        f"{VXID_BASE_URL}/v1/verify",
        headers={"X-API-Key": VXID_API_KEY},
        files={"audio": ("call.wav", audio_bytes, "audio/wav")},
        data={"subject_id": subject_id},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def mulaw_to_wav(mulaw_chunks: list[bytes], sample_rate: int = 8000) -> bytes:
    """Convert mu-law audio chunks to WAV format."""
    import audioop
    raw_pcm = b"".join(mulaw_chunks)
    pcm = audioop.ulaw2lin(raw_pcm, 2)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


# ── Twilio Voice webhook ────────────────────────────────────────

@app.route("/voice", methods=["POST"])
def voice():
    """Handle incoming Twilio Voice call — start media stream."""
    caller = request.form.get("From", "unknown")
    logger.info(f"Incoming call from {caller}")

    response = VoiceResponse()
    response.say("Please speak naturally for a few seconds so we can verify your identity.")
    response.pause(length=1)

    connect = Connect()
    stream = connect.stream(url=f"wss://{request.host}/stream")
    stream.parameter(name="caller", value=caller)
    response.append(connect)

    response.say("Thank you. Your identity has been checked.")
    response.hangup()

    return Response(str(response), mimetype="text/xml")


# ── WebSocket media stream ──────────────────────────────────────

# For production, use a proper WebSocket server (e.g., FastAPI + websockets).
# This simplified version collects audio chunks and verifies after the call.

audio_buffers: dict[str, list[bytes]] = {}


@app.route("/stream-status", methods=["POST"])
def stream_status():
    """Called by Twilio when the stream starts/stops."""
    data = request.get_json(force=True)
    event = data.get("event")
    stream_sid = data.get("streamSid", "")

    if event == "connected":
        logger.info(f"Stream connected: {stream_sid}")
        audio_buffers[stream_sid] = []

    elif event == "media":
        payload = data.get("media", {}).get("payload", "")
        if payload and stream_sid in audio_buffers:
            audio_buffers[stream_sid].append(base64.b64decode(payload))

    elif event == "stop":
        logger.info(f"Stream stopped: {stream_sid}")
        chunks = audio_buffers.pop(stream_sid, [])
        if chunks:
            # Verify in background thread
            caller = data.get("start", {}).get("customParameters", {}).get("caller", "unknown")
            Thread(target=_verify_caller, args=(caller, chunks)).start()

    return "", 204


def _verify_caller(caller: str, chunks: list[bytes]):
    """Background verification after audio collection."""
    try:
        wav_bytes = mulaw_to_wav(chunks)
        subject_id = caller.replace("+", "").replace(" ", "")

        # Try verify first; if not enrolled, enroll
        try:
            result = vxid_verify(subject_id, wav_bytes)
            match = result.get("match", False)
            score = result.get("score", 0)
            logger.info(f"VERIFY {caller}: match={match}, score={score:.2f}")
        except requests.HTTPError as e:
            if e.response.status_code == 404:
                result = vxid_enroll(subject_id, wav_bytes)
                logger.info(f"ENROLLED {caller}: {result}")
            else:
                raise
    except Exception as e:
        logger.error(f"Verification failed for {caller}: {e}")


# ── Standalone verification endpoint ────────────────────────────

@app.route("/verify-audio", methods=["POST"])
def verify_audio():
    """
    Direct audio verification endpoint (non-Twilio).
    POST with multipart: subject_id + audio file.
    """
    subject_id = request.form.get("subject_id")
    audio = request.files.get("audio")

    if not subject_id or not audio:
        return {"error": "subject_id and audio file required"}, 400

    audio_bytes = audio.read()

    try:
        result = vxid_verify(subject_id, audio_bytes)
        return result
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            result = vxid_enroll(subject_id, audio_bytes)
            return {"enrolled": True, **result}
        return {"error": str(e)}, 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
