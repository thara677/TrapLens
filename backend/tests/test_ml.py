from evaluate import DEFAULT_CSV, load_rows
from ml import TextClassifier, cross_validate, summarize, tokens

SCAM = ["claim your prize now", "verify your account now urgent", "you won a prize claim now"]
OK = ["lunch tomorrow at one", "your parcel arrives tomorrow", "see you at lunch"]


def test_tokens_include_word_pairs():
    assert tokens("KYC expires!") == ["kyc", "expires", "kyc_expires"]


def test_learns_a_tiny_example_and_probabilities_are_valid():
    m = TextClassifier().fit(SCAM + OK, [1, 1, 1, 0, 0, 0])
    p = m.predict_proba(["claim your prize", "lunch tomorrow"])
    assert 0 <= p.min() and p.max() <= 1
    assert p[0] > 0.5 > p[1]


def test_unseen_words_do_not_crash():
    m = TextClassifier().fit(SCAM + OK, [1, 1, 1, 0, 0, 0])
    assert m.predict_proba(["zzz qqq"]).shape == (1,)


def test_training_is_deterministic():
    a = TextClassifier().fit(SCAM + OK, [1, 1, 1, 0, 0, 0]).predict_proba(["claim now"])
    b = TextClassifier().fit(SCAM + OK, [1, 1, 1, 0, 0, 0]).predict_proba(["claim now"])
    assert (a == b).all()


def test_cross_validation_scores_every_row_once():
    rows, _ = load_rows(DEFAULT_CSV)
    results = cross_validate(rows)
    assert sorted(r[3] for r in results) == sorted(r[0] for r in rows)
    c, s, fa, g = summarize(results, lambda r: r[1])
    assert s + g == len(rows)
