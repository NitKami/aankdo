from app.llm import _parse_json


def test_parses_invalid_escaped_quotes():
    raw = '{"code": "x = sales[\\\'date\\\'].max()\\nresult = x"}'
    assert _parse_json(raw)["code"] == "x = sales['date'].max()\nresult = x"


def test_parses_fenced_and_wrapped_json():
    assert _parse_json('Sure:\n```json\n{"code": null, "reply": "hi"}\n```')["reply"] == "hi"
    assert _parse_json('{"a": 1} and some trailing words') == {"a": 1}
