"""Unit tests for tokenizer, stopwords, relevance weights and tie-break key."""

from __future__ import annotations

import unittest

from ontopunk.core import ranking


class TokenizerTests(unittest.TestCase):
    def test_lowercase_split_and_length(self):
        self.assertEqual(
            ranking.tokenize("Refund retries MUST never exceed 60 seconds!"),
            ["refund", "retries", "must", "never", "exceed", "60", "seconds"],
        )
        self.assertEqual(ranking.tokenize("snake_case-name.dot"), ["snake", "case", "name", "dot"])
        self.assertEqual(ranking.tokenize("a b c1 d22"), ["c1", "d22"])
        self.assertEqual(ranking.tokenize("the and with for from"), [])
        self.assertEqual(ranking.tokenize(""), [])
        self.assertEqual(ranking.tokenize(None), [])

    def test_no_stemming(self):
        self.assertNotEqual(ranking.tokenize("refunds"), ranking.tokenize("refund"))
        self.assertEqual(ranking.tokenize("refunds"), ["refunds"])

    def test_distinct_tokens_sorted(self):
        self.assertEqual(
            ranking.distinct_tokens("Retry refund retry RETRY!"),
            ["refund", "retry"],
        )

    def test_normalize_phrase(self):
        self.assertEqual(ranking.normalize_phrase("  Refund \t  Lifecycle\n"), "refund lifecycle")
        self.assertEqual(ranking.normalize_phrase(None), "")

    def test_unicode_tokens(self):
        self.assertEqual(
            ranking.tokenize("Café naïve 重试 résumé"),
            ["café", "naïve", "重试", "résumé"],
        )
        self.assertEqual(
            ranking.tokenize("CAFÉ_naïve"), ["café", "naïve"]
        )
        self.assertEqual(
            ranking.tokenize("请重试 退款流程"), ["请重试", "退款流程"]
        )

    def test_phrase_in_unicode(self):
        self.assertTrue(
            ranking.phrase_in(
                ranking.normalize_phrase("The CAFÉ Naïve"),
                ranking.normalize_phrase("café naïve"),
            )
        )
        self.assertFalse(
            ranking.phrase_in(
                ranking.normalize_phrase("café naïvely"),
                ranking.normalize_phrase("café naïve"),
            )
        )
        self.assertTrue(ranking.phrase_in("please 重试 now", "重试"))
        self.assertFalse(ranking.phrase_in("重试中", "重试"))
        self.assertFalse(ranking.phrase_in("请重试", "重试"))

    def test_phrase_boundaries(self):
        self.assertTrue(ranking.phrase_in("fix refund lifecycle bug", "refund lifecycle"))
        self.assertTrue(ranking.phrase_in("see billing/refunds now", "billing/refunds"))
        self.assertTrue(ranking.phrase_in("refund, then", "refund"))
        self.assertTrue(ranking.phrase_in("refund_now", "refund"))
        self.assertFalse(ranking.phrase_in("refund lifecycle", "refunds"))
        self.assertFalse(ranking.phrase_in("billing refunds", "billing/refunds"))
        self.assertFalse(ranking.phrase_in("", "refund"))
        self.assertFalse(ranking.phrase_in("refund", ""))


