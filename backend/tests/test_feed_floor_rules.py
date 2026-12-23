"""Where Redis stops vouching for a feed and PostgreSQL takes over."""

from feed.repositories.feed_cache import FEED_MAX_ENTRIES, SetWindow
from feed.schemas.feed_position import FeedPosition
from feed.services.feed import ABOVE_EVERY_POST, database_start, raise_floor

OLD = FeedPosition(100, 1)
MIDDLE = FeedPosition(200, 2)
NEW = FeedPosition(300, 3)


def _window(size: int, oldest: FeedPosition | None, *, filled: bool = True) -> SetWindow:
    return SetWindow(positions=[], size=size, oldest=oldest, filled=filled)


def test_whole_sets_leave_no_floor() -> None:
    windows = [_window(FEED_MAX_ENTRIES - 1, OLD), _window(0, None)]

    assert raise_floor(None, windows) is None


def test_full_set_sets_the_floor_at_its_oldest_entry() -> None:
    windows = [_window(FEED_MAX_ENTRIES, MIDDLE), _window(3, OLD)]

    assert raise_floor(None, windows) == MIDDLE


def test_newest_oldest_entry_of_the_cut_sets_is_the_floor() -> None:
    windows = [_window(FEED_MAX_ENTRIES, OLD), _window(FEED_MAX_ENTRIES, NEW)]

    assert raise_floor(None, windows) == NEW


def test_set_without_its_fill_mark_sets_the_floor_however_small() -> None:
    windows = [_window(2, MIDDLE, filled=False), _window(FEED_MAX_ENTRIES, OLD)]

    assert raise_floor(None, windows) == MIDDLE


def test_empty_set_without_its_fill_mark_vouches_for_nothing() -> None:
    assert raise_floor(None, [_window(0, None, filled=False)]) == ABOVE_EVERY_POST


def test_floor_of_an_earlier_round_never_goes_down() -> None:
    assert raise_floor(NEW, [_window(FEED_MAX_ENTRIES, OLD)]) == NEW
    assert raise_floor(NEW, [_window(1, OLD)]) == NEW


def test_database_starts_below_the_older_of_cursor_and_floor() -> None:
    assert database_start(None, MIDDLE) == MIDDLE
    assert database_start(NEW, MIDDLE) == MIDDLE
    assert database_start(OLD, MIDDLE) == OLD
