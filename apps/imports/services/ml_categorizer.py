import math
import re
from collections import Counter, defaultdict


def _tokenize(text: str) -> list[str]:
    """Extract word tokens and character 3-grams for fuzzy merchant matching."""
    cleaned = re.sub(r'[^a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ]+', ' ', (text or '').lower()).strip()
    if not cleaned:
        return []
    tokens = []
    for word in cleaned.split():
        if len(word) >= 2:
            tokens.append(f'w:{word}')
        if len(word) >= 3:
            for i in range(len(word) - 2):
                tokens.append(f'c:{word[i:i + 3]}')
    return tokens


class LocalExpenseClassifier:
    """Lightweight pure-Python TF-IDF k-NN classifier trained on categorized expenses."""

    def __init__(self, labeled_samples: list[tuple[str, str]], min_confidence: float = 0.25):
        self.min_confidence = min_confidence
        self.idf: dict[str, float] = {}
        self.examples: list[tuple[dict[str, float], str]] = []
        self._fit(labeled_samples)

    def _fit(self, samples: list[tuple[str, str]]) -> None:
        if not samples:
            return
        doc_freq: Counter[str] = Counter()
        seen_pairs: set[tuple[str, str]] = set()
        tokenized_docs: list[tuple[list[str], str]] = []

        for name, cat in samples:
            norm_name = ' '.join((name or '').lower().split())
            if not norm_name or not cat or (norm_name, cat) in seen_pairs:
                continue
            tokens = _tokenize(norm_name)
            if not tokens:
                continue
            seen_pairs.add((norm_name, cat))
            tokenized_docs.append((tokens, cat))
            doc_freq.update(set(tokens))

        n_docs = len(tokenized_docs)
        if n_docs == 0:
            return

        self.idf = {
            tok: math.log((n_docs + 1) / (df + 1)) + 1.0
            for tok, df in doc_freq.items()
        }

        for tokens, cat in tokenized_docs:
            tf = Counter(tokens)
            vec = {tok: count * self.idf[tok] for tok, count in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values()))
            if norm > 0:
                self.examples.append(({tok: v / norm for tok, v in vec.items()}, cat))

    def predict_with_details(self, text: str) -> tuple[str, int]:
        """Return (category, confidence_pct) using top-3 TF-IDF cosine similarity."""
        if not self.examples:
            return '', 0
        tokens = _tokenize(text)
        if not tokens:
            return '', 0

        tf = Counter(tokens)
        vec = {tok: count * self.idf[tok] for tok, count in tf.items() if tok in self.idf}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm == 0:
            return '', 0
        query = {tok: v / norm for tok, v in vec.items()}

        scored: list[tuple[float, str]] = []
        for ex_vec, cat in self.examples:
            score = sum(val * ex_vec.get(tok, 0.0) for tok, val in query.items())
            if score > 0:
                scored.append((score, cat))

        if not scored:
            return '', 0

        scored.sort(key=lambda item: item[0], reverse=True)
        top_k = scored[:3]
        cat_votes: dict[str, float] = defaultdict(float)
        for score, cat in top_k:
            cat_votes[cat] += score

        best_cat = max(cat_votes.items(), key=lambda item: item[1])[0]
        best_score = max(score for score, cat in top_k if cat == best_cat)
        if best_score < self.min_confidence:
            return '', 0
        return best_cat, min(99, round(best_score * 100))

    def predict(self, text: str) -> str:
        """Return best matching category name if similarity meets min_confidence."""
        cat, _pct = self.predict_with_details(text)
        return cat
