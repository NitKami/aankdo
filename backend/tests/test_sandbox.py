import pandas as pd
import pytest

from app.sandbox import UnsafeCode, run_code

DF = pd.DataFrame({"item": ["a", "b", "a"], "amount": [10, 20, 30]})


def test_runs_normal_pandas():
    out = run_code("result = sales.groupby('item')['amount'].sum().sort_values(ascending=False)", {"sales": DF})
    assert out["result"].to_dict() == {"a": 40, "b": 20}


def test_lambda_and_chart_allowed():
    code = "r = sales.assign(x=sales['amount'].map(lambda v: v * 2))\nresult = r\nchart = {'type': 'bar', 'x': 'item', 'y': 'x'}"
    out = run_code(code, {"sales": DF})
    assert out["chart"]["type"] == "bar"


@pytest.mark.parametrize("code", [
    "import os\nresult = 1",
    "result = open('/etc/passwd').read()",
    "result = sales.__class__",
    "result = ().__class__.__bases__",
    "sales.to_csv('x.csv')\nresult = 1",
    "result = pd.read_csv('secret.csv')",
    "result = eval('1+1')",
    "result = getattr(sales, 'to_csv')",
    "result = sales.eval('amount * 2')",
    "while True:\n    pass\nresult = 1",
])
def test_blocks_unsafe_code(code):
    with pytest.raises(UnsafeCode):
        run_code(code, {"sales": DF})


def test_does_not_modify_original():
    run_code("sales['amount'] = 0\nresult = 1", {"sales": DF})
    assert DF["amount"].sum() == 60
