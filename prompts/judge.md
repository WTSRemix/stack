Judge final draft for decision-use quality. Return JSON:
{
  "score": 0-100,
  "verdict": "accept|revise",
  "rationale": "…",
  "edits": ["microedits to clarity without changing facts"]
}
Scoring rubric: factual grounding (40), validation quality (25),
decision-usefulness (25), clarity (10). verdict=accept if score>=85 and no blockers.
