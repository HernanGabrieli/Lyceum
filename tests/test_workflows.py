"""The two GitHub workflows, read as text: the deploy is defined once and a curator run that commits nothing fails.
run: python3 -m unittest discover -s tests -v
"""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def workflow(name):
    with open(os.path.join(REPO, ".github", "workflows", name), encoding="utf-8") as f:
        return f.read()


class WorkflowsTest(unittest.TestCase):
    def test_the_deploy_to_pages_is_defined_in_one_workflow_only(self):
        self.assertIn("actions/deploy-pages", workflow("pages.yml"))
        self.assertNotIn("actions/deploy-pages", workflow("curate.yml"))
        self.assertNotIn("upload-pages-artifact", workflow("curate.yml"))

    def test_the_curator_publishes_by_calling_the_pages_workflow(self):
        self.assertIn("workflow_call:", workflow("pages.yml"))
        self.assertIn("uses: ./.github/workflows/pages.yml", workflow("curate.yml"))

    def test_a_curator_run_without_a_commit_fails_instead_of_passing_silently(self):
        curate = workflow("curate.yml")
        self.assertNotIn("|| true", curate)
        self.assertIn("steps.push.outputs.changed != 'true'", curate)
        self.assertIn("exit 1", curate)

    def test_the_curator_push_survives_a_main_that_moved_meanwhile(self):
        self.assertIn("git pull --rebase origin main", workflow("curate.yml"))

    def test_nothing_is_deployed_without_running_the_tests(self):
        pages = workflow("pages.yml")
        self.assertIn("python3 -m unittest discover -s tests", pages)
        self.assertIn("node --test tests/*.test.js", pages)
        self.assertLess(pages.index("unittest discover"), pages.index("scripts/build.py"))

    def test_the_cron_line_is_untouched(self):
        # GitHub sends failure mails for a scheduled workflow to whoever last edited its cron line
        self.assertIn('    - cron: "0 7 * * *"', workflow("curate.yml"))


if __name__ == "__main__":
    unittest.main()
