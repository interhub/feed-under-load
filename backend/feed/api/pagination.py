"""Query parameters of a cursor page."""

from typing import Annotated

from fastapi import Query

from feed.services.cursor import CURSOR_MAX_CHARS

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50

PageCursor = Annotated[str | None, Query(max_length=CURSOR_MAX_CHARS)]
PageLimit = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]
