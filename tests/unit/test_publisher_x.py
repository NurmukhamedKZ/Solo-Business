from unittest.mock import MagicMock

import pytest

from apps.mcp_servers.publisher_x.server import PublishError, XPublisher


def test_post_tweet_returns_external_id():
    fake_resp = MagicMock()
    fake_resp.data = {"id": "1234567890"}
    fake_client = MagicMock()
    fake_client.create_tweet.return_value = fake_resp

    pub = XPublisher(client=fake_client)
    out = pub.post_tweet("hello world")
    assert out == {"ok": True, "external_id": "1234567890"}
    fake_client.create_tweet.assert_called_once_with(text="hello world")


def test_post_tweet_raises_on_too_long():
    pub = XPublisher(client=MagicMock())
    with pytest.raises(PublishError):
        pub.post_tweet("a" * 281)


def test_post_tweet_translates_api_error():
    fake_client = MagicMock()
    fake_client.create_tweet.side_effect = RuntimeError("rate limit exceeded")
    pub = XPublisher(client=fake_client)
    with pytest.raises(PublishError) as exc:
        pub.post_tweet("hi")
    assert "rate limit" in str(exc.value).lower()
