# ruff: file-ignore[private-member-access]
# pyright: reportPrivateUsage = false

from collections.abc import Sequence
from typing import Self, final, override

from discord import Color

from bot import Interaction
from bot.types import NOT_PASSED
from bot.ui import (
    ActionRow,
    Button,
    ButtonStyle,
    Item,
    Label,
    Modal,
    Separator,
    Text,
    TextInput,
    button,
)
from core.exceptions import send_bad_request

from ._base import BasePaginator

__all__ = ["Footer", "UnnamedPaginator"]

type _ItemsList = list[Item[BasePaginator]]
type _ItemsOrStrList = Sequence[str | Item[UnnamedPaginator]]

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Unnamed Paginator
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class _PageJumpModal(Modal, title="Jump to Page"):
    def __init__(self, paginator: UnnamedPaginator) -> None:
        super().__init__()
        self.paginator = paginator

        max_digits = len(str(len(paginator.pages)))

        self._page_input = TextInput[Self](
            placeholder="ex: 5",
            min_length=1,
            max_length=max_digits,
        )
        self.add_item(
            Label(
                text="Enter a page number.",
                description="Enter a positive integer greater than or equal to one.",
                component=self._page_input,
            ),
        )

    @override
    async def on_submit(self, interaction: Interaction) -> None:
        try:
            page = int(self._page_input.value) - 1
            if not 0 <= page < len(self.paginator.pages):
                raise ValueError
        except ValueError:
            await send_bad_request(
                interaction,
                title="jump to page",
                subtitle=f"Please enter a page number between one and {len(self.paginator.pages)}",
            )
            return

        if page == self.paginator.current_page:
            await send_bad_request(
                interaction,
                title="jump to page",
                subtitle="You are already viewing this page",
            )
            return

        await self.paginator._turn(interaction, page)


@final
class _PageRow(ActionRow["UnnamedPaginator"]):
    def __init__(self, paginator: UnnamedPaginator) -> None:
        super().__init__()
        self.paginator = paginator

        # ⸻ In both cases, the jump button is useless because you're either already on the desired page
        # or you can navigate to it in a single click (which is faster than using a modal anyways).

        # ⸻ The first/last buttons are useless in this case because they provide the same
        # effect as just using the previous/next buttons.

        if len(paginator.pages) == 2:
            self.remove_item(self.btn_first)
            self.remove_item(self.btn_page)
            self.remove_item(self.btn_last)
        elif len(paginator.pages) == 3:
            self.remove_item(self.btn_page)

        self._update()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _update
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _update(self) -> None:
        current = self.paginator.current_page
        total = len(self.paginator.pages)

        is_first = current == 0
        is_last = current == total - 1

        if total >= 3:
            self.btn_first.disabled = is_first
            self.btn_last.disabled = is_last

        self.btn_backward.disabled = is_first
        self.btn_forward.disabled = is_last

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Buttons
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @button(label="<<")
    async def btn_first(
        self,
        interaction: Interaction,
        _button: Button[Self],
    ) -> None:
        await self.paginator._turn(interaction, 0)

    @button(label="<")
    async def btn_backward(
        self,
        interaction: Interaction,
        _button: Button[Self],
    ) -> None:
        await self.paginator._turn(interaction, self.paginator.current_page - 1)

    @button(label="...", style=ButtonStyle.green)
    async def btn_page(
        self,
        interaction: Interaction,
        _button: Button[Self],
    ) -> None:
        await interaction.response.send_modal(_PageJumpModal(self.paginator))

    @button(label=">")
    async def btn_forward(
        self,
        interaction: Interaction,
        _button: Button[Self],
    ) -> None:
        await self.paginator._turn(interaction, self.paginator.current_page + 1)

    @button(label=">>")
    async def btn_last(
        self,
        interaction: Interaction,
        _button: Button[Self],
    ) -> None:
        await self.paginator._turn(interaction, len(self.paginator.pages) - 1)


