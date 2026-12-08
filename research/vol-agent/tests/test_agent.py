"""Fill-logic and no-edge checks. Run: python -m pytest research/vol-agent -q"""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("agent", HERE / "agent.py")
agent = importlib.util.module_from_spec(spec)
import sys; sys.modules["agent"] = agent
spec.loader.exec_module(agent)


def bars(prices_hl, start=600):
    mod = np.arange(start, start + len(prices_hl))
    h = np.array([p[0] for p in prices_hl], float)
    l = np.array([p[1] for p in prices_hl], float)
    o = (h + l) / 2
    c = o.copy()
    return mod, o, h, l, c


def test_stop_wins_when_both_hit_in_one_bar():
    mod, o, h, l, c = bars([(100, 100), (111, 89)])
    px, j, why = agent.simulate_exit(1, 100.0, 0, mod, o, h, l, c, 10, 10, 1)
    assert why == "stop" and px == 90 - 0.25


def test_target_needs_trade_through_and_not_in_entry_bar():
    mod, o, h, l, c = bars([(120, 100), (110, 100), (110.25, 100)])
    px, j, why = agent.simulate_exit(1, 100.0, 0, mod, o, h, l, c, 10, 50, 1)
    assert why == "target" and j == 2 and px == 110


def test_time_exit_at_1555():
    n = agent._minutes("15:55") - 600 + 5
    mod, o, h, l, c = bars([(100.5, 99.5)] * n)
    px, j, why = agent.simulate_exit(1, 100.0, 0, mod, o, h, l, c, 10, 10, 1)
    assert why == "time" and mod[j] == agent._minutes("15:55")


def test_menu_respects_brief():
    m = agent.menu()
    assert len(m) == 108
    assert all(s.target >= 0.2 and s.stop > 0 for s in m)


def test_no_edge_on_random_walk(tmp_path):
    pytest.importorskip("pyarrow")
    spec2 = importlib.util.spec_from_file_location("synthetic", HERE / "synthetic.py")
    syn = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(syn)
    df = syn.make(start="2022-01-03", end="2024-06-28", seed=3)
    p = tmp_path / "s.parquet"
    df.to_parquet(p, index=False)
    daily, arrays = agent.days(agent.load_bars(p))
    tr = agent.trades(daily, arrays)
    _, taken = agent.walk_forward(tr)
    port = agent.portfolio(taken)
    assert agent.random_baseline_p(port)["p_value"] > 0.05
