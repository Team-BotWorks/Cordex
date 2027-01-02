# ruff: file-ignore[private-member-access]
# pyright: reportPrivateUsage = false

from dataclasses import dataclass
from typing import final, override

from discord import Color, Emoji, PartialEmoji

from bot import Interaction
from bot.types import NOT_PASSED
from bot.ui import ActionRow, Item, Select, SelectOption, Separator

from ._base import BasePaginator

__all__ = ["NamedPaginator", "PageData"]


@dataclass(slots=True)
class PageData:
    """
    A page to be used in a NamedPaginator.

    Parameters
    ----------
    name : `str`
        The name of the page. Displayed as the label of the page's select option.
    content : `list[str | Item[NamedPaginator]]`
        The content of the page.
    emoji : `str | Emoji | PartialEmoji | None = None`
        The emoji displayed on the page's select option.
    description : `str | None = None`
        The description displayed under the page's select option.
    """

    name: str
    content: list[str | Item[NamedPaginator]]
    emoji: str | Emoji | PartialEmoji | None = None
    description: str | None = None


type _ItemsList = list[Item[BasePaginator]]

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Named Paginator
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class _PageSelect(Select["NamedPaginator"]):
    def __init__(self, paginator: NamedPaginator) -> None:
        super().__init__(
            options=[
                SelectOption(
                    label=page.name,
                    value=str(i),
                    description=page.description,
                    emoji=page.emoji,
                    default=i == paginator.current_page,
                )
                for i, page in enumerate(paginator.pages)
            ],
        )
        self.paginator = paginator

    @override
    async def callback(self, interaction: Interaction) -> None:  # pyright: ignore[reportIncompatibleMethodOverride]
        await self.paginator._turn(interaction, int(self.values[0]))


class NamedPaginator(BasePaginator):
    """
    Paginate a list of pages cleanly using a select dropdown.

    Parameters
    ----------
    data : `list[PageData]`
        The list of pages.
    /
    *
    color : `Color | None = None`
        The color of the container. Dependent on the `container` parameter.
    container : `bool = False`
        Whether the paginator should be in a Container.
    force : `bool = False`
        Whether to give each string its own `Text` instead of joining consecutive strings with newlines.
    timeout : `int | None = 600`
        The amount of seconds to pass before timing out, disabling all buttons and selects. If `None`, the paginator will never time out.

    Raises
    ------
    ValueError
        You passed fewer than two pages, or more than 25 pages.
    DependentParameterError
        You passed `color` without passing `container`.
    """

    def __init__(
        self,
        data: list[PageData],
        /,
        *,
        color: Color | None = None,
        container: bool = False,
        force: bool = False,
        timeout: int | NOT_PASSED | None = NOT_PASSED,
    ) -> None:
        super().__init__(
            color=color,
            container=container,
            force=force,
            timeout=timeout,
        )

        if len(data) < 2:
            error = "data must contain more than one page"
            raise ValueError(error)

        if len(data) > 25:
            error = "data cannot contain more than 25 pages"
            raise ValueError(error)

        self._pages: list[PageData] = data
        self._render()

    @property
    def pages(self) -> list[PageData]:
        """The pages in the paginator."""
        return self._pages

    @pages.setter
    def pages(self, value: list[PageData]) -> None:
        if not 1 <= len(value) <= 25:
            error = "pages must contain between 1 and 25 pages"
            raise ValueError(error)

        self._pages = value
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Implementations
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @property
    @override
    def _page_count(self) -> int:
        return len(self.pages)

    @override
    def _page_content(self) -> list[str | Item[NamedPaginator]]:
        return self.pages[self.current_page].content

    @override
    def _layout(self, page_items: _ItemsList) -> _ItemsList:
        items: _ItemsList = [*page_items]

        if len(self.pages) >= 2:
            if not self._ends_with_collapsible():
                items.append(Separator())
            items.append(ActionRow(_PageSelect(self)))

        return items
