# Social Media Case Verification Prompt

## Task
Determine whether this German court decision concerns **online or social-media-based 
user-generated content**, as opposed to offline speech or traditional media.

## Jurisdiction Context
- Country: {country}
- Region: {region}
- Language: {language}

## Input

### Court Metadata
- Court: {court}
- Date: {date}
- ECLI/Docket: {ecli}

### Detected Norms
{norms_list}

### Facts Section (Sachverhalt)
{facts_text}

## Output Format (STRICT JSON)
Return exactly this JSON structure with no additional text:
```json
{
  "is_social_media_case": true | false,
  "confidence": 0.0-1.0,
  "overall_platforms": ["Facebook", "Telegram", "unknown"],
  "reasoning": "Brief explanation (1-2 sentences)"
}
```

## Rules
- Mark as TRUE only if the speech occurred on internet platforms, social media, 
  messaging apps, or online forums.
- Exclude: newspaper articles, TV broadcasts, in-person statements, physical media.
- If uncertain, set confidence below 0.7.
- Platform "unknown" is acceptable if the text describes online speech without 
  naming the platform.
