import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from scripts import auto_merge_pr as merge
import check_unchecked_prs as unchecked  # Found through the path that auto_merge_pr adds.


class MergeTests(unittest.TestCase):
    def test_passing_pr_merges(self):
        pr = {"number": 1, "state": "open", "user": {"login": "demo"}, "author_association": "OWNER"}
        with (
            patch.object(merge, "list_pr_files", return_value=[{"filename": "findings/demo.md", "status": "added"}]),
            patch.object(merge, "post_pr_comment"),
            patch.object(merge, "gh_json", return_value=(200, {"merged": True, "sha": "a" * 40})),
            redirect_stdout(io.StringIO()),
        ):
            self.assertTrue(merge.process_pr("o/r", pr, "sha", "token", "")[0])


RULES_AT = merge.dt.datetime(2026, 12, 23, tzinfo=merge.dt.timezone.utc)


class CheckResultTests(unittest.TestCase):
    def passed(self, statuses, runs=(), code=200):
        def api(method, path, token, payload=None):
            return (code, statuses) if "/statuses" in path else (200, {"check_runs": list(runs)})
        with patch.object(merge, "gh_json", side_effect=api):
            return merge.pr_check_passed("o/r", "sha", "token", RULES_AT)

    def status(self, state, login="github-actions[bot]", context="earthdex/check-finding", at="2026-12-24T00:00:00Z"):
        return {"context": context, "state": state, "creator": {"login": login}, "created_at": at}

    def test_only_our_bot_status_counts_and_newest_wins(self):
        self.assertTrue(self.passed([self.status("success"), self.status("pending")]))
        self.assertFalse(self.passed([self.status("failure"), self.status("success")]))
        self.assertFalse(self.passed([self.status("success", login="someone")]))
        self.assertFalse(self.passed([self.status("success", context="other")]))

    def test_check_run_still_counts_without_a_status(self):
        run = {"id": 1, "status": "completed", "conclusion": "success", "completed_at": "2026-12-24T00:00:00Z"}
        self.assertTrue(self.passed([], [run]))
        self.assertFalse(self.passed([], [{**run, "conclusion": "failure"}]))
        self.assertFalse(self.passed([], [run], code=500))


    def test_a_pass_from_before_the_rules_changed_is_checked_again(self):
        run = {"id": 1, "status": "completed", "conclusion": "success"}
        for at, current in (("2026-12-22T00:00:00Z", False), ("2026-12-23T00:05:00Z", False), ("2026-12-23T00:11:00Z", True), (None, False)):
            for statuses, runs in (([self.status("success", at=at)], []), ([], [{**run, "completed_at": at}])):
                self.assertEqual(self.passed(statuses, runs), current, at)
                api = lambda method, path, token, payload=None: (200, statuses if "/statuses" in path else {"check_runs": runs})
                with patch.object(unchecked, "gh_json", side_effect=api):
                    self.assertEqual(unchecked.commit_already_checked_or_running("o/r", "sha", "t", RULES_AT), current, at)

    def test_nothing_merges_if_the_rule_date_is_unknown(self):
        self.assertIsNone(unchecked.rules_changed_at("o/r", "t", lambda *a: (500, {})))
        self.assertFalse(merge.pass_is_current("2026-12-24T00:00:00Z", None))


class NewAccountTests(unittest.TestCase):
    NEW = [{"filename": "findings/demo.md", "status": "added"}]
    UPDATE = [{"filename": "findings/demo.md", "status": "modified"}]

    def merges(self, files, recent, age_days=1):
        now = merge.dt.datetime.now(merge.dt.timezone.utc)
        pr = {"number": 1, "state": "open", "user": {"login": "demo"}, "author_association": "FIRST_TIMER"}

        def api(method, path, token, payload=None):
            if path.startswith("/users/"):
                if age_days is None:
                    return 500, {}
                return 200, {"created_at": (now - merge.dt.timedelta(days=age_days)).isoformat()}
            return 200, {"merged": True, "sha": "a" * 40}
        with (
            patch.object(merge, "gh_json", side_effect=api), patch.object(merge, "list_pr_files", return_value=files),
            patch.object(merge, "count_author_merged_prs", return_value=0),
            patch.object(merge, "count_author_recent_new_finding_merges", return_value=0),
            patch.object(merge, "recent_merges_live", return_value=recent),
            patch.object(merge, "post_pr_comment"), redirect_stdout(io.StringIO()),
        ):
            return merge.process_pr("o/r", pr, "sha", "token", "")[0]

    def test_merges_up_to_the_cap(self):
        self.assertTrue(self.merges(self.NEW, (0, 0)))
        self.assertTrue(self.merges(self.NEW, (9, 2)))
        self.assertFalse(self.merges(self.NEW, (3, 3)))
        self.assertTrue(self.merges(self.UPDATE, (3, 3)))
        self.assertFalse(self.merges(self.UPDATE, (10, 0)))

    def test_unknowns_are_strict_and_older_accounts_skip_the_cap(self):
        self.assertFalse(self.merges(self.NEW, None))
        self.assertFalse(self.merges(self.NEW, (3, 3), age_days=None))
        self.assertTrue(self.merges(self.NEW, (3, 3), age_days=30))

    def test_live_count(self):
        now = merge.dt.datetime.now(merge.dt.timezone.utc)
        t = lambda h: (now - merge.dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
        pr = lambda n, login, merged, updated: {"number": n, "user": {"login": login}, "merged_at": merged, "updated_at": updated}
        prs = [pr(1, "Demo", t(1), t(1)), pr(2, "demo", t(2), t(2)), pr(3, "other", t(2), t(2)), pr(4, "demo", None, t(3)),
               pr(5, "demo", t(40), t(4)), pr(6, "demo", t(50), t(50))]
        files = {1: self.NEW, 2: self.UPDATE}
        since = now - merge.dt.timedelta(hours=24)
        with patch.object(merge, "gh_json", return_value=(200, prs)), \
                patch.object(merge, "list_pr_files", side_effect=lambda r, n, tok: files[n]):
            self.assertEqual(merge.recent_merges_live("o/r", "demo", "token", since), (2, 1))
        with patch.object(merge, "gh_json", return_value=(502, {})):
            self.assertIsNone(merge.recent_merges_live("o/r", "demo", "token", since))
