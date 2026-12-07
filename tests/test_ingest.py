import contextlib
import importlib
import io
import os
import unittest
from unittest.mock import patch

from _brain import BrainCase, ingest


def quiet_ingest(text, source="test"):
    with contextlib.redirect_stdout(io.StringIO()):
        return ingest.ingest(text, source)


class SlugifyTest(unittest.TestCase):
    def test_drops_stopwords_and_joins_with_dashes(self):
        self.assertEqual(ingest.slugify("Audit the Pricing Again"), "audit-pricing-again")

    def test_only_stopwords_falls_back_to_note(self):
        self.assertEqual(ingest.slugify("the and of"), "note")

    def test_keeps_at_most_six_words(self):
        slug = ingest.slugify("alpha bravo charlie delta echo foxtrot golf hotel")
        self.assertEqual(slug, "alpha-bravo-charlie-delta-echo-foxtrot")

    def test_punctuation_is_removed(self):
        self.assertEqual(ingest.slugify("Pricing, again?! (budget)"), "pricing-again-budget")

    def test_cyrillic_short_i_survives(self):
        # NFC on purpose: NFKD would split "й" into "и" + a combining mark
        self.assertEqual(ingest.slugify("Тестовый йогурт"), "тестовый-йогурт")

    def test_slug_is_capped_at_60_characters(self):
        self.assertLessEqual(len(ingest.slugify("x" * 200)), 60)


class AutoTagsTest(unittest.TestCase):
    def test_repeated_words_rank_first(self):
        tags = ingest.auto_tags("pricing pricing pricing budget budget travel")
        self.assertEqual(tags, ["pricing", "budget", "travel"])

    def test_short_note_is_topped_up_to_three_tags(self):
        tags = ingest.auto_tags("quarterly roadmap meeting planning")
        self.assertEqual(len(tags), 3)
        self.assertTrue(set(tags) <= {"quarterly", "roadmap", "meeting", "planning"})

    def test_repeated_word_is_not_displaced_by_single_mentions(self):
        tags = ingest.auto_tags("alpha bravo charlie delta delta")
        self.assertEqual(tags[0], "delta")

    def test_never_more_than_n_tags(self):
        text = " ".join(w + " " + w for w in
                         ("alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf"))
        self.assertEqual(len(ingest.auto_tags(text)), 5)

    def test_short_words_and_stopwords_are_ignored(self):
        self.assertEqual(ingest.auto_tags("the cat sat on a mat"), [])


