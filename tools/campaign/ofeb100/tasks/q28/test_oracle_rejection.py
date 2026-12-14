"""Negative oracle case: a non-integral exact cent result must be rejected, not rounded."""
import importlib.util
from pathlib import Path


def load_expected():
    path = Path(__file__).resolve().with_name("grader.py")
    spec = importlib.util.spec_from_file_location("q28_grader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.expected


def non_integral_payload():
    # Short 2 contracts at 101/3 ticks; buying 1 at 34 ticks realizes
    # (101/3 - 34) * 1 * 1250 = -1250/3 cents, which is not integral.
    return {
        "initial_position": {"qty": -2, "avg_entry_ticks": [101, 3]},
        "local_orders": [{"order_id": "ON", "working_qty": 1, "state": "WORKING"}],
        "as_of_time_ns": 1000,
        "market_max_age_ns": 100,
        "initial_mark_ticks": 34,
        "fee_cents_per_contract": 0,
        "records": [
            {"record_kind": "execution", "event_time_ns": 900, "recv_time_ns": 10,
             "order_id": "ON", "exec_id": "xn", "side": "BUY", "qty": 1,
             "price_ticks": 34},
        ],
    }


def main():
    expected = load_expected()
    try:
        expected(non_integral_payload())
    except ValueError as exc:
        assert "non-integral cents" in str(exc), str(exc)
        print("PASS: non-integral cents rejected: %s" % exc)
    else:
        raise AssertionError("oracle accepted a non-integral cent result")


if __name__ == "__main__":
    main()
