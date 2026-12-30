# VXID + Twilio: Caller Verification on Phone Calls

Verify who is actually on the phone — not just what number they're calling from. Works in any language, on any phone.

## What This Does

1. Answers an incoming Twilio Voice call
2. Streams real-time audio via WebSocket
3. Captures the first 5 seconds of speech
4. Verifies the caller's voiceprint with VXID
5. Returns match/no-match to your application

## Setup

```bash
pip install flask twilio requests python-dotenv
```

Create `.env`:
```
VXID_API_KEY=your_vxid_api_key
TWILIO_ACCOUNT_SID=your_twilio_sid
TWILIO_AUTH_TOKEN=your_twilio_token
SERVER_URL=https://your-server.ngrok.io
```

## Run

```bash
# Start the server
python server.py

# In another terminal, expose via ngrok
ngrok http 5000
```

Configure your Twilio number's webhook to point to `https://your-ngrok-url/voice`.

## Use Cases

- **Banking IVR:** Verify the caller before processing account changes
- **Telecom support:** Confirm subscriber identity before SIM swaps
- **Insurance claims:** Verify claimant identity over the phone
- **Remittance cash-out:** Confirm recipient identity before releasing funds