class WikiLinksTest(BrainCase):

    def test_environment_variables_set_thresholds_on_import(self):
        original_tokens = ingest.MIN_LINK_TOKENS
        original_coverage = ingest.MIN_LINK_COVERAGE

        try:
            with patch.dict(
                os.environ,
                {
                    "V2B_MIN_LINK_TOKENS": "2",
                    "V2B_MIN_LINK_COVERAGE": "0.5",
                },
            ):
                reloaded = importlib.reload(ingest)
                self.assertEqual(reloaded.MIN_LINK_TOKENS, 2)
                self.assertEqual(reloaded.MIN_LINK_COVERAGE, 0.5)
        finally:
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("V2B_MIN_LINK_TOKENS", None)
                os.environ.pop("V2B_MIN_LINK_COVERAGE", None)
                importlib.reload(ingest)
                ingest.MIN_LINK_TOKENS = original_tokens
                ingest.MIN_LINK_COVERAGE = original_coverage



    def test_min_link_tokens_can_be_overridden_by_environment(self):
        self.add_note("2026-08-02-alpha-bravo-charlie")

        with patch.dict(os.environ, {"V2B_MIN_LINK_TOKENS": "2"}):
            with patch.object(ingest, "MIN_LINK_TOKENS", 2):
                links = ingest.wiki_links("alpha bravo")

        self.assertEqual(links, ["2026-08-02-alpha-bravo-charlie"])

    def test_min_link_coverage_can_be_overridden(self):
        self.add_note("2026-08-02-alpha-bravo-charlie-delta")

        with patch.object(ingest, "MIN_LINK_COVERAGE", 0.5):
            links = ingest.wiki_links("alpha bravo charlie")

        self.assertEqual(
            links,
            ["2026-08-02-alpha-bravo-charlie-delta"],
        )




    def test_links_when_the_title_words_appear_in_the_text(self):
        self.add_note("2026-08-02-audit-pricing-again")
        links = ingest.wiki_links("we should audit pricing again before launch")
        self.assertEqual(links, ["2026-08-02-audit-pricing-again"])

    def test_no_link_on_a_coincidental_word(self):
        self.add_note("2026-08-02-audit-pricing-again")
        self.assertEqual(ingest.wiki_links("the pricing page is slow today"), [])

    def test_no_link_on_two_shared_words_of_a_three_word_title(self):
        # 2 of 3 = 67% coverage, but fewer than MIN_LINK_TOKENS shared words
        self.add_note("2026-08-02-audit-pricing-again")
        self.assertEqual(ingest.wiki_links("we looked at the audit and the pricing"), [])

    def test_no_link_when_shared_words_cover_less_than_60_percent_of_the_title(self):
        # 3 of 6 title words = 50%: enough tokens, not enough coverage
        self.add_note("2026-08-02-quarterly-budget-review-travel-policy-update")
        self.assertEqual(ingest.wiki_links("the budget review policy is fine"), [])

    def test_links_at_exactly_60_percent_coverage(self):
        # 3 of 5 title words = exactly 60% coverage
        self.add_note("2026-08-02-quarterly-budget-review-travel-policy")
        links = ingest.wiki_links("the budget review policy is fine")
        self.assertEqual(
            links,
            ["2026-08-02-quarterly-budget-review-travel-policy"],
        )

    def test_two_word_title_is_linkable_with_both_words(self):
        self.add_note("2026-08-02-fix-watchdog")
        self.assertEqual(
            ingest.wiki_links("please fix the watchdog"),
            ["2026-08-02-fix-watchdog"],
        )

    def test_links_to_a_distinctive_one_word_title(self):
        self.add_note("2026-08-02-budget")
        self.assertEqual(
            ingest.wiki_links("we should review the budget today"),
            ["2026-08-02-budget"],
        )

    def test_one_word_title_does_not_match_inside_another_word(self):
        self.add_note("2026-08-02-budget")
        self.assertEqual(
            ingest.wiki_links("the budgeting process needs improvement"),
            [],
        )

    def test_ambiguous_one_word_title_does_not_link(self):
        self.add_note("2026-08-02-budget")
        self.add_note("2026-08-03-weekly-budget")
        self.assertEqual(
            ingest.wiki_links("we should review the budget"),
            [],
        )

    def test_one_word_title_shorter_than_five_characters_does_not_link(self):
        self.add_note("2026-08-02-plan")
        self.assertEqual(
            ingest.wiki_links("we should review the plan"),
            [],
        )

    def test_no_notes_directory_means_no_links(self):
        self.assertEqual(ingest.wiki_links("anything at all"), [])

    def test_links_are_sorted(self):
        self.add_note("2026-08-03-zebra-habitat-notes")
        self.add_note("2026-08-01-apple-orchard-notes")
        text = "zebra habitat notes and apple orchard notes"
        self.assertEqual(ingest.wiki_links(text),
                         ["2026-08-01-apple-orchard-notes", "2026-08-03-zebra-habitat-notes"])


class IngestTest(BrainCase):
    def test_refuses_empty_text(self):
        with self.assertRaises(SystemExit):
            quiet_ingest("   \n ")
        self.assertFalse(self.notes.exists() and list(self.notes.glob("*.md")))

    def test_writes_note_with_frontmatter_and_text(self):
        path = quiet_ingest("pricing audit pricing audit budget", source="a.txt")
        body = path.read_text(encoding="utf-8")
        self.assertTrue(body.startswith("---\n"))
        self.assertIn("source: a.txt", body)
        self.assertIn("pricing audit pricing audit budget", body)
        self.assertTrue(path.parent == self.notes)

    def test_same_day_same_slug_never_overwrites(self):
        first = quiet_ingest("audit pricing again")
        second = quiet_ingest("audit pricing again")
        third = quiet_ingest("audit pricing again")
        self.assertEqual(second.stem, first.stem + "-2")
        self.assertEqual(third.stem, first.stem + "-3")
        self.assertEqual(len(list(self.notes.glob("*.md"))), 3)

    def test_existing_note_content_survives_a_second_ingest(self):
        # same first six words -> same slug, different tail -> different content
        first = quiet_ingest("alpha bravo charlie delta echo foxtrot first")
        before = first.read_text(encoding="utf-8")
        second = quiet_ingest("alpha bravo charlie delta echo foxtrot second")
        self.assertEqual(second.stem, first.stem + "-2")
        self.assertEqual(first.read_text(encoding="utf-8"), before)
        self.assertIn("second", second.read_text(encoding="utf-8"))

    def test_new_note_links_to_an_earlier_one(self):
        self.add_note("2026-08-02-audit-pricing-again")
        path = quiet_ingest("let us audit pricing again next week")
        self.assertIn("[[2026-08-02-audit-pricing-again]]", path.read_text(encoding="utf-8"))

    def test_builds_a_search_index_without_an_api_key(self):
        quiet_ingest("audit pricing again")
        self.assertTrue((self.brain / ".index" / "brain.db").exists())


if __name__ == "__main__":
    unittest.main()
