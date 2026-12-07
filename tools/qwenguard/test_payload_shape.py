import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qwenguard import payload_shape


class TestPayloadShape(unittest.TestCase):
    def test_string_content(self):
        s = payload_shape({"messages": [{"role": "user", "content": "hello"}]})
        self.assertEqual(s["roles"], ["user"])
        self.assertEqual(s["text_chars"], 5)
        self.assertEqual(s["n_image_parts"], 0)
        self.assertEqual(s["content_parts"], {})

    def test_text_parts_list(self):
        s = payload_shape({"messages": [{"role": "user", "content": [
            {"type": "text", "text": "abc"}, {"type": "text", "text": "de"}]}]})
        self.assertEqual(s["content_parts"], {"text": 2})
        self.assertEqual(s["n_content_lists"], 1)
        self.assertEqual(s["text_chars"], 5)
        self.assertEqual(s["n_image_parts"], 0)

    def test_image_part_counted(self):
        s = payload_shape({"messages": [{"role": "user", "content": [
            {"type": "text", "text": "what"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA"}}]}]})
        self.assertEqual(s["n_image_parts"], 1)
        self.assertEqual(s["content_parts"]["image_url"], 1)

    def test_tools_and_max_tokens(self):
        s = payload_shape({"messages": [], "tools": [{"type": "function"}] * 3,
                           "max_tokens": 24576})
        self.assertEqual(s["n_tools"], 3)
        self.assertEqual(s["max_tokens_in"], 24576)

    def test_malformed_entries_do_not_raise(self):
        s = payload_shape({"messages": [None, {"role": "user", "content": [None, 5]}]})
        self.assertEqual(s["roles"], ["user"])

    def test_no_text_leaked(self):
        s = payload_shape({"messages": [{"role": "user", "content": "SECRET"}]})
        self.assertNotIn("SECRET", repr(s))


if __name__ == "__main__":
    unittest.main(verbosity=1)
