import pytest

from feed.schemas.feed_position import FeedPosition
from feed.services.page_merge import merge_pages

NEWEST = FeedPosition(300, 3)
MIDDLE = FeedPosition(200, 2)
OLDEST = FeedPosition(100, 1)


@pytest.mark.parametrize("pages", [[], [[]], [[], []]])
def test_no_entries_give_an_empty_page(pages: list[list[FeedPosition]]) -> None:
    assert merge_pages(pages, None, 10) == []


def test_one_set_is_returned_newest_first() -> None:
    assert merge_pages([[OLDEST, NEWEST, MIDDLE]], None, 10) == [NEWEST, MIDDLE, OLDEST]


def test_a_post_found_in_several_sets_appears_once() -> None:
    pages = [[NEWEST, OLDEST], [NEWEST, MIDDLE], [MIDDLE]]

    assert merge_pages(pages, None, 10) == [NEWEST, MIDDLE, OLDEST]


def test_the_page_is_cut_to_the_count() -> None:
    assert merge_pages([[NEWEST, OLDEST], [MIDDLE]], None, 2) == [NEWEST, MIDDLE]


def test_a_cursor_on_an_existing_position_keeps_only_older_entries() -> None:
    same_time_lower_id = FeedPosition(MIDDLE.published_at_micros, 1)
    same_time_higher_id = FeedPosition(MIDDLE.published_at_micros, 5)
    pages = [[same_time_higher_id, MIDDLE, same_time_lower_id], [NEWEST, OLDEST]]

    assert merge_pages(pages, MIDDLE, 10) == [same_time_lower_id, OLDEST]


def test_a_cursor_older_than_every_entry_gives_an_empty_page() -> None:
    assert merge_pages([[NEWEST, MIDDLE]], OLDEST, 10) == []
