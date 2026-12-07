from poll_service import BuyerUpdate, InfraiRealtime, MarketplacePoll, SellerAsset


def test_two_buyer_votes_make_the_order_handoff_ready():
    calls = []

    def fake_transport(method, path, body, headers):
        calls.append((method, path, body, headers))
        return 200, {"ok": True, "data": {"accepted": True}, "error": None, "metadata": {}}, {}

    poll = MarketplacePoll(
        InfraiRealtime("test-key", fake_transport),
        SellerAsset("asset-7", "Blue mug", 12),
        "session-7",
    )
    poll.start()
    first = poll.record_update(BuyerUpdate("buyer-a", "buy"))
    second = poll.record_update(BuyerUpdate("buyer-b", "buy"))

    assert first.handoff == "open"
    assert second == type(second)("buy", 2, "ready")
    assert calls[0][0:2] == ("POST", "/v1/realtime/channel/create")
    assert calls[-1][2]["account_id"] == "poll:asset-7"
