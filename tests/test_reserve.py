from unittest.mock import Mock

import pytest

from utils import reserve


def test_slider_reservation_stops_before_request(monkeypatch):
    client = reserve(enable_slider=True)
    request = Mock(side_effect=AssertionError("Unexpected network request"))
    monkeypatch.setattr(client.requests, "request", request)

    with pytest.raises(RuntimeError, match="请在学习通官方页面完成预约"):
        client.submit(["09:00", "13:00"], "test-room", "123", action=False)

    request.assert_not_called()


@pytest.mark.parametrize("accepted", [True, False])
def test_submit_returns_mocked_booking_result(monkeypatch, accepted):
    client = reserve(max_attempt=1)
    request = Mock(side_effect=AssertionError("Unexpected network request"))
    submit = Mock(return_value=accepted)
    monkeypatch.setattr(client.requests, "request", request)
    monkeypatch.setattr(client, "_get_page_token", Mock(return_value=("mock-token", "mock-value")))
    monkeypatch.setattr(client, "get_submit", submit)

    result = client.submit(["09:00", "13:00"], "test-room", "123", action=False)

    assert result is accepted
    submit.assert_called_once()
    assert submit.call_args.kwargs["seatid"] == "123"
    request.assert_not_called()
