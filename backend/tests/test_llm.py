from app.llm import _parse_json


def test_parses_invalid_escaped_quotes():
    raw = '{"code": "x = sales[\\\'date\\\'].max()\\nresult = x"}'
    assert _parse_json(raw)["code"] == "x = sales['date'].max()\nresult = x"


def test_parses_fenced_and_wrapped_json():
    assert _parse_json('Sure:\n```json\n{"code": null, "reply": "hi"}\n```')["reply"] == "hi"
    assert _parse_json('{"a": 1} and some trailing words') == {"a": 1}


def test_reply_language():
    from app.agent import reply_language
    assert reply_language("Which day of the week is busiest?") == "English"
    assert reply_language("Sabse zyada udhaar kiska baaki hai?").startswith("Hinglish")
    assert reply_language("पिछले महीने कितनी बिक्री हुई?").startswith("Hindi")
