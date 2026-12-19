"""A key saved on the Configuration page must also work from the command line.

Reported on 18 December: `chatify ask` answered with a source preview and
"no API key saved yet" even though the chat page was using a saved key, because only the
web server ever pointed the secret store at the workspace.
"""
import json, os, tempfile, unittest
from unittest import mock
from chatify import cli, secrets, providers

APP = """schema_version: 1
app:
  id: cli-key-test
  title: CLI key test
provider:
  type: mock
sources: []
storage:
  path: data/chatify.db
"""


class CliSavedKey(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "data"), exist_ok=True)
        with open(os.path.join(self.dir, "data", "secrets.json"), "w") as f:
            json.dump({"openai": "sk-test-saved-key-0001"}, f)
        self.app = os.path.join(self.dir, "app.yaml")
        with open(self.app, "w") as f:
            f.write(APP)

    def tearDown(self):
        secrets.STORE = None

    def test_ask_uses_the_key_saved_in_the_workspace(self):
        seen = {}

        class FakeEngine:
            def __init__(self, cfg, store):
                seen["store"] = secrets.saved("openai")
                self.store = mock.Mock()
                self.store.new_chat.return_value = "chat"

            def ask(self, *a):
                return {"question": "q", "standalone": "q", "answer": "a", "evidence": [], "ledger": []}

        with mock.patch("chatify.pipeline.Engine", FakeEngine), mock.patch("chatify.store.Store", mock.Mock()):
            cli.main(["ask", self.app, "does the saved key reach the engine?"])
        self.assertEqual(seen.get("store"), "sk-test-saved-key-0001")

    def test_saved_key_wins_over_the_environment(self):
        os.environ["OPENAI_API_KEY"] = "sk-test-environment-key-0001"
        try:
            cli._saved_key_store({"_dir": self.dir, "storage": {"path": "data/chatify.db"}})
            self.assertEqual(providers._key("OPENAI_API_KEY", "openai"), "sk-test-saved-key-0001")
        finally:
            os.environ.pop("OPENAI_API_KEY", None)

    def test_without_a_saved_key_the_environment_still_answers(self):
        secrets.STORE = None
        os.environ["OPENAI_API_KEY"] = "sk-test-environment-key-0002"
        try:
            self.assertEqual(providers._key("OPENAI_API_KEY", "openai"), "sk-test-environment-key-0002")
        finally:
            os.environ.pop("OPENAI_API_KEY", None)


if __name__ == "__main__":
    unittest.main()
