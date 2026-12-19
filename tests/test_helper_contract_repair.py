import copy, json, unittest

from chatify import apipicks, buildjobs, generators, schema

# The exact alternating failures from issue #14: the builder emitted
# getattr(), open() and a request with no timeout, then rejected its own
# draft with a contract error the user could not act on.
BAD_HELPER = '''import json, urllib.request


def search(query, limit=6):
    try:
        constants = open("constants.txt").read()
        with urllib.request.urlopen("https://example.invalid/?q=" + query) as response:
            data = json.loads(response.read().decode("utf-8", "replace"))
        out = []
        for item in data.get("results", []):
            title = getattr(item, "title", "")
            code = getattr(response, "status")
            if title:
                out.append({"title": title, "text": constants[:1500] or title, "url": "", "year": None})
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
'''


class RepairHelperContract(unittest.TestCase):
    def test_issue14_helper_is_repaired_not_rejected(self):
        ok, problems = generators.review_code("search", BAD_HELPER)
        self.assertFalse(ok)
        self.assertTrue(any("getattr" in p for p in problems), problems)
        self.assertTrue(any("open" in p for p in problems), problems)
        self.assertTrue(any("timeout" in p for p in problems), problems)

        repaired, repairs = generators.repair_helper_contract("search", BAD_HELPER)
        self.assertTrue(repairs)
        code_only = "\n".join(line for line in repaired.splitlines()
                              if not line.lstrip().startswith("#"))
        self.assertNotIn("getattr(", code_only)
        self.assertNotIn("open(", code_only.replace("urlopen(", ""))
        self.assertIn("timeout=15", repaired)
        # The repair is visible to the reviewer, not silent.
        self.assertIn("cannot open files", repaired)
        ok, problems = generators.review_code("search", repaired)
        self.assertEqual((ok, problems), (True, []))
        compile(repaired, "<helper-draft>", "exec")

    def test_repair_is_idempotent_and_leaves_good_code_untouched(self):
        good = generators.code_template("search", "")
        self.assertEqual(generators.repair_helper_contract("search", good), (good, []))
        repaired, _ = generators.repair_helper_contract("search", BAD_HELPER)
        self.assertEqual(generators.repair_helper_contract("search", repaired), (repaired, []))

    def test_dynamic_getattr_is_not_rewritten(self):
        code = (
            "def clean_query(query):\n"
            "    name = 'upper'\n"
            "    return getattr(query, name)()\n"
        )
        repaired, repairs = generators.repair_helper_contract("clean_query", code)
        self.assertEqual(repaired, code)
        self.assertEqual(repairs, [])
        self.assertFalse(generators.review_code("clean_query", repaired)[0])

    def test_no_request_helper_needs_no_timeout(self):
        # A local conversion helper makes no request; demanding the word
        # "timeout" in it was part of the issue #14 failure loop.
        code = (
            "def search(query, limit=6):\n"
            "    try:\n"
            "        return [{'title': 'km', 'text': str(float(query) * 1.60934), 'url': '', 'year': None}][:limit]\n"
            "    except Exception:\n"
            "        return []\n"
        )
        self.assertEqual(generators.review_code("search", code), (True, []))

    def test_urlopen_without_timeout_still_fails_review(self):
        code = (
            "import urllib.request\n\n\n"
            "def search(query, limit=6):\n"
            "    try:\n"
            "        # timeout mentioned in a comment does not count\n"
            "        with urllib.request.urlopen('https://example.invalid') as r:\n"
            "            return [{'title': 't', 'text': r.read().decode(), 'url': '', 'year': None}]\n"
            "    except Exception:\n"
            "        return []\n"
        )
        ok, problems = generators.review_code("search", code)
        self.assertFalse(ok)
        self.assertTrue(any("timeout" in p for p in problems), problems)


