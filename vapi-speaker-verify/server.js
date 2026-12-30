/**
 * VXID + Vapi: Speaker Verification Server
 *
 * Webhook handler for Vapi voice agent calls.
 * Receives audio, verifies speaker identity with VXID,
 * returns results to your Vapi assistant.
 *
 * Requirements:
 *   npm install express multer node-fetch@2 form-data dotenv
 *
 * Usage:
 *   node server.js
 *   # Set your Vapi assistant's server URL to https://your-server/vapi/webhook
 */

require("dotenv").config();
const express = require("express");
const multer = require("multer");
const fetch = require("node-fetch");
const FormData = require("form-data");
const fs = require("fs");
const path = require("path");

const app = express();
app.use(express.json());

const upload = multer({ dest: "/tmp/vxid-uploads/" });

const VXID_API_KEY = process.env.VXID_API_KEY;
const VXID_BASE_URL = process.env.VXID_BASE_URL || "https://vxid.dev";
const PORT = process.env.PORT || 3000;

// ── VXID Helper ─────────────────────────────────────────────────

async function vxidRequest(endpoint, subjectId, audioBuffer, filename = "audio.wav") {
  const form = new FormData();
  form.append("subject_id", subjectId);
  form.append("audio", audioBuffer, { filename, contentType: "audio/wav" });

  const resp = await fetch(`${VXID_BASE_URL}/v1/${endpoint}`, {
    method: "POST",
    headers: { "X-API-Key": VXID_API_KEY },
    body: form,
  });

  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`VXID ${endpoint} failed (${resp.status}): ${text}`);
  }

  return resp.json();
}

// ── Verification endpoint ───────────────────────────────────────

/**
 * POST /verify
 * Body: multipart with subject_id and audio file
 * Returns: { match, score, enrolled }
 */
app.post("/verify", upload.single("audio"), async (req, res) => {
  const subjectId = req.body.subject_id;
  const audioFile = req.file;

  if (!subjectId || !audioFile) {
    return res.status(400).json({ error: "subject_id and audio file required" });
  }

  const audioBuffer = fs.readFileSync(audioFile.path);

  try {
    // Try verify first
    const result = await vxidRequest("verify", subjectId, audioBuffer);
    console.log(`VERIFY ${subjectId}: match=${result.match}, score=${result.score}`);

    // Clean up temp file
    fs.unlinkSync(audioFile.path);

    return res.json(result);
  } catch (err) {
    // If not enrolled, enroll first
    if (err.message.includes("404")) {
      try {
        const result = await vxidRequest("enroll", subjectId, audioBuffer);
        console.log(`ENROLLED ${subjectId}`);
        fs.unlinkSync(audioFile.path);
        return res.json({ enrolled: true, ...result });
      } catch (enrollErr) {
        fs.unlinkSync(audioFile.path);
        return res.status(500).json({ error: enrollErr.message });
      }
    }

    fs.unlinkSync(audioFile.path);
    return res.status(500).json({ error: err.message });
  }
});

// ── Vapi webhook handler ────────────────────────────────────────

/**
 * POST /vapi/webhook
 * Handles Vapi server URL events.
 *
 * In your Vapi assistant config, add a function called "verify_speaker"
 * that your assistant can call to trigger verification.
 */
app.post("/vapi/webhook", async (req, res) => {
  const { message } = req.body;

  if (!message) {
    return res.status(400).json({ error: "No message in request" });
  }

  switch (message.type) {
    case "function-call": {
      const { functionCall } = message;

      if (functionCall.name === "verify_speaker") {
        const { subject_id, audio_url } = functionCall.parameters;

        if (!subject_id) {
          return res.json({
            result: "I need a subject ID to verify. Please provide one.",
          });
        }

        // If audio_url is provided, fetch and verify
        if (audio_url) {
          try {
            const audioResp = await fetch(audio_url);
            const audioBuffer = await audioResp.buffer();
            const result = await vxidRequest("verify", subject_id, audioBuffer);

            const status = result.match
              ? `Identity verified. Confidence: ${(result.score * 100).toFixed(0)}%.`
              : `Identity NOT verified. The speaker does not match the enrolled voiceprint.`;

            return res.json({ result: status });
          } catch (err) {
            return res.json({
              result: `Verification failed: ${err.message}`,
            });
          }
        }

        return res.json({
          result:
            "Voice verification is available. The caller's audio will be checked against their enrolled voiceprint.",
        });
      }

      return res.json({ result: "Unknown function" });
    }

    case "end-of-call-report": {
      console.log("Call ended:", message.call?.id);
      return res.status(204).send();
    }

    default:
      return res.status(204).send();
  }
});

// ── Health check ────────────────────────────────────────────────

app.get("/health", (req, res) => {
  res.json({ status: "ok", service: "vxid-vapi-verify" });
});

app.listen(PORT, () => {
  console.log(`VXID + Vapi verification server running on port ${PORT}`);
  console.log(`Vapi webhook URL: http://localhost:${PORT}/vapi/webhook`);
  console.log(`Direct verify: POST http://localhost:${PORT}/verify`);
});
