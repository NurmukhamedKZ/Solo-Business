import tweepy
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.config import get_settings
from apps.shared.db.models import Draft
from apps.worker.mcp_client import XPublisher, mark_published


def _make_client():
    s = get_settings()
    return tweepy.Client(
        consumer_key=s.x_api_key,
        consumer_secret=s.x_api_secret,
        access_token=s.x_access_token,
        access_token_secret=s.x_access_token_secret,
    )


async def publish_x_node(session: AsyncSession, draft: Draft) -> str:
    """Post the draft to X and mark it published. Returns external_id."""
    pub = XPublisher(client=_make_client())
    body = (draft.edited_content or draft.content)["body"]
    result = pub.post_tweet(body)
    if not result.get("ok"):
        raise RuntimeError(result.get("message", "publish failed"))
    external_id = result["external_id"]
    await mark_published(session, draft.id, external_id=external_id)
    return external_id
