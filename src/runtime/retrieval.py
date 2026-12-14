"""Deterministic BM25 over an authorized, per-request view of proof originals."""

from collections import Counter, defaultdict
import json
import math
import re

_WORD = re.compile(r"[\u3400-\u9fff]+|[^\W_]+(?:[._-][^\W_]+)*|[∃∀≤≥∈⊂∑]", re.UNICODE)


def tokens(text):
    for word in _WORD.findall(text.casefold()):
        if "\u3400" <= word[0] <= "\u9fff":
            yield from word
            yield from (word[i:i+2] for i in range(len(word) - 1))
        else:
            yield word


def rank(query, documents):
    """Keep exact identifiers discoverable even if tokenized as a compound."""
    terms = set(tokens(query))
    phrase = query.casefold()
    rows, df = [], Counter()
    for row, text in documents:
        words = Counter(tokens(text))
        hit = terms.intersection(words)
        df.update(hit)
        rows.append((row, sum(words.values()), {w: words[w] for w in hit}, phrase in text.casefold()))
    n = len(rows)
    average = sum(r[1] for r in rows) / max(n, 1) or 1
    ranked = []
    for row, size, counts, exact in rows:
        if not counts and not exact:
            continue
        score = sum(math.log1p((n - df[word] + .5) / (df[word] + .5))
                    * freq * 2.2 / (freq + 1.2 * (.25 + .75 * size / average))
                    for word, freq in counts.items())
        ranked.append((score + 2 * exact, row))
    return [row for _, row in sorted(ranked, key=lambda pair: -pair[0])]


_DEFINITIONS = re.compile(r"^`{3}pace-definitions[ \t]*\n(.*?)^`{3}[ \t]*$", re.M | re.S)
_FIELDS = ("symbol", "definition", "scope", "depends_on", "quantifiers", "assumptions")


def glossary(originals):
    """Advisory declarations stay in their authored documents, including disagreements."""
    variants = defaultdict(set)
    result = []
    for ref, text in originals:
        for block in _DEFINITIONS.findall(text):
            try:
                items = json.loads(block)
            except ValueError:
                continue
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                row = {key: item[key].strip()[:600] for key in _FIELDS if isinstance(item.get(key), str)}
                if not all(row.get(key) for key in _FIELDS[:3]):
                    continue
                variants[row["symbol"]].add(json.dumps(row, sort_keys=True))
                result.append({**row, "kind": "definition", "source_ref": ref})
    for row in result:
        yield {**row, "compare_scopes": len(variants[row["symbol"]]) > 1}
