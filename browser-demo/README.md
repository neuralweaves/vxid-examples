# VXID Browser Demo: Voice Enrollment & Verification

A single HTML page that demonstrates VXID voice biometrics in the browser. No backend needed — calls the VXID API directly.

## What This Does

1. Records 5 seconds of speech from the microphone
2. Enrolls the voiceprint with VXID
3. Records again to verify
4. Shows match/no-match with confidence score

## Run

Just open `index.html` in a browser. Enter your VXID API key and go.

Or serve it:
```bash
npx serve .
# Open http://localhost:3000
```

## Note

This demo sends the API key from the browser — fine for testing, not for production. In production, proxy the VXID calls through your backend.
