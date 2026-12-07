"""Regression tests: text must never be able to inject control tokens or media markers.

Both cases below are real, captured failures, not hypotheticals.

1. Hermes replaces inline tool media with `<__media_<hash>__>` placeholders. llama.cpp's
   multimodal tokeniser treats that shape as a media marker, so a placeholder arriving inside a
   tool result makes the server report "image tokens: N, bitmaps: 0" and reject the whole
   request with HTTP 400 "Failed to tokenize prompt".

2. A worker asked to read `/props` received the server's entire `chat_template`, which contains
   literal `<|im_start|>`, `<|vision_start|>`, `<|image_pad|>` strings. Those went back to the
   server as ordinary message text and were tokenised as real control tokens.

Evidence: /tmp/qg_fail.json (98,354 bytes, HTTP 400). Replaying it directly returns 400; replaying
it through the guard returns 200 with prompt_tokens=24,930.
"""
import json
import sys
import unittest

sys.path.insert(0, ".")
import qwenguard as qg


def body_with(content, role="tool", system="SYS"):
    return {"messages": [{"role": "system", "content": system},
                         {"role": role, "content": content}]}


class TestMediaMarkers(unittest.TestCase):
    def test_hermes_media_placeholder_is_neutralised(self):
        b = body_with("output: <__media_51y5noqE2qQeIXJf0CbCEIDyXX5rs62A__> end")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 1)
        self.assertNotIn("<__media_", out["messages"][1]["content"])
        self.assertIn("51y5noqE2qQeIXJf0CbCEIDyXX5rs62A", out["messages"][1]["content"],
                      "the identifier must remain legible, only the marker shape is broken")

    def test_two_placeholders_counted_separately(self):
        b = body_with("<__media_aaa__> and <__media_bbb__>")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 2)
        self.assertNotIn("<__media_", out["messages"][1]["content"])

    def test_real_captured_payload_contains_none_after_sanitising(self):
        try:
            with open("/tmp/qg_fail.json") as f:
                raw = json.load(f)
        except OSError:
            self.skipTest("captured payload not present")
        out, n = qg.sanitise_special_tokens(raw)
        text = json.dumps(out)
        self.assertNotIn("<__media_", text)
        self.assertGreaterEqual(n, 38)


class TestSpecialTokens(unittest.TestCase):
    def test_chatml_tokens_escaped(self):
        b = body_with("tmpl: <|im_start|>user<|im_end|>")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 2)
        c = out["messages"][1]["content"]
        self.assertNotIn("<|im_start|>", c)
        self.assertIn("<\\|im_start\\|>", c)

    def test_vision_tokens_escaped(self):
        b = body_with("<|vision_start|><|image_pad|><|vision_end|>")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 3)
        self.assertNotIn("<|image_pad|>", out["messages"][1]["content"])

    def test_system_prompt_is_never_rewritten(self):
        # Hermes owns the system prompt; rewriting it would change the task.
        b = body_with("tool text <|im_end|>", system="SYS with <|im_start|> kept")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(out["messages"][0]["content"], "SYS with <|im_start|> kept")
        self.assertEqual(n, 1, "only the tool message should be touched")

    def test_multimodal_text_parts_are_cleaned(self):
        b = {"messages": [
            {"role": "system", "content": "SYS"},
            {"role": "user", "content": [{"type": "text", "text": "see <|image_pad|>"}]},
        ]}
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 1)
        self.assertNotIn("<|image_pad|>", out["messages"][1]["content"][0]["text"])

    def test_clean_text_is_untouched_and_counts_zero(self):
        payload = {"messages": [{"role": "system", "content": "SYS"},
                                {"role": "user", "content": "a < b and c |> d"}]}
        before = json.dumps(payload)
        out, n = qg.sanitise_special_tokens(payload)
        self.assertEqual(n, 0)
        self.assertEqual(json.dumps(out), before)

    def test_ordinary_angle_brackets_survive(self):
        b = body_with("List<String> and <tools> and <tool_call>")
        out, n = qg.sanitise_special_tokens(b)
        self.assertEqual(n, 0, "only <|...|> and <__media_...__> are control shapes")
        self.assertEqual(out["messages"][1]["content"],
                         "List<String> and <tools> and <tool_call>")


if __name__ == "__main__":
    unittest.main()