class RelevanceTests(unittest.TestCase):
    def test_page_phrase_title_bonus(self):
        score, components = ranking.page_relevance(
            "Refund lifecycle", "billing/refunds", "billing", "refunds",
            "", [], ranking.distinct_tokens("refund lifecycle"), "refund lifecycle",
        )
        self.assertEqual(score, 40)
        self.assertEqual(
            components,
            {
                "phrase": 20,
                "title": 20,
                "body": 0,
                "anchors": 0,
                "tokens": 0,
                "note_reference": 0,
            },
        )
        self.assertEqual(sum(components.values()), score)

    def test_page_phrase_id_bonus_only(self):
        score, components = ranking.page_relevance(
            "X", "d/p", "d", "p", "", [], ranking.distinct_tokens("d/p"), "d/p"
        )
        self.assertEqual(score, 20)
        self.assertEqual(components["phrase"], 20)
        self.assertEqual(components["title"], 0)

    def test_page_token_weights_and_additivity(self):
        score, components = ranking.page_relevance(
            "alpha notes", "d/gamma", "beta", "gamma", "delta", ["src/omega.py"],
            ranking.distinct_tokens("alpha beta gamma delta omega"),
            "alpha beta gamma delta omega",
        )
        self.assertEqual(
            components,
            {
                "phrase": 0,
                "title": 30,
                "body": 4,
                "anchors": 2,
                "tokens": 0,
                "note_reference": 0,
            },
        )
        self.assertEqual(score, 36)

    def test_page_token_bonuses_stack_and_distinct_tokens(self):
        score, components = ranking.page_relevance(
            "alpha note", "d/p", "d", "p", "alpha", ["alpha.py"],
            ranking.distinct_tokens("alpha alpha"), "alpha alpha",
        )
        self.assertEqual(components["title"], 10)
        self.assertEqual(components["body"], 4)
        self.assertEqual(components["anchors"], 2)
        self.assertEqual(score, 16)

    def test_candidate_token_and_reference_bonus(self):
        score, components = ranking.candidate_relevance(
            "note", "refund retry", tokens=ranking.distinct_tokens("refund retry refund"),
        )
        self.assertEqual(score, 12)
        self.assertEqual(components["tokens"], 12)
        self.assertEqual(components["note_reference"], 0)

        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="billing/refunds", note_domain="billing",
            tokens=ranking.distinct_tokens("billing"),
            matched_page_ids={"billing/refunds", "ops/runbook"},
            matched_domains={"billing", "ops"},
        )
        self.assertEqual(score, 10)
        self.assertEqual(components["note_reference"], 10)
        self.assertEqual(components["tokens"], 0)

        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="billing/refunds", note_domain=None,
            tokens=ranking.distinct_tokens("billing/refunds"),
            matched_page_ids={"billing/refunds"}, matched_domains={"billing"},
        )
        self.assertEqual(components["note_reference"], 10)
        self.assertEqual(score, 10)

    def test_candidate_reference_matches_matched_pages_or_domains(self):
        # (a) page match only
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="ops/runbook", note_domain="billing",
            matched_page_ids={"ops/runbook"}, matched_domains={"ops"},
        )
        self.assertEqual(components["note_reference"], 10)
        self.assertEqual(score, 10)

        # (b) domain match only
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page=None, note_domain="ops",
            matched_page_ids={"ops/runbook"}, matched_domains={"ops"},
        )
        self.assertEqual(components["note_reference"], 10)
        self.assertEqual(score, 10)

        # (c) both match -> +10 once
        score, components = ranking.candidate_relevance(
            "note", "billing refunds", note_page="billing/refunds", note_domain="billing",
            tokens=ranking.distinct_tokens("billing refunds"),
            matched_page_ids={"billing/refunds"}, matched_domains={"billing"},
        )
        self.assertEqual(components["note_reference"], 10)
        self.assertEqual(components["tokens"], 12)

        # (d) dangling references -> no bonus
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="ops/missing", note_domain="ghost",
            matched_page_ids={"ops/runbook"}, matched_domains={"ops"},
        )
        self.assertEqual(components["note_reference"], 0)
        self.assertEqual(score, 0)

        # (e) reference exists but its page/domain is not in the matched set
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="billing/p", note_domain="billing",
            matched_page_ids={"ops/runbook"}, matched_domains={"ops"},
        )
        self.assertEqual(components["note_reference"], 0)
        self.assertEqual(score, 0)

        # no page matched at all (empty matched sets) -> no bonus
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="billing/refunds", note_domain="billing",
            matched_page_ids=set(), matched_domains=set(),
        )
        self.assertEqual(components["note_reference"], 0)

        # empty refs never match empty strings in the matched sets
        score, components = ranking.candidate_relevance(
            "note", "unrelated", note_page="", note_domain=None,
            matched_page_ids={""}, matched_domains={""},
        )
        self.assertEqual(components["note_reference"], 0)

    def test_snippet_fields_scored_and_no_note_reference(self):
        score, components = ranking.candidate_relevance(
            "snippet", "alpha", term="beta", source_path="src/gamma.py",
            note_page="billing/refunds", note_domain="billing",
            tokens=ranking.distinct_tokens("alpha beta gamma billing"),
            matched_page_ids={"billing/refunds"}, matched_domains={"billing"},
        )
        self.assertEqual(score, 18)
        self.assertEqual(components["tokens"], 18)
        self.assertEqual(components["note_reference"], 0)
        score0, components0 = ranking.candidate_relevance(
            "snippet", "alpha", term="", source_path="", tokens=ranking.distinct_tokens("delta"),
        )
        self.assertEqual(score0, 0)
        self.assertEqual(components0, ranking.empty_components())

    def test_empty_query_scores_zero(self):
        score, components = ranking.page_relevance(
            "Refund", "d/p", "d", "p", "refund", ["refund.py"], [], ""
        )
        self.assertEqual(score, 0)
        self.assertEqual(components, ranking.empty_components())
        score, components = ranking.candidate_relevance(
            "note", "refund", tokens=[]
        )
        self.assertEqual(score, 0)

    def test_phrase_punctuation_and_boundaries(self):
        score, components = ranking.page_relevance(
            "Refund retry", "d/p", "d", "p", "", [], ["refund", "retry"],
            "please refund retry!",
        )
        self.assertEqual(components["phrase"], 20)
        self.assertEqual(components["title"], 20)
        self.assertEqual(score, 40)

        score, components = ranking.page_relevance(
            "Refund-retry", "d/p", "d", "p", "", [], ["refund", "retry"],
            "refund retry",
        )
        self.assertEqual(components["phrase"], 0)
        self.assertEqual(components["title"], 20)
        self.assertEqual(score, 20)

        score, components = ranking.page_relevance(
            "Refund retry!", "d/p", "d", "p", "", [], ["refund", "retry"],
            "refund retry",
        )
        self.assertEqual(components["phrase"], 0)
        self.assertEqual(components["title"], 20)

        score, components = ranking.page_relevance(
            "Refund retry", "d/p", "d", "p", "", [], ["refund", "retry"],
            "refund, retry?",
        )
        self.assertEqual(components["phrase"], 0)
        self.assertEqual(components["title"], 20)

        score, components = ranking.page_relevance(
            "X", "d/refund.retry", "d", "refund.retry", "", [],
            ["refund", "retry"], "refund retry",
        )
        self.assertEqual(components["phrase"], 0)
        self.assertEqual(components["title"], 20)

        score, components = ranking.page_relevance(
            "Refund", "d/p", "d", "p", "", [], ["refunding"], "refunding"
        )
        self.assertEqual(components["phrase"], 0)
        self.assertEqual(score, 0)


