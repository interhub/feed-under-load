"""How a batch of follow events changes the audience of authors."""

from collections.abc import Sequence

from feed.models.outbox import EventType, OutboxEvent
from feed.repositories.users import FollowersChange
from feed.schemas.events import FollowPayload
from feed.schemas.follows import TargetType

FOLLOWERS_STEP_BY_EVENT: dict[str, int] = {EventType.FOLLOWED: 1, EventType.UNFOLLOWED: -1}


def sum_followers_changes(events: Sequence[OutboxEvent]) -> list[FollowersChange]:
    """One change per followed or unfollowed author, walked in event order.

    The peak keeps an audience that passed the threshold and fell back within the batch.
    """
    totals: dict[int, FollowersChange] = {}
    for event in events:
        step = FOLLOWERS_STEP_BY_EVENT.get(event.type)
        if step is None:
            continue
        payload = FollowPayload.model_validate(event.payload)
        if payload.target_type is not TargetType.AUTHOR:
            continue
        current = totals.get(payload.target_id, FollowersChange(payload.target_id, 0, 0))
        delta = current.delta + step
        totals[payload.target_id] = FollowersChange(
            payload.target_id, delta, max(current.peak_delta, delta)
        )
    return list(totals.values())
