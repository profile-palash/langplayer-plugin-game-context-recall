import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))


def sample_words(count=8):
    words = []
    for i in range(1, count + 1):
        words.append({
            "id": i,
            "word": "word%d" % i,
            "cues": ["A sentence with word%d in it." % i],
            "dictDefinition": "dictionary meaning %d" % i,
            "aiContextDefinition": "ai meaning %d" % i,
            "translation": "translation %d" % i,
            "ipa": "",
            "language": "en",
            "status": "learning",
            "correctCount": i,
            "wrongCount": 1,
            "consecutiveCorrect": i % 3,
            "savedAt": "2026-12-30",
        })
    return words


def run_plugin(request):
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "main.py")],
        input=json.dumps(request), capture_output=True, text=True,
        timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def round_request(words=None, settings=None, avoid=None):
    return {
        "action": "round",
        "filter": {"range": "week", "language": "en"},
        "avoidIds": avoid or [],
        "words": sample_words() if words is None else words,
        "settings": settings or {},
    }


class PluginTest:
    def test_setup(self):
        self.assertEqual(run_plugin({"action": "setup"}), {"ok": True})

    def test_unknown_action(self):
        result = run_plugin({"action": "nope"})
        self.assertFalse(result["ok"])

    def test_bad_input(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(ROOT, "main.py")],
            input="not json", capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        self.assertFalse(json.loads(proc.stdout)["ok"])

    def test_manifest(self):
        with open(os.path.join(ROOT, "plugin.json"),
                  encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["apiVersion"], 1)
        self.assertEqual(manifest["type"], "word-game")
        self.assertEqual(manifest["hosts"], [])
        self.assertEqual(manifest["permissions"], [])
        self.assertEqual(manifest["entry"],
                         {"file": "main.py", "type": "python"})
        self.assertIn("game", manifest)


class RecallTest(PluginTest, unittest.TestCase):
    def test_round_cards_and_choices(self):
        result = run_plugin(round_request())
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["kind"], "recall")
        self.assertEqual(len(result["cards"]), 4)
        for card in result["cards"]:
            self.assertTrue(card["word"])
            self.assertEqual(len(card["choices"]), 3)
            self.assertEqual(
                len({c["text"] for c in card["choices"]}), 3)
            correct = [c for c in card["choices"] if c["correct"]]
            self.assertEqual(len(correct), 1)
            self.assertEqual(correct[0]["id"], card["id"])
            # AI meaning is preferred when both are present.
            self.assertTrue(correct[0]["text"].startswith("ai meaning"))

    def test_cards_setting(self):
        for count in ("6", "8", 6):
            result = run_plugin(
                round_request(words=sample_words(10),
                              settings={"cards": count}))
            self.assertTrue(result["ok"], result)
            self.assertEqual(len(result["cards"]), int(count))

    def test_avoid_ids_preferred(self):
        result = run_plugin(round_request(avoid=[1, 2, 3, 4]))
        self.assertTrue(result["ok"], result)
        self.assertTrue(
            all(c["id"] not in (1, 2, 3, 4) for c in result["cards"]))

    def test_not_enough_words(self):
        result = run_plugin(round_request(words=sample_words(2)))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "not-enough-words")

    def test_fewer_cards_when_pool_small(self):
        result = run_plugin(round_request(words=sample_words(3)))
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(result["cards"]), 3)


if __name__ == "__main__":
    unittest.main()
