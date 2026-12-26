"""A draft pull request must not start the matrix; marking it ready must.

Twenty four open pull requests times twenty six checks is over six hundred jobs,
and GitHub allocates no runners for work nobody is ready to land. The three
workflows that run the matrix now skip a draft pull request and still run for
pushes and for a pull request that is ready for review.
"""
import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
MATRIX = {
    "ci.yml": ["test"],
    "browser-regression.yml": ["regression", "syntax-and-package"],
    "installer.yml": ["installer"],
}
GUARD = "github.event_name != 'pull_request' || github.event.pull_request.draft == false"


class DraftPullRequestsSkipTheMatrix(unittest.TestCase):
    def test_matrix_jobs_skip_drafts_but_keep_running_everywhere_else(self):
        for name, jobs in MATRIX.items():
            config = yaml.safe_load((WORKFLOWS / name).read_text())
            for job in jobs:
                with self.subTest(workflow=name, job=job):
                    condition = str((config["jobs"][job] or {}).get("if", ""))
                    self.assertIn(GUARD, " ".join(condition.split()),
                                  f"{name}:{job} would start for a draft pull request")
                    self.assertIn("github.event_name != 'pull_request'", condition,
                                  f"{name}:{job} would stop running on push to main")

    def test_the_workflows_still_trigger_on_pull_requests(self):
        for name in MATRIX:
            config = yaml.safe_load((WORKFLOWS / name).read_text())
            triggers = config.get("on") or config.get(True)
            with self.subTest(workflow=name):
                self.assertIsNotNone(triggers, f"{name} has no triggers")
                if isinstance(triggers, list):
                    self.assertIn("pull_request", triggers)
                else:
                    self.assertIn("pull_request", triggers)


if __name__ == "__main__":
    unittest.main()
