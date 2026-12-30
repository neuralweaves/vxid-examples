# VXID Voice Identity — Integration Examples

Add real-time speaker verification to your voice agents in minutes.

**VXID** is a voice biometrics API that verifies *who is speaking* — not what they say. Language-agnostic. 5 seconds. Two API calls.

## Examples

| Framework | Use Case | Code |
|-----------|----------|------|
| [LiveKit](./livekit-speaker-verify/) | Verify participants in a LiveKit voice agent | Python |
| [Twilio](./twilio-speaker-verify/) | Verify callers on Twilio Voice calls | Python |
| [Pipecat](./pipecat-speaker-verify/) | Add speaker verification to a Pipecat pipeline | Python |
| [Vapi](./vapi-speaker-verify/) | Verify callers on Vapi voice agent calls | Node.js |
| [Browser](./browser-demo/) | In-browser voice enrollment and verification | HTML/JS |

## How VXID Works

```
┌─────────────┐    5 sec audio     ┌──────────┐    192-D voiceprint
│  Your App   │ ──────────────────▶│   VXID   │ ──────────────────▶ Stored
│  (any lang) │                    │   API    │    (irreversible)
└─────────────┘                    └──────────┘

┌─────────────┐    5 sec audio     ┌──────────┐    match: true/false
│ Same person │ ──────────────────▶│   VXID   │ ──────────────────▶ score: 0.87
│ speaks again│                    │   API    │
└─────────────┘                    └──────────┘
```

**Two endpoints:**
- `POST /v1/enroll` — Register a voiceprint (5 sec of speech)
- `POST /v1/verify` — Compare against enrolled voiceprint

**Any audio format:** WAV, MP3, OGG, FLAC, WebM, M4A
**Any language:** Measures vocal tract physics, not speech content
**Privacy:** Audio is never stored. Only the irreversible voiceprint vector is kept.

## Quick Start

1. Sign up at [vxid.dev/dashboard](https://vxid.dev/dashboard)
2. Create an API key
3. Pick an example and run it

## Pricing

$0.02 per verification. No monthly fee. No minimum commitment.

## Links

- **Website:** [vxid.dev](https://vxid.dev)
- **API Docs:** [vxid.dev/documentation](https://vxid.dev/documentation)
- **Dashboard:** [vxid.dev/dashboard](https://vxid.dev/dashboard)
- **Privacy Policy:** [vxid.dev/privacy](https://vxid.dev/privacy)

## License

MIT — use these examples however you like.
