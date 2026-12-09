"""When the token counter fails, the guard must still forward the SANITISED body.

Independent review (PR #42, finding 1): on count failure the handler forwarded the original
request bytes, so a literal <|image_pad|> or media marker reached the lane and reproduced the
HTTP 400 "Failed to tokenize prompt" the sanitiser exists to prevent.

The handler is driven directly with the upstream calls stubbed; nothing touches a network.
"""
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qwenguard as qg

SYSTEM = "You are Hermes. Literal control text stays here: <|im_start|> <__media_SYS__>"
TOOLS = [{"type": "function", "function": {
    "name": "read_file", "description": "reads <|x|> files",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}}}]
TOOL_CALLS = [{"id": "call_1", "type": "function",
               "function": {"name": "read_file", "arguments": "{\"path\": \"<|image_pad|>\"}"}}]


def request_body(stream=False):
    return {"model": "qwen4", "stream": stream, "max_tokens": 2048,
            "tools": TOOLS,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": "read /props"},
                {"role": "assistant", "content": None, "tool_calls": TOOL_CALLS},
                {"role": "tool", "tool_call_id": "call_1",
                 "content": "tmpl <|vision_start|><|image_pad|><|vision_end|> <__media_abc123__>"},
                {"role": "user", "content": [{"type": "text", "text": "again <|image_pad|>"}]},
            ]}


def run_handler(body_bytes):
    h = qg.Handler.__new__(qg.Handler)
    h.path = "/v1/chat/completions"
    h.headers = {"Content-Length": str(len(body_bytes))}
    h.rfile = io.BytesIO(body_bytes)
    h.wfile = io.BytesIO()
    forwarded, records = [], []

    def fake_forward(self_, data, streaming):
        forwarded.append((data, streaming))
        return ("stop", 5, False, None, 10)

    with mock.patch.object(qg, "count_prompt_tokens", return_value=(None, "input_tokens failed: boom", None)), \
         mock.patch.object(qg, "_ctx_size", return_value=(131072, "props")), \
         mock.patch.object(qg.Handler, "_safe_forward", fake_forward), \
         mock.patch.object(qg, "log_record", records.append):
        h.do_POST()
    return forwarded, records


class CountFailureForwardsSanitisedBody(unittest.TestCase):
    def setUp(self):
        self.original = request_body()
        self.raw = json.dumps(self.original).encode()
        self.forwarded, self.records = run_handler(self.raw)
        self.assertEqual(len(self.forwarded), 1)
        self.sent_bytes = self.forwarded[0][0]
        self.sent = json.loads(self.sent_bytes)

    def test_original_bytes_are_not_forwarded(self):
        self.assertNotEqual(self.sent_bytes, self.raw)

    def test_special_tokens_neutralised_in_message_content(self):
        tool_msg = self.sent["messages"][3]["content"]
        user_part = self.sent["messages"][4]["content"][0]["text"]
        for text in (tool_msg, user_part):
            self.assertNotIn("<|image_pad|>", text)
            self.assertNotIn("<|vision_start|>", text)
            self.assertNotIn("<__media_", text)
        self.assertIn("<\\|image_pad\\|>", tool_msg)
        self.assertIn("(media:abc123)", tool_msg)

    def test_system_prompt_byte_identical(self):
        self.assertEqual(self.sent["messages"][0], self.original["messages"][0])
        self.assertEqual(json.dumps(self.sent["messages"][0]).encode(),
                         json.dumps(self.original["messages"][0]).encode())

    def test_tool_schemas_byte_identical(self):
        self.assertEqual(json.dumps(self.sent["tools"]).encode(),
                         json.dumps(self.original["tools"]).encode())

    def test_tool_call_objects_byte_identical(self):
        self.assertEqual(json.dumps(self.sent["messages"][2]).encode(),
                         json.dumps(self.original["messages"][2]).encode())

    def test_budget_fields_not_invented_without_a_count(self):
        self.assertNotIn("reasoning_budget_tokens", self.sent)
        self.assertEqual(self.sent["max_tokens"], 2048)

    def test_count_failed_recorded(self):
        self.assertEqual(len(self.records), 1)
        rec = self.records[0]
        self.assertEqual(rec["action"], "passthrough_no_count")
        self.assertEqual(rec["count_failed"], "input_tokens failed: boom")
        self.assertEqual(rec["special_tokens_escaped"], 5)

    def test_streaming_flag_preserved(self):
        fwd, _ = run_handler(json.dumps(request_body(stream=True)).encode())
        self.assertTrue(fwd[0][1])
        sent = json.loads(fwd[0][0])
        self.assertNotIn("<|image_pad|>", sent["messages"][3]["content"])
        # tool-call arguments are deliberately left untouched (byte-identical rule)
        self.assertEqual(sent["messages"][2], request_body()["messages"][2])


if __name__ == "__main__":
    unittest.main()
