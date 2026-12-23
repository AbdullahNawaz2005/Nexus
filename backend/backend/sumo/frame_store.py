"""Append-only replay frames, compressed by page so long runs stay small in memory."""
from collections.abc import Sequence
import zlib

from pydantic import TypeAdapter

from backend.core.config import settings
from backend.schemas.models import ReplayFrame

_PAGE = TypeAdapter(list[ReplayFrame])


class FrameStore(Sequence):
    def __init__(self):
        self._size = settings.PAGE_SIZE_FRAMES
        self._pages: list[bytes] = []
        self._tail: list[ReplayFrame] = []

    def append(self, frame: ReplayFrame) -> None:
        self._tail.append(frame)
        if len(self._tail) == self._size:
            self._pages.append(zlib.compress(_PAGE.dump_json(self._tail)))
            self._tail = []

    def _page(self, number: int) -> list[ReplayFrame]:
        if number == len(self._pages):
            return self._tail
        return _PAGE.validate_json(zlib.decompress(self._pages[number]))

    def __len__(self) -> int:
        return len(self._pages) * self._size + len(self._tail)

    def __getitem__(self, index):
        if isinstance(index, slice):
            wanted = range(*index.indices(len(self)))
            pages = {number: self._page(number) for number in {i // self._size for i in wanted}}
            return [pages[i // self._size][i % self._size] for i in wanted]
        index = range(len(self))[index]
        return self._page(index // self._size)[index % self._size]

    def __iter__(self):
        for number in range(len(self._pages) + 1):
            yield from self._page(number)

    def __eq__(self, other) -> bool:
        if not isinstance(other, FrameStore):
            return NotImplemented
        return self._pages == other._pages and self._tail == other._tail

    __hash__ = None
