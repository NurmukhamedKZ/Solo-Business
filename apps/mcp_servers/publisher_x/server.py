from typing import Any

import tweepy
from fastmcp import FastMCP

from apps.shared.config import get_settings


class PublishError(Exception):
    pass


class XPublisher:
    def __init__(self, client: Any):
        self.client = client

    def post_tweet(self, text: str) -> dict:
        if len(text) > 280:
            raise PublishError(f"tweet too long: {len(text)} chars (max 280)")
        try:
            resp = self.client.create_tweet(text=text)
        except Exception as e:
            raise PublishError(str(e)) from e
        tid = resp.data.get("id") if hasattr(resp, "data") and resp.data else None
        if not tid:
            raise PublishError(f"unexpected response shape: {resp!r}")
        return {"ok": True, "external_id": str(tid)}


mcp = FastMCP("publisher-x")


def _publisher() -> XPublisher:
    s = get_settings()
    client = tweepy.Client(
        consumer_key=s.x_api_key,
        consumer_secret=s.x_api_secret,
        access_token=s.x_access_token,
        access_token_secret=s.x_access_token_secret,
    )
    return XPublisher(client=client)


@mcp.tool
def post_tweet(text: str) -> dict:
    """Post a tweet. Returns {ok, external_id} on success, raises on failure."""
    try:
        return _publisher().post_tweet(text)
    except PublishError as e:
        return {"ok": False, "error_code": "publish_failed", "message": str(e)}


if __name__ == "__main__":
    mcp.run()
