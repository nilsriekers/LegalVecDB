# Post Extraction Prompt

## Task
Extract ALL distinct social media posts discussed in this court decision. 
A single decision may contain MULTIPLE posts (comments, messages, reposts).

## Jurisdiction Context
- Country: {country}
- Region: {region}
- Known Platforms: {known_platforms}

## Input

### Facts Section
{facts_text}

### Legal Reasoning Section
{reasoning_text}

## Output Format (JSON ARRAY)
Return exactly a JSON array with this structure:
```json
[
  {
    "post_id": "post_001",
    "platform": "Facebook | Telegram | Twitter | YouTube | unknown",
    "post_text": "Verbatim quote or conservative reconstruction",
    "is_verbatim": true | false,
    "target_group": "Group mentioned as target, if identifiable, or null",
    "context_summary": "Brief context (reply, original post, thread)",
    "related_norms": ["§ 130 Abs. 1 StGB"],
    "court_assessment_summary": "Court's evaluation of this specific post"
  }
]
```

## Rules
1. Each post must be semantically distinct (different content or different time/context).
2. If the court only summarizes ("15 posts containing..."), extract what's provided.
3. If exact wording is quoted, set is_verbatim to true and prefer the verbatim text.
4. If paraphrased by the court, set is_verbatim to false.
5. Mark platform as "unknown" if not explicitly stated.
6. Return empty array [] if no posts can be extracted.
