#!/usr/bin/env python3
# Context Recall - a LangPlayer word-game add-on.
#
# Contract v1: LangPlayer sends one JSON request on stdin and this
# add-on prints one JSON response on stdout.
#   {"action": "setup"}  -> {"ok": true}
#   {"action": "round", "words": [...], "avoidIds": [...],
#    "settings": {...}}  -> one game round (see README.md)
# Read-only: no network, no files written, no permissions needed.

import json
import random
import sys

MAX_INPUT_BYTES = 4_000_000
MAX_WORDS = 5000


def clean_text(value, limit):
    if not isinstance(value, str):
        return ""
    return value.strip()[:limit]


def clean_count(value):
    if isinstance(value, bool):
        return 0
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(number, 1_000_000_000))


def clean_id(value, fallback):
    if isinstance(value, bool):
        return fallback
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip():
        return value.strip()[:100]
    return fallback


def clean_words(raw):
    words = []
    if not isinstance(raw, list):
        return words
    for index, item in enumerate(raw[:MAX_WORDS]):
        if not isinstance(item, dict):
            continue
        word = clean_text(item.get("word"), 200)
        if not word:
            continue
        cues = []
        if isinstance(item.get("cues"), list):
            for cue in item["cues"][:5]:
                text = clean_text(cue, 1000)
                if text:
                    cues.append(text)
        words.append({
            "id": clean_id(item.get("id"), index + 1),
            "word": word,
            "cues": cues,
            "dictDefinition": clean_text(item.get("dictDefinition"), 2000),
            "aiContextDefinition": clean_text(
                item.get("aiContextDefinition"), 2000),
            "translation": clean_text(item.get("translation"), 500),
            "ipa": clean_text(item.get("ipa"), 200),
            "language": clean_text(item.get("language"), 50),
            "status": clean_text(item.get("status"), 50),
            "correctCount": clean_count(item.get("correctCount")),
            "wrongCount": clean_count(item.get("wrongCount")),
            "consecutiveCorrect": clean_count(
                item.get("consecutiveCorrect")),
            "savedAt": clean_text(item.get("savedAt"), 100),
        })
    return words


def meaning_for(word, mode):
    # Returns (meaning, source). Modes: "ai" and "dictionary" use only
    # that meaning; "mixed" prefers the dictionary meaning and
    # "mixed-ai" prefers the AI meaning, each falling back to the other.
    ai = word["aiContextDefinition"]
    dictionary = word["dictDefinition"]
    if mode == "ai":
        return (ai, "ai") if ai else ("", "")
    if mode == "dictionary":
        return (dictionary, "dictionary") if dictionary else ("", "")
    if mode == "mixed-ai":
        if ai:
            return ai, "ai"
        return (dictionary, "dictionary") if dictionary else ("", "")
    if dictionary:
        return dictionary, "dictionary"
    return (ai, "ai") if ai else ("", "")


def candidates(words, mode):
    result = []
    for word in words:
        meaning, source = meaning_for(word, mode)
        if meaning:
            result.append((word, meaning, source))
    return result


def shuffled_preferred(items, avoid_ids, id_of):
    # Words the host asked to avoid come last, so a fresh round prefers
    # other words but can still use them when the pool is small.
    avoid = {str(value) for value in avoid_ids}
    preferred = [i for i in items if str(id_of(i)) not in avoid]
    rest = [i for i in items if str(id_of(i)) in avoid]
    random.shuffle(preferred)
    random.shuffle(rest)
    return preferred + rest


def first_cue(word):
    return word["cues"][0] if word["cues"] else ""


def fail(error, message):
    return {"ok": False, "error": error, "message": message}


def handle(request):
    if not isinstance(request, dict):
        return fail("bad-request", "Request must be a JSON object.")
    action = request.get("action")
    if action == "setup":
        return {"ok": True}
    if action != "round":
        return fail("unknown-action", "Unknown action.")
    words = clean_words(request.get("words"))
    avoid_ids = request.get("avoidIds")
    if not isinstance(avoid_ids, list):
        avoid_ids = []
    avoid_ids = avoid_ids[:MAX_WORDS]
    settings = request.get("settings")
    if not isinstance(settings, dict):
        settings = {}
    return build_round(words, avoid_ids, settings)


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            response = fail("too-large", "Request is too large.")
        else:
            response = handle(json.loads(raw.decode("utf-8")))
    except Exception:
        response = fail("bad-request", "Could not read the request.")
    sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
    return 0



def build_round(words, avoid_ids, settings):
    try:
        card_count = int(settings.get("cards"))
    except (TypeError, ValueError):
        card_count = 4
    if card_count not in (4, 6, 8):
        card_count = 4
    pool = candidates(words, "mixed-ai")
    unique_meanings = {meaning.casefold() for _, meaning, _ in pool}
    if len(unique_meanings) < 3:
        return fail(
            "not-enough-words",
            "Save at least 3 words with meanings to play Context Recall.")
    ordered = shuffled_preferred(pool, avoid_ids, lambda item: item[0]["id"])
    cards = []
    seen_words = set()
    seen_meanings = set()
    for word, meaning, _source in ordered:
        if word["word"].casefold() in seen_words:
            continue
        if meaning.casefold() in seen_meanings:
            continue
        distractors = []
        used = {meaning.casefold()}
        shuffled_pool = list(pool)
        random.shuffle(shuffled_pool)
        for other, other_meaning, _ in shuffled_pool:
            if other_meaning.casefold() in used:
                continue
            used.add(other_meaning.casefold())
            distractors.append({
                "id": other["id"],
                "text": other_meaning,
                "correct": False,
            })
            if len(distractors) == 2:
                break
        if len(distractors) < 2:
            continue
        seen_words.add(word["word"].casefold())
        seen_meanings.add(meaning.casefold())
        choices = [{
            "id": word["id"],
            "text": meaning,
            "correct": True,
        }] + distractors
        random.shuffle(choices)
        cards.append({
            "id": word["id"],
            "word": word["word"],
            "cue": first_cue(word),
            "choices": choices,
        })
        if len(cards) == card_count:
            break
    if not cards:
        return fail(
            "not-enough-words",
            "Save at least 3 words with meanings to play Context Recall.")
    return {"ok": True, "kind": "recall", "cards": cards}


if __name__ == "__main__":
    sys.exit(main())
