"""Optional step 6: a small learned classifier (TF-IDF + logistic regression),
written with numpy only so it is short enough to explain line by line.

It is an EXPERIMENT, not part of /api/check: the agreed reply format needs a
named red flag for every warning, and a statistical score can't give one.
Run `python ml.py` to see, with cross-validation, whether it helps the rules.
"""
import re
import sys
from pathlib import Path

import numpy as np

from evaluate import DEFAULT_CSV, load_rows, run_row


def tokens(text):
    """Lowercase words plus word pairs ("kyc expires" -> "kyc_expires")."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return words + [a + "_" + b for a, b in zip(words, words[1:])]


class TextClassifier:
    def __init__(self, epochs=400, lr=1.0, l2=0.01):
        self.epochs, self.lr, self.l2 = epochs, lr, l2

    # -- TF-IDF: turn text into numbers --
    def _vectorize(self, texts):
        X = np.zeros((len(texts), len(self.vocab)))
        for i, text in enumerate(texts):
            for tok in tokens(text):
                j = self.vocab.get(tok)
                if j is not None:
                    X[i, j] += 1
        X = np.log1p(X)                          # damp repeated words
        X *= self.idf                            # rare words count for more
        norms = np.linalg.norm(X, axis=1, keepdims=True)
        return X / np.where(norms == 0, 1, norms)  # equal-length vectors

    def fit(self, texts, labels):
        """labels: 1 = scam, 0 = genuine. The vocabulary comes from training
        text only."""
        docs = [set(tokens(t)) for t in texts]
        vocab = sorted(set().union(*docs))
        self.vocab = {tok: i for i, tok in enumerate(vocab)}
        df = np.array([sum(tok in d for d in docs) for tok in vocab])
        self.idf = np.log((1 + len(docs)) / (1 + df)) + 1
        X, y = self._vectorize(texts), np.asarray(labels, float)

        # -- logistic regression by gradient descent --
        # Weight classes equally so a few scams aren't drowned by genuine text.
        n = len(y)
        sw = np.where(y == 1, n / (2 * y.sum()), n / (2 * (n - y.sum())))
        self.w, self.b = np.zeros(X.shape[1]), 0.0
        for _ in range(self.epochs):
            p = 1 / (1 + np.exp(-(X @ self.w + self.b)))
            err = sw * (p - y)
            self.w -= self.lr * (X.T @ err / sw.sum() + self.l2 * self.w)
            self.b -= self.lr * err.sum() / sw.sum()
        return self

    def predict_proba(self, texts):
        """Chance (0..1) that each text is a scam."""
        return 1 / (1 + np.exp(-(self._vectorize(texts) @ self.w + self.b)))

    def top_words(self, k=8):
        """The words that push hardest toward 'scam' (to explain the model)."""
        inv = {i: t for t, i in self.vocab.items()}
        return [inv[i] for i in np.argsort(-self.w)[:k]]


def cross_validate(rows, folds=5, threshold=0.5, seed=0):
    """Out-of-fold predictions: every row is scored by a model that never
    saw it. Returns a list of (rules_flagged, ml_flagged, is_scam, line_no)."""
    texts = [r[2] for r in rows]
    y = np.array([r[3] == "scam" for r in rows], int)
    rng = np.random.default_rng(seed)
    fold_of = np.zeros(len(rows), int)
    for cls in (0, 1):  # stratified: spread each class across the folds
        idx = rng.permutation(np.where(y == cls)[0])
        fold_of[idx] = np.arange(len(idx)) % folds
    out = []
    for f in range(folds):
        train, test = np.where(fold_of != f)[0], np.where(fold_of == f)[0]
        model = TextClassifier().fit([texts[i] for i in train], y[train])
        probs = model.predict_proba([texts[i] for i in test])
        for i, p in zip(test, probs):
            reply = run_row(rows[i][1], rows[i][2])
            rules = reply is not None and reply["verdict"] != "no_warning_signs"
            out.append((rules, bool(p >= threshold), bool(y[i]), rows[i][0]))
    return out


def summarize(results, pick):
    scams = [r for r in results if r[2]]
    genuine = [r for r in results if not r[2]]
    return (sum(pick(r) for r in scams), len(scams),
            sum(pick(r) for r in genuine), len(genuine))


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_CSV
    rows, _bad = load_rows(path)
    results = cross_validate(rows)
    print("5-fold cross-validation (each example scored by a model that never saw it)\n")
    for name, pick in [("Rules only", lambda r: r[0]),
                       ("Classifier only", lambda r: r[1]),
                       ("Rules OR classifier", lambda r: r[0] or r[1])]:
        c, s, fa, g = summarize(results, pick)
        print(f"{name:20} scams caught {c}/{s}   false alarms {fa}/{g}")
    print("\nWords the model links most to scams:",
          ", ".join(TextClassifier().fit([r[2] for r in rows],
                    [r[3] == "scam" for r in rows]).top_words()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
