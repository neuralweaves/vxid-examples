# VXID + LiveKit: Speaker Verification for Voice Agents

Verify that the person speaking in a LiveKit room is who they claim to be — in real time, in any language.

## What This Does

1. Captures audio from a LiveKit room participant
2. Enrolls their voiceprint with VXID (first interaction)
3. Verifies their identity on subsequent interactions
4. Logs match/no-match results in real time

## Setup

```bash
pip install livekit-agents livekit-plugins-silero requests python-dotenv
```

Create `.env`:
```
VXID_API_KEY=your_vxid_api_key
LIVEKIT_URL=wss://your-livekit-server.com
LIVEKIT_API_KEY=your_livekit_key
LIVEKIT_API_SECRET=your_livekit_secret
```

## Run

```bash
python agent.py
```

## How It Works

The agent listens for speech in the LiveKit room using Silero VAD (Voice Activity Detection). When a participant speaks for 5+ seconds, it captures the audio and sends it to VXID:

- **First time:** Enrolls the participant's voiceprint
- **Every time after:** Verifies the speaker against the enrolled voiceprint
- **If mismatch:** Logs a warning — the person speaking isn't who enrolled

## Use Cases

- **Interview proctoring:** Verify the interviewee is the same person throughout
- **Call center:** Confirm caller identity without security questions
- **Telehealth:** Verify the patient before the consultation
- **Education:** Confirm student identity during online exams
