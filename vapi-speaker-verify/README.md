# VXID + Vapi: Speaker Verification for Voice AI Calls

Verify caller identity on Vapi voice agent calls using VXID voice biometrics.

## What This Does

A Vapi server URL handler that:
1. Receives call audio from Vapi's webhook
2. Verifies the caller's voiceprint with VXID
3. Returns verification status to your Vapi assistant

## Setup

```bash
npm install express multer node-fetch dotenv
```

Create `.env`:
```
VXID_API_KEY=your_vxid_api_key
PORT=3000
```

## Run

```bash
node server.js
```

## Use Cases

- Verify callers before AI assistants share sensitive information
- Detect caller identity changes mid-conversation
- Add biometric auth to Vapi-powered phone banking bots
