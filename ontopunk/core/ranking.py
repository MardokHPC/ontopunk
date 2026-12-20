"""Ranking: tokenizer, stopwords, relevance weights and tie-break key."""

from __future__ import annotations

import re

STOPWORDS = frozenset(
    (
        "about",
        "after",
        "again",
        "all",
        "also",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "done",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "itself",
        "just",
        "me",
        "more",
        "most",
        "my",
        "myself",
        "no",
        "nor",
        "not",
        "now",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
    )
)

TOKEN_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)

PAGE_PHRASE_BONUS = 20
PAGE_TITLE_TOKEN_BONUS = 10
PAGE_BODY_TOKEN_BONUS = 4
PAGE_ANCHOR_TOKEN_BONUS = 2
CANDIDATE_TOKEN_BONUS = 6
CANDIDATE_NOTE_REFERENCE_BONUS = 10

COMPONENT_KEYS = ("phrase", "title", "body", "anchors", "tokens", "note_reference")


def tokenize(text):
    """Lowercase, split on non-alphanumeric runs, keep length >= 2, drop stopwords."""
    if not isinstance(text, str):
        return []
    tokens = []
    for match in TOKEN_PATTERN.finditer(text.lower()):
        token = match.group(0)
        if len(token) < 2 or token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def distinct_tokens(text):
    """Sorted distinct tokens of text."""
    return sorted(set(tokenize(text)))


def normalize_phrase(text):
    """Lowercase, collapse whitespace, trim (for whole-phrase matching)."""
    if not isinstance(text, str):
        return ""
    return " ".join(text.lower().split())


def phrase_in(query_norm, phrase_norm):
    """True when phrase appears in query on alphanumeric token boundaries."""
    if not query_norm or not phrase_norm:
        return False
    pattern = r"(?<![^\W_])" + re.escape(phrase_norm) + r"(?![^\W_])"
    return re.search(pattern, query_norm) is not None


def empty_components():
    return {
        "phrase": 0,
        "title": 0,
        "body": 0,
        "anchors": 0,
        "tokens": 0,
        "note_reference": 0,
    }


def page_relevance(title, page_id, domain, slug, body, anchor_paths, tokens, query_norm):
    """Return (score, components) for a page against distinct query tokens."""
    components = empty_components()
    if query_norm:
        title_phrase = normalize_phrase(title or "")
        id_phrase = normalize_phrase(page_id or "")
        if (title_phrase and phrase_in(query_norm, title_phrase)) or (
            id_phrase and phrase_in(query_norm, id_phrase)
        ):
            components["phrase"] = PAGE_PHRASE_BONUS
    title_tokens = set(tokenize((title or "") + " " + (domain or "") + " " + (slug or "")))
    body_tokens = set(tokenize(body or ""))
    anchor_tokens = set()
    for path in anchor_paths or ():
        anchor_tokens.update(tokenize(path))
    for token in sorted(set(tokens)):
        if token in title_tokens:
            components["title"] += PAGE_TITLE_TOKEN_BONUS
        if token in body_tokens:
            components["body"] += PAGE_BODY_TOKEN_BONUS
        if token in anchor_tokens:
            components["anchors"] += PAGE_ANCHOR_TOKEN_BONUS
    score = (
        components["phrase"]
        + components["title"]
        + components["body"]
        + components["anchors"]
    )
    return score, components


def candidate_relevance(
    kind,
    text,
    term=None,
    source_path=None,
    note_page=None,
    note_domain=None,
    tokens=(),
    matched_page_ids=(),
    matched_domains=(),
):
    """Return (score, components) for a candidate against distinct query tokens.

    A note (never a snippet) gets one ``note_reference`` bonus when its
    ``note_page`` is one of ``matched_page_ids`` or its ``note_domain`` is one
    of ``matched_domains`` (the pages that matched the same query/filters).
    """
    components = empty_components()
    candidate_tokens = set(tokenize(text or ""))
    if kind == "snippet":
        candidate_tokens.update(tokenize(term or ""))
        candidate_tokens.update(tokenize(source_path or ""))
    matching = 0
    for token in sorted(set(tokens)):
        if token in candidate_tokens:
            matching += 1
    components["tokens"] = CANDIDATE_TOKEN_BONUS * matching
    if kind == "note":
        page_ref = note_page.strip() if isinstance(note_page, str) else ""
        domain_ref = note_domain.strip() if isinstance(note_domain, str) else ""
        if (page_ref and page_ref in matched_page_ids) or (
            domain_ref and domain_ref in matched_domains
        ):
            components["note_reference"] = CANDIDATE_NOTE_REFERENCE_BONUS
    score = components["tokens"] + components["note_reference"]
    return score, components


def result_key(score, tier, freshness, helpful_net, included, item_id):
    """Sort key: relevance, tier, freshness, helpful_net, included desc; id asc."""
    return (
        -score,
        -tier,
        -freshness,
        -helpful_net,
        -included,
        item_id,
    )
