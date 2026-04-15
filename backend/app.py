from flask import Flask, jsonify
from flask_cors import CORS
import os
import re
import json
import unicodedata
import requests
from dotenv import dotenv_values

app = Flask(__name__)
CORS(app)

config = dotenv_values(".env")

YOUTUBE_API_KEY = config.get("YOUTUBE_API_KEY") or os.getenv("YOUTUBE_API_KEY")
GEMINI_API_KEY  = config.get("GEMINI_API_KEY")  or os.getenv("GEMINI_API_KEY")

YOUTUBE_SEARCH_URL   = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_COMMENTS_URL = "https://www.googleapis.com/youtube/v3/commentThreads"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
)

# basic spam / noise filters
def is_mostly_repeated_chars(text: str, threshold: float = 0.65) -> bool:
    body = text.replace(" ", "")
    if not body:
        return True

    freq = {}
    for ch in body:
        freq[ch] = freq.get(ch, 0) + 1

    # catches stuff like "aaaaaaa" or "!!!!!"
    return max(freq.values()) / len(body) >= threshold


def normalise_for_dedup(text: str) -> str:
    t = text.lower()
    t = re.sub(r"[^a-z0-9 ]", "", t)
    t = re.sub(r"\s+", " ", t).strip()

    # collapse repeated words like "lol lol lol"
    t = re.sub(r"\b(\w+)( \1\b)+", r"\1", t)
    return t


# clean + filter comments before analysis
def clean_comments(raw: list[str]) -> list[str]:
    cleaned   = []
    seen_norm = set()

    for c in raw:
        # remove links
        c = re.sub(r"http\S+|www\S+", "", c)

        # normalize spacing
        c = re.sub(r"\s+", " ", c).strip()

        # skip very short comments
        if len(c) < 8:
            continue

        # ignore spammy repeated characters
        if is_mostly_repeated_chars(c, threshold=0.65):
            continue

        # avoid duplicate / similar comments
        norm = normalise_for_dedup(c)
        if norm in seen_norm:
            continue

        seen_norm.add(norm)
        cleaned.append(c)

    return cleaned


# send comments to gemini and get sentiment split
def score_comments_with_gemini(topic: str, comments: list[str]) -> dict:
    sample   = comments[:120]
    numbered = "\n".join(f"{i+1}. {c}" for i, c in enumerate(sample))

    prompt = f"""You are a professional sentiment analyst specializing in social media language, especially YouTube comments, Gen Z slang, sarcasm, and emoji-based communication.

Your task is to analyze comments about "{topic}" and classify each one as: positive, negative, or neutral.

IMPORTANT CONTEXT RULES:
- YouTube comments often contain sarcasm — do NOT take everything literally.
- Emojis can have non-literal meanings:
  - 💀 (skull) often means “this is hilarious” or “I’m dead laughing”
  - 😭 can mean laughing hard or emotional joy, not just sadness
  - 🔥 usually means something is very good or impressive
- Slang and tone matter more than literal words (e.g., “this is crazy” can be positive).
- Mixed sentiment = neutral.
- If intent is unclear, classify as neutral rather than guessing.

CLASSIFICATION GUIDELINES:
- Positive → praise, hype, enjoyment, approval, admiration
- Negative → criticism, dislike, complaints, disappointment
- Neutral → questions, unclear tone, mixed feelings, observations

OUTPUT FORMAT (STRICT):
Respond ONLY with a raw JSON object — no markdown, no explanation.

{{
  "scores": ["positive", "negative", "neutral", ...],
  "summry": "<4 to 6 bullet points using * at the start of each line. Use **bold** for key aspects. Keep under 180 words.>",
  "mood": "<one word capturing overall vibe>"
}}

RULES:
- The scores array must have exactly {len(sample)} entries.
- Match each score to each comment in order.
"""

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
    }

    resp = requests.post(GEMINI_URL, json=body, timeout=45)
    resp.raise_for_status()

    raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    # gemini sometimes wraps output in ```json
    raw = re.sub(r"^```json\s*|^```\s*|```\s*$", "", raw, flags=re.MULTILINE).strip()

    result = json.loads(raw)

    scores = result.get("scores", [])
    total  = len(scores)

    if total == 0:
        pos_pct = neg_pct = neu_pct = 0
    else:
        pos_count = scores.count("positive")
        neg_count = scores.count("negative")
        neu_count = total - pos_count - neg_count

        pos_pct = round((pos_count / total) * 100)
        neg_pct = round((neg_count / total) * 100)
        neu_pct = 100 - pos_pct - neg_pct  # adjust for rounding

    return {
        "summry":            result.get("summry", ""),
        "mood":              result.get("mood", "mixed"),
        "positive_comments": pos_pct,
        "negetive_comments": neg_pct,
        "neutral_comments":  neu_pct,
        "total_scored":      total,
    }


# fetch top youtube videos for a topic
def fetch_top_videos(topic: str) -> list[dict]:
    params = {
        "part":       "snippet",
        "q":          topic,
        "type":       "video",
        "maxResults": 5,
        "order":      "relevance",
        "key":        YOUTUBE_API_KEY,
    }

    resp = requests.get(YOUTUBE_SEARCH_URL, params=params, timeout=10)
    resp.raise_for_status()

    return [
        {
            "video_id": item["id"]["videoId"],
            "title":    item["snippet"]["title"],
        }
        for item in resp.json().get("items", [])
        if item.get("id", {}).get("videoId")
    ]


# get top comments from a video
def fetch_comments(video_id: str, max_comments: int = 50) -> list[str]:
    params = {
        "part":       "snippet",
        "videoId":    video_id,
        "maxResults": max_comments,
        "order":      "relevance",
        "key":        YOUTUBE_API_KEY,
        "textFormat": "plainText",
    }

    try:
        resp = requests.get(YOUTUBE_COMMENTS_URL, params=params, timeout=10)
        resp.raise_for_status()

        return [
            item["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
            for item in resp.json().get("items", [])
        ]
    except Exception:
        # comments might be disabled, just skip
        return []


# main route
@app.route("/<path:topic>", methods=["GET"])
def analyse_topic(topic: str):
    try:
        topic = topic.strip()

        videos = fetch_top_videos(topic)
        if not videos:
            return jsonify({"error": "No videos found for this topic."}), 404

        raw_comments = []
        for v in videos:
            raw_comments.extend(fetch_comments(v["video_id"]))

        if not raw_comments:
            return jsonify({"error": "No comments found for this topic."}), 404

        cleaned = clean_comments(raw_comments)

        if not cleaned:
            return jsonify({"error": "All comments were filtered out."}), 404

        result = score_comments_with_gemini(topic, cleaned)
        return jsonify(result)

    except requests.exceptions.HTTPError as e:
        return jsonify({"error": f"API error: {str(e)}"}), 502
    except Exception as e:
        return jsonify({"error": f"Server error: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)