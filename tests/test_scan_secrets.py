import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import scan_secrets  # noqa: E402

# Built from pieces so this file does not contain a key-shaped string itself.
GOOGLE = "AI" + "za" + "A" * 35
GITHUB = "gh" + "p_" + "b" * 36
PRIVATE = "-----BEGIN " + "RSA PRIVATE KEY-----"
SK = "sk-" + "ant-" + "c" * 30


class ScanTextTests(unittest.TestCase):
    def labels(self, text):
        return [label for _, _, label in scan_secrets.scan_text("f", text)]

    def test_key_shapes_are_found(self):
        self.assertEqual(self.labels(f"key = {GOOGLE}"), ["google api key"])
        self.assertEqual(self.labels(GITHUB), ["github token"])
        self.assertEqual(self.labels(PRIVATE), ["private key block"])
        self.assertEqual(self.labels(f"x {SK}"), ["anthropic or openai key"])
        self.assertEqual(self.labels("AKIA" + "A" * 16), ["aws access key id"])

    def test_assigned_secret_is_found(self):
        self.assertEqual(self.labels('API_KEY = "' + "a1b2c3d4" * 4 + '"'), ["assigned secret"])

    def test_fake_values_and_allow_comments_are_skipped(self):
        self.assertEqual(self.labels('SECRET = "ZEBRA-UNIQUE-SECRET-MARKER"'), [])
        self.assertEqual(self.labels(f"{GOOGLE}  # scan-secrets: allow"), [])

    def test_a_real_key_shape_is_found_even_when_the_line_says_fake(self):
        self.assertEqual(self.labels(f"fake note {GOOGLE}"), ["google api key"])

    def test_empty_placeholders_and_plain_text_are_clean(self):
        self.assertEqual(self.labels("GEMINI_API_KEY="), [])
        self.assertEqual(self.labels("The token is read from the environment."), [])

    def test_line_numbers_are_reported_and_text_is_not(self):
        hits = scan_secrets.scan_text("f", f"ok\n{GOOGLE}\n")
        self.assertEqual(hits, [("f", 2, "google api key")])


if __name__ == "__main__":
    unittest.main()
