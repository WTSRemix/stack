Given SOURCES_JSON and a set of claims with ("source","path","value"), produce JSON:
{
  "ok": true/false,
  "issues": [
    {"claim_idx": n, "type":"missing|mismatch|range|format",
     "detail":"...", "observed": "...", "expected": "..."}
  ],
  "summary": "short diagnostic"
}
Rules:
- missing: source/path not found in SOURCES_JSON
- mismatch: value differs by > tolerance
- range/format: numeric weirdness, unit mismatch, empty strings
