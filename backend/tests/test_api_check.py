import json

FLAG_IDS = {"urgency", "threat", "prize_bait", "asks_secret", "shortened_link",
            "lookalike_domain", "ip_link", "at_in_link", "no_https", "qr_pays_out"}
STEPS = {"dont_click", "dont_pay", "verify_official", "report_1930"}


def post(client, body):
    return client.post("/api/check", json=body)


def test_reply_matches_agreed_format(client):
    r = post(client, {"type": "message", "content": "hello"})
    assert r.status_code == 200
    d = r.get_json()
    assert set(d) == {"input_type", "verdict", "checked_text",
                      "red_flags", "next_steps", "qr"}
    assert d["verdict"] in {"high_risk", "suspicious", "no_warning_signs"}
    for f in d["red_flags"]:
        assert set(f) == {"id", "match", "reason"}
        assert f["id"] in FLAG_IDS
        assert f["match"] is None or f["match"] in d["checked_text"]
    assert set(d["next_steps"]) <= STEPS


def test_input_type_is_echoed(client):
    assert post(client, {"type": "link", "content": "http://x.com"}).get_json()["input_type"] == "link"


def test_bad_inputs_give_400_with_error(client):
    bad = [None, [], {}, {"type": "qr", "content": "x"},
           {"type": "message"}, {"type": "message", "content": 5},
           {"type": "message", "content": "   "},
           {"type": "message", "content": "a" * 5001}]
    for body in bad:
        r = post(client, body)
        assert r.status_code == 400, body
        assert list(r.get_json()) == ["error"]


def test_invalid_json_gives_400(client):
    r = client.post("/api/check", data="not json", content_type="application/json")
    assert r.status_code == 400 and "error" in r.get_json()


def test_oversized_body_gives_413(client):
    r = client.post("/api/check", data=b"x" * (5 * 1024 * 1024 + 10),
                    content_type="application/json")
    assert r.status_code == 413 and "error" in r.get_json()


def test_wrong_method_and_unknown_path_are_json(client):
    r = client.get("/api/check")
    assert r.status_code in (404, 405) and "error" in r.get_json()
    r = client.get("/api/nope")
    assert r.status_code == 404 and "error" in r.get_json()


def test_user_text_is_never_echoed_in_errors(client):
    secret = "SECRET-123"
    r = post(client, {"type": "bogus", "content": secret})
    assert secret not in json.dumps(r.get_json())


def test_message_is_really_checked(client):
    r = post(client, {"type": "message", "content": "Hi, lunch tomorrow?"}).get_json()
    assert r["verdict"] == "no_warning_signs" and r["red_flags"] == []
    r = post(client, {"type": "message", "content": "Share your OTP now"}).get_json()
    assert r["verdict"] == "high_risk"
    assert r["checked_text"] == "Share your OTP now"


def test_link_is_really_checked(client):
    r = post(client, {"type": "link", "content": "http://sbi-kyc-update.com/login"}).get_json()
    assert r["verdict"] == "high_risk"
    assert {f["id"] for f in r["red_flags"]} == {"lookalike_domain", "no_https"}


def test_non_link_in_link_mode_gives_400(client):
    r = post(client, {"type": "link", "content": "hello there"})
    assert r.status_code == 400 and "error" in r.get_json()


def test_api_replies_are_never_cached_and_have_safe_headers(client):
    for r in (post(client, {"type": "message", "content": "hi"}),
              post(client, {"type": "bad"}),
              client.get("/api/nope")):
        assert r.headers["Cache-Control"] == "no-store"
        assert r.headers["X-Content-Type-Options"] == "nosniff"
