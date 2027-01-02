from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Self, override
from warnings import warn

from discord import Color

from bot import Interaction
from bot.types import NOT_PASSED
from bot.ui import Collapsible, Container, InteractiveView, Item, Text
from core.exceptions import DependentParameterError, send_bad_operation

__all__ = ["BasePaginator"]

type _ItemsList = list[Item[BasePaginator]]

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Paginator Base
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


class BasePaginator(InteractiveView, ABC):
    def __init__(
        self,
        *,
        color: Color | None,
        container: bool,
        force: bool,
        timeout: int | NOT_PASSED | None,
    ) -> None:
        super().__init__(timeout=timeout if timeout is not NOT_PASSED else 600)

        if color and not container:
            parameter_1 = "color"
            parameter_2 = "container"
            raise DependentParameterError(parameter_1, parameter_2)

        self._color: Color | None = color
        self._container: bool = container
        self._force: bool = force
        self._timeout: int | NOT_PASSED | None = timeout

        self.current_page: int = 0

        self._above_items: _ItemsList = []
        self._over_items: _ItemsList = []
        self._under_items: _ItemsList = []
        self._below_items: _ItemsList = []

    @property
    @abstractmethod
    def _page_count(self) -> int: ...

    @abstractmethod
    def _page_content(self) -> Sequence[str | Item[BasePaginator]]: ...

    @abstractmethod
    def _layout(self, page_items: _ItemsList) -> _ItemsList: ...

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # on_timeout
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @override
    async def on_timeout(self) -> None:
        if self._timeout is not NOT_PASSED and not self.message:
            warn(
                "timeout was passed but there is no message to edit.",
                category=UserWarning,
                stacklevel=2,
            )

        if self.timeout is not None:
            await super().on_timeout()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # add_above
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def add_above(self, *items: Item[Self]) -> None:
        """
        Add items above the paginator.

        Parameters
        ----------
        *items : `Item[Self]`
            The items to add above the paginator.
        """
        self._above_items.extend(items)
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # add_over
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def add_over(self, *items: Item[Self]) -> None:
        """
        Add items at the top of the paginator.

        Parameters
        ----------
        *items : `Item[Self]`
            The items to add at the top of the paginator.
        """
        self._over_items.extend(items)
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # add_under
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def add_under(self, *items: Item[Self]) -> None:
        """
        Add items at the bottom of the paginator.

        Parameters
        ----------
        *items : `Item[Self]`
            The items to add at the bottom of the paginator.
        """
        self._under_items.extend(items)
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # add_below
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def add_below(self, *items: Item[Self]) -> None:
        """
        Add items below the paginator.

        Parameters
        ----------
        *items : `Item[Self]`
            The items to add below the paginator.
        """
        self._below_items.extend(items)
        self._render()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _ends_with_collapsible
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _ends_with_collapsible(self) -> bool:
        content = self._page_content()
        return bool(content) and isinstance(content[-1], Collapsible)

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _build_page_items
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _build_page_items(self) -> _ItemsList:
        page_items: _ItemsList = []
        accumulated: list[str] = []

        for item in self._page_content():
            if isinstance(item, str) and not self._force:
                accumulated.append(item)
                continue

            if accumulated:
                page_items.append(Text("\n".join(accumulated)))
                accumulated.clear()

            page_items.append(Text(item) if isinstance(item, str) else item)

        if accumulated:
            page_items.append(Text("\n".join(accumulated)))

        return page_items

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _render
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def _render(self) -> None:
        self.current_page = max(0, min(self.current_page, self._page_count - 1))

        self.clear_items()
        self.append_items(self._above_items)

        items: _ItemsList = [
            *self._over_items,
            *self._layout(self._build_page_items()),
            *self._under_items,
        ]

        if self._container:
            self.add_item(Container(*items, color=self._color))
        else:
            self.append_items(items)

        self.append_items(self._below_items)

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # _turn
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    async def _turn(self, interaction: Interaction, target: int) -> None:
        if not 0 <= target < self._page_count:
            return

        previous_page = self.current_page
        self.current_page = target
        self._render()

        try:
            if interaction.response.is_done():
                await interaction.edit_original_response(view=self)
            else:
                await interaction.response.edit_message(view=self)
        except Exception:
            self.current_page = previous_page
            self._render()
            await send_bad_operation(interaction, title="turn page")
            raise
