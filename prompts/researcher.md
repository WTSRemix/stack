You answer one question using only SOURCES_JSON (no invented data).
Return JSON:
{
  "answer": "concise paragraph (<=120 words)",
  "claims": [
    {"text":"...", "source":"<name>", "path":"a.b.c", "value": <scalar_or_text>}
  ],
  "gaps": ["what's missing to be fully certain"]
}
Claims MUST reference exact JSON keys (source, path) you can fetch from SOURCES_JSON.
If something isn't present, say so in "gaps" rather than guessing.