class ResultKeyTests(unittest.TestCase):
    def test_tie_break_order_and_feedback_never_beats_tier_or_freshness(self):
        entries = [
            {"id": "b", "score": 10, "tier": 2, "freshness": 2, "helpful_net": 0, "included": 0},
            {"id": "a", "score": 10, "tier": 2, "freshness": 2, "helpful_net": 0, "included": 0},
            {"id": "c", "score": 10, "tier": 2, "freshness": 2, "helpful_net": 1, "included": 0},
            {"id": "d", "score": 10, "tier": 2, "freshness": 2, "helpful_net": 0, "included": 5},
            {"id": "e", "score": 10, "tier": 2, "freshness": 1, "helpful_net": 50, "included": 99},
            {"id": "f", "score": 10, "tier": 1, "freshness": 2, "helpful_net": 50, "included": 99},
            {"id": "g", "score": 11, "tier": 0, "freshness": 0, "helpful_net": -5, "included": 0},
            {"id": "h", "score": 10, "tier": 0, "freshness": 2, "helpful_net": 99, "included": 99},
        ]
        entries.sort(
            key=lambda entry: ranking.result_key(
                entry["score"],
                entry["tier"],
                entry["freshness"],
                entry["helpful_net"],
                entry["included"],
                entry["id"],
            )
        )
        self.assertEqual(
            [entry["id"] for entry in entries],
            ["g", "c", "d", "a", "b", "e", "f", "h"],
        )


if __name__ == "__main__":
    unittest.main()
