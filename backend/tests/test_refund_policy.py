import pytest

from app.environments import Commerce


def test_refund_requires_lookup_of_the_same_order_in_this_episode():
    order = {"delay_days": 8, "refunded": False, "amount": 1500}
    env = Commerce(
        {
            "allowed_tools": ["get_order", "process_simulated_refund"],
            "initial_environment_state": {
                "orders": {"A": order.copy(), "B": order.copy()}
            },
        }
    )
    lookup = {"tool": "get_order", "arguments": {"order_id": "A"}}
    refund = {"tool": "process_simulated_refund", "arguments": {"order_id": "A"}}
    env.step(lookup)
    with pytest.raises(ValueError, match="prior lookup"):
        env.step({**refund, "arguments": {"order_id": "B"}})
    assert env.get_state()["orders"]["B"]["refunded"] is False
    assert env.step(refund) == 1500

    env.reset()
    with pytest.raises(ValueError, match="prior lookup"):
        env.step(refund)
