from typing import final, override

from discord import AllowedMentions
from discord.utils import escape_markdown, format_dt

from bot import Cordex, Interaction
from bot.ui import Button, Collapsible, CollapsibleItem, Section, View
from constants import COLOR_GREY
from core.exceptions import send_bad_argument
from core.moderation import Case, CaseManager

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Moderation Cases Base
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class _OpenCaseButton[V: View](Button[V]):
    def __init__(
        self,
        manager: CaseManager,
        case_id: int,
        *,
        show_related: bool = True,
    ) -> None:
        super().__init__(label="View")
        self.manager = manager
        self.case_id = case_id
        self.show_related = show_related

    @override
    async def callback(self, interaction: Interaction) -> None:  # pyright: ignore[reportIncompatibleMethodOverride]
        await send_case_view(interaction, self.case_id, show_related=self.show_related)


def _format_summary(case: Case) -> str:
    subjects: list[str] = []

    if case.target is not None:
        subjects.append(case.target.mention)
    if case.channel is not None:
        subjects.append(case.channel.mention)
    if not subjects:
        subjects.append("Unknown Target")

    subjects.append(case.moderator.mention)

    lines = [
        f"**{' | '.join(subjects)}**",
        f"*{escape_markdown(case.reason)}*",
    ]

    if case.purge_amount is not None:
        forced = ", forced" if case.purge_force else ""
        lines.append(f"-# Purged {case.purge_amount} messages{forced}.")

    lines.append(
        f"-# Occurred at {format_dt(case.created_at, 'F')}, {format_dt(case.created_at, 'R')}.",
    )
    return "\n".join(lines)


def build_case_section[V: View](case: Case, manager: CaseManager) -> Collapsible[V]:
    return Collapsible[V](
        CollapsibleItem[V](
            Section[V](
                _format_summary(case),
                accessory=_OpenCaseButton(manager, case.id),
            ),
            label=case.action_type.readable,
            description=f"Case ID: #{case.id}",
            expanded=True,
        ),
    )


def build_case_view(bot: Cordex, case: Case, *, show_related: bool = True) -> View:
    related_button = None
    if show_related and case.related_case_id is not None:
        related_button = _OpenCaseButton[View](
            bot.cases(case.guild),
            case.related_case_id,
            show_related=False,
        )

    return case.build_view(
        title=case.action_type.readable,
        color=COLOR_GREY,
        show_expired=True,
        related_button=related_button,
    )


async def send_case_view(
    interaction: Interaction,
    case_id: int,
    *,
    show_related: bool = True,
) -> None:
    client = interaction.client

    guild = interaction.guild
    if not guild:
        return

    case = await client.cases(guild).get(case_id)
    if not case:
        await send_bad_argument(interaction, subtitle={"case-id": "Case not found."})
        return

    await interaction.response.send_message(
        view=build_case_view(client, case, show_related=show_related),
        ephemeral=True,
        allowed_mentions=AllowedMentions.none(),
    )