class BuilderConverges(unittest.TestCase):
    def job(self, provider, brief="Constants conversion over local files"):
        return {"cancel": False, "calls": 0, "provider": provider,
                "cfg": copy.deepcopy(schema.DEFAULTS), "parts": {}, "errors": {},
                "active": set(), "brief": brief, "confirmed_sources": []}

    def test_api_part_accepts_repairable_helpers(self):
        picks = [{"name": name, "service": name,
                  "what": "This service provides searchable public information to help answer user questions.",
                  "reason": "This API helps the constants app supply background information about units.",
                  "connector": "wikipedia", "setup": "Review", "caveat": "Offline",
                  "helper": {"brief": name + " helper", "code": BAD_HELPER}}
                 for name in ["Wikipedia", "Brave Search", "Open-Meteo"]]

        class Provider:
            def complete(self, messages):
                return json.dumps(picks)

        job = self.job(Provider())
        buildjobs.BuildJobs()._draft_part(job, "api", dict(buildjobs.PARTS)["api"])
        for pick in job["parts"]["api"]:
            self.assertEqual(generators.review_code("search", pick["helper"]["code"]), (True, []))

    def test_helper_part_accepts_repairable_helper(self):
        class Provider:
            def complete(self, messages):
                return json.dumps({"brief": "Constants helper", "code": BAD_HELPER})

        job = self.job(Provider())
        buildjobs.BuildJobs()._draft_part(job, "helper:search", dict(buildjobs.PARTS)["helper:search"])
        self.assertEqual(
            generators.review_code("search", job["parts"]["helper:search"]["code"]), (True, []))

    def test_complete_drafts_repairs_instead_of_failing_merge(self):
        raw = {"api_suggestions": [{"service": "Wikipedia",
                                    "helper": {"brief": "h", "code": BAD_HELPER}}],
               "helper_drafts": {}, "sources": []}
        completed = apipicks.complete_drafts(raw, activate_sources=False)
        code = completed["api_suggestions"][0]["helper"]["code"]
        self.assertEqual(generators.review_code("search", code), (True, []))

    def test_generate_code_repairs_mocked_model_output(self):
        class Provider:
            calls = 0

            def complete(self, messages):
                self.calls += 1
                return "```python\n" + BAD_HELPER + "```"

        provider = Provider()
        result = generators.generate_code(
            provider, {"provider": {"type": "openai"}}, "search", "constants api")
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(provider.calls, 1)


class ActionableFailure(unittest.TestCase):
    def test_unrepairable_api_helper_message_names_step_and_action(self):
        picks = [{"name": name, "service": name,
                  "what": "This service provides searchable public information to help answer user questions.",
                  "reason": "This API helps the constants app supply background information about units.",
                  "connector": "wikipedia", "setup": "Review", "caveat": "Offline",
                  "helper": {"brief": "Bad", "code": "import socket\ndef search(query, limit=6):\n    return []"}}
                 for name in ["Wikipedia", "Brave Search", "Open-Meteo"]]

        class Provider:
            def complete(self, messages):
                return json.dumps(picks)

        job = {"cancel": False, "calls": 0, "provider": Provider(),
               "cfg": copy.deepcopy(schema.DEFAULTS), "parts": {}, "errors": {},
               "active": set(), "brief": "Constants app", "confirmed_sources": []}
        with self.assertRaises(ValueError) as caught:
            buildjobs.BuildJobs()._draft_part(job, "api", dict(buildjobs.PARTS)["api"])
        message = str(caught.exception)
        self.assertIn("API recommendations step", message)
        self.assertIn("Retry this step", message)
        self.assertIn("simplify the description", message)
        self.assertIn("cannot open files", message)
        # Build job errors are truncated to 400 chars for display; the
        # actionable part must survive that truncation.
        self.assertLessEqual(len(message), 400)

    def test_generator_contract_forbids_the_rejected_calls(self):
        contract = generators.KINDS["search"]["contract"]
        self.assertIn("getattr", contract)
        self.assertIn("open()", contract)
        self.assertIn("timeout=15", contract)


if __name__ == "__main__":
    unittest.main()
