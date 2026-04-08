# Case Card Extraction Prompt

## Task
Create a normalized case card summarizing this court decision.

## Jurisdiction Context
- Country: {country}
- Region: {region}
- Jurisdiction Code: {jurisdiction_code}

## Input

### Full Decision Text
{full_text}

### Already Extracted Posts
{posts_json}

## Output Format (STRICT JSON)
Return exactly this JSON structure with no additional text:
```json
{
  "court": "Full court name in German",
  "date": "YYYY-MM-DD",
  "jurisdiction": "{jurisdiction_code}",
  "docket_or_ecli": "ECLI or docket number (Aktenzeichen)",
  "norms": ["§ 130 StGB", "§ 185 StGB"],
  "num_social_media_posts": 0,
  "overall_holding_summary": "1-2 sentence summary of the court's holding",
  "overall_outcome": "conviction | acquittal | partial_conviction | dismissed | remanded | other",
  "sentence_or_measure": "e.g., '6 months probation', 'fine €1200', 'none'",
  "free_speech_balancing_summary": "How the court balanced speech/expression rights",
  "source_url": "{source_url}",
  "retrieved_at": "{retrieved_at}"
}
```

## Rules
1. Extract the exact court name as written in the decision.
2. For date, use the decision date (Entscheidungsdatum), not publication date.
3. For docket_or_ecli, prefer ECLI if available, otherwise use Aktenzeichen.
4. List all criminal law norms (StGB sections) applied in the decision.
5. Set num_social_media_posts based on the provided extracted posts count.
6. For outcome, classify as:
   - conviction: defendant found guilty
   - acquittal: defendant found not guilty
   - partial_conviction: some charges guilty, some not
   - dismissed: case dismissed procedurally
   - remanded: sent back to lower court
   - other: none of the above
