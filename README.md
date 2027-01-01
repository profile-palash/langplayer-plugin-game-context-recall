# Context Recall for LangPlayer

See a saved word in the sentence you saved it from, then pick its
right meaning from three choices.

Install it from LangPlayer's add-ons list, then open **Practice** and
choose the **Context Recall** tab. The tab only appears when this
add-on is installed.

## Settings

- **Cards per round** — 4 (default), 6 or 8 words in one round. If
  you have fewer saved words than that, the round is simply shorter.

You need at least 3 saved words with meanings to play. Meanings come
from the AI meaning when there is one, otherwise the dictionary
meaning.

## How it works

LangPlayer sends this add-on your saved words (the ones matching the
filter you picked in Practice) and it sends back one round of cards,
each with three meaning choices. It never uses the network and never
writes files.

## For developers

This is a LangPlayer word-game add-on (contract v1). LangPlayer runs
`python main.py`, sends one JSON request on stdin and reads one JSON
response from stdout:

- `{"action": "setup"}` → `{"ok": true}`
- `{"action": "round", "game": "recall", "filter": {...},
  "avoidIds": [...], "words": [...], "settings": {...}}` →
  `{"ok": true, "kind": "recall", "cards": [{"id", "word", "cue",
  "choices": [{"id", "text", "correct"} × 3]}]}`, or
  `{"ok": false, "error": "not-enough-words", "message": "..."}`.

Each word in `words` has `id`, `word`, `cues` (up to 5 saved
sentences), `dictDefinition`, `aiContextDefinition`, `translation`,
`ipa`, `language`, `status`, `correctCount`, `wrongCount`,
`consecutiveCorrect` and `savedAt`. `avoidIds` lists words used in
recent rounds; prefer other words when the pool allows.

The manifest (`plugin.json`) declares `"type": "word-game"` and
`"game": {"kind": "recall", "tab": "Context Recall",
"description": "..."}`.

Run the tests with `python3 -m unittest test_plugin -v`.
Build a release zip with `python3 make_release.py` (writes the zip and
`latest.json` with its SHA-256).

## Licence

MIT — see [LICENSE](LICENSE).

## Add-on contract

`plugin.json` declares this add-on's category, capabilities,
languages/hosts, sign-in needs, setup and settings schema version 2
for LangPlayer's pluggable add-on core. The older fields stay, so
LangPlayer 0.1.16 keeps working with it.
