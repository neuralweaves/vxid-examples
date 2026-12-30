# VXID + Pipecat: Speaker Verification in AI Pipelines

Add speaker identity verification as a processor in your Pipecat voice agent pipeline.

## What This Does

Adds a `VXIDVerifier` processor to your Pipecat pipeline that:
1. Listens for audio frames in the pipeline
2. Buffers 5 seconds of speech
3. Verifies the speaker against their VXID voiceprint
4. Emits verification events downstream

## Setup

```bash
pip install pipecat-ai requests python-dotenv
```

Create `.env`:
```
VXID_API_KEY=your_vxid_api_key
```

## Run

```bash
python pipeline.py
```

## Use Cases

- Voice agent authentication before accessing sensitive data
- Continuous identity monitoring during AI-assisted calls
- Speaker change detection in multi-party conversations
