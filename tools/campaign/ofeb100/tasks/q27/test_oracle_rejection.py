"""Negative oracle case: a non-integral exact cent result must be rejected, not rounded."""
import importlib.util
from pathlib import Path


def load_expected():
    path = Path(__file__).resolve().with_name("grader.py")
    spec = importlib.util.spec_from_file_location("q27_grader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.expected


def non_integral_payload():
    # Short 1 contract at 301/3 ticks, bought back at 100 ticks:
    # realised P&L is (301/3 - 100) * 1 * 1250 = 1250/3 cents, not integral.
    return {
        "initial_position": {"qty": -1, "avg_entry_ticks": [301, 3]},
        "chain": {"root_order_id": "R", "side": "BUY", "initial_qty": 1, "initial_price_ticks": 100},
        "mark_ticks": 100,
        "fee_cents_per_contract": 0,
        "events": [
            {"kind": "SUBMIT", "order_id": "R", "event_time_ns": 10, "recv_time_ns": 10},
            {"kind": "FILL", "order_id": "R", "exec_id": "nr1", "side": "BUY",
             "qty": 1, "price_ticks": 100, "event_time_ns": 20, "recv_time_ns": 20},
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