@final
class Footer:
    """
    Represents the footer of an UnnamedPaginator.

    Note that if `on_single_item` is `None`, the footer specified in `on_single_page` (if any) is ignored for single items.

    Parameters
    ----------
    content : `str | None = "Page {smallest_page} of {biggest_page} | {count} Item{s}"`
        The content of the footer.
        - `{smallest_page}` will be replaced with the smallest page number.
        - `{biggest_page}` will be replaced with the biggest page number.
        - `{count}` will be replaced with the length of the paginator data list.
        - `{s}` will be replaced with 's', or nothing if there is exactly one item and `singularize` is `True`.

    /
    *
    singularize : `bool = True`
        Whether '{s}' is left empty when there is exactly one item.
    on_single_page : `str | None = "{count} Item{s}"`
        The footer to use when only a single page is present in the paginator.
    on_single_item : `str | None = None`
        The footer to use when only a single item is present in the paginator data list.

    Raises
    ------
    ValueError
        A placeholder was declared more than once throughout the `content` string.
    """

    def __init__(
        self,
        content: str
        | None = "Page {smallest_page} of {biggest_page} | {count} Item{s}",
        /,
        *,
        singularize: bool = True,
        on_single_page: str | None = "{count} Item{s}",
        on_single_item: str | None = None,
    ) -> None:
        if content:
            for placeholder in ("{smallest_page}", "{biggest_page}", "{count}", "{s}"):
                if content.count(placeholder) > 1:
                    error = f"'{placeholder}' placeholder declared more than once"
                    raise ValueError(error)

        self.content = f"-# {content}" if content is not None else None
        self.singularize = singularize
        self.on_single_page = (
            f"-# {on_single_page}" if on_single_page is not None else None
        )
        self.on_single_item = (
            f"-# {on_single_item}" if on_single_item is not None else None
        )

    @override
    def __repr__(self) -> str:
        content = self.content.removeprefix("-# ") if self.content is not None else None
        on_single_page = (
            self.on_single_page.removeprefix("-# ")
            if self.on_single_page is not None
            else None
        )
        on_single_item = (
            self.on_single_item.removeprefix("-# ")
            if self.on_single_item is not None
            else None
        )
        return (
            f"{self.__class__.__name__}("
            f"{content!r}, "
            f"singularize={self.singularize!r}, "
            f"on_single_page={on_single_page!r}, "
            f"on_single_item={on_single_item!r})"
        )

    @override
    def __str__(self) -> str:
        return self.content or ""

    @classmethod
    def from_name(cls, name: str, /) -> Self:
        """
        Construct a conventional footer that handles data naming and `on_single_page` automatically.

        Parameters
        ----------
        name : `str`
            The name of the data used in the footer.
        /

        Returns
        -------
        `Self`
            The footer.
        """
        return cls(
            "Page {smallest_page} of {biggest_page} | {count} " + name + "{s}",
            on_single_page="{count} " + name + "{s}",
        )


class UnnamedPaginator(BasePaginator):
    """
    Paginate a list of data cleanly using <<, <, page jump, >, and >> buttons.

    Parameters
    ----------
    data : `ItemsOrStrList`
        The data to paginate.
    /
    *
    title : `str | Item[UnnamedPaginator]`
        The title of the paginator.
    footer : `Footer | None = None`
        The footer of the paginator. Defaults to `Footer()`.
    per_page : `int = 5`
        The amount of data to display per page.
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
    DependentParameterError
        You passed `color` without passing `container`.
    """

    def __init__(
        self,
        data: _ItemsOrStrList,
        /,
        *,
        title: str | Item[UnnamedPaginator],
        footer: Footer | None = None,
        per_page: int = 5,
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
        self._title: Item[UnnamedPaginator] = (
            Text(title) if isinstance(title, str) else title
        )
        self._footer: Footer = footer if footer is not None else Footer()
        self._per_page: int = per_page

        self._set_data(data)
        self._render()

    @property
    def title(self) -> Item[UnnamedPaginator]:
        """The title item of the paginator. Strings are converted to `Text`."""
        return self._title

    @title.setter
    def title(self, value: Item[UnnamedPaginator]) -> None:
        self._title = Text(value) if isinstance(value, str) else value
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # update_data
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def update_data(
        self,
        title: Item[UnnamedPaginator],
        data: _ItemsOrStrList,
    ) -> None:
        """
        Update the paginator's data then re-render it.

        Parameters
        ----------
        title : `str | Item[UnnamedPaginator]`
            The paginator's new title.
        data : `ItemsOrStrList`
            The paginator's new data.
        """
        self.current_page: int = 0
        self._set_data(data)
        self.title = title  # ⸻ The setter re-renders.

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _set_data
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _set_data(self, data: _ItemsOrStrList) -> None:
        self._data: _ItemsOrStrList = data
        self.pages: list[_ItemsOrStrList] = [
            data[i : i + self._per_page] for i in range(0, len(data), self._per_page)
        ] or [["No content available."]]
        self._page_row: _PageRow | None = (
            _PageRow(self) if len(self.pages) >= 2 else None
        )

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _get_footer
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _get_footer(self) -> str | None:
        if len(self._data) == 1:
            footer = self._footer.on_single_item
        elif len(self.pages) == 1:
            footer = self._footer.on_single_page
        else:
            footer = self._footer.content

        if footer is None:
            return None

        singular = self._footer.singularize and len(self._data) == 1
        footer = footer.replace("{smallest_page}", str(self.current_page + 1))
        footer = footer.replace("{biggest_page}", str(len(self.pages)))
        footer = footer.replace("{count}", str(len(self._data)))
        return footer.replace("{s}", "" if singular else "s")

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Implementations
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @property
    @override
    def _page_count(self) -> int:
        return len(self.pages)

    @override
    def _page_content(self) -> _ItemsOrStrList:
        return self.pages[self.current_page]

    @override
    def _layout(self, page_items: _ItemsList) -> _ItemsList:
        items: _ItemsList = [self._title, Separator(), *page_items]

        footer_text = self._get_footer()
        if footer_text is not None:
            if not self._ends_with_collapsible():
                items.append(Separator())
            items.append(Text(footer_text))

        if self._page_row:
            self._page_row._update()
            items.append(self._page_row)

        return items
