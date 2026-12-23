from typing import Any

from feed.models.outbox import EventType, OutboxEvent
from feed.repositories.users import FollowersChange
from feed.services.audience import sum_followers_changes


def _event(event_type: EventType, target_type: str, target_id: int) -> OutboxEvent:
    payload: dict[str, Any] = {
        "follower_id": 1,
        "target_type": target_type,
        "target_id": target_id,
    }
    return OutboxEvent(type=event_type, payload=payload)


def test_changes_are_summed_per_author_with_the_highest_point_reached() -> None:
    events = [
        _event(EventType.FOLLOWED, "author", 7),
        _event(EventType.FOLLOWED, "author", 7),
        _event(EventType.FOLLOWED, "author", 8),
        _event(EventType.UNFOLLOWED, "author", 7),
        _event(EventType.UNFOLLOWED, "author", 7),
        _event(EventType.UNFOLLOWED, "author", 9),
    ]

    assert sum_followers_changes(events) == [
        FollowersChange(user_id=7, delta=0, peak_delta=2),
        FollowersChange(user_id=8, delta=1, peak_delta=1),
        FollowersChange(user_id=9, delta=-1, peak_delta=0),
    ]


def test_category_follows_and_post_events_change_no_audience() -> None:
    events = [
        _event(EventType.FOLLOWED, "category", 7),
        _event(EventType.UNFOLLOWED, "category", 7),
        OutboxEvent(type=EventType.POST_DELETED, payload={"post_id": 1}),
    ]

    assert sum_followers_changes(events) == []
