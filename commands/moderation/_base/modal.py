# ruff: file-ignore[private-member-access]

from collections.abc import Callable
from contextlib import suppress
from operator import eq, ge, gt, le, lt
from typing import Literal, Self, final, override

from discord import Guild, Member, Role, User

from bot import Interaction
from bot.types import GuildMessageable, GuildMessageableChannel
from bot.ui import (
    ActionRow,
    Button,
    ButtonStyle,
    Checkbox,
    Item,
    Label,
    Modal,
    Separator,
    Text,
    TextInput,
    View,
    button,
)
from constants import ACCEPTED_EMOJI, DENIED_EMOJI, WARNING_EMOJI
from core.exceptions import send_bad_argument
from core.moderation import (
    ActionResult,
    Actions,
    ActionType,
    BanAddPayload,
    BanRemovePayload,
    KickPayload,
    LockdownAddPayload,
    LockdownManager,
    LockdownRemovePayload,
    PurgePayload,
    QuarantineAddPayload,
    QuarantineManager,
    QuarantineRemovePayload,
    TimeoutAddPayload,
    TimeoutRemovePayload,
)
from core.responses import (
    FormatOverride,
    MessageType,
    PunctuationOverride,
    format_message,
)
from core.utilities import format_table

type Targetable = User | Member | GuildMessageable

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Moderation Modal Base
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

CHANNEL_TYPES = {
    ActionType.lockdown_add,
    ActionType.lockdown_remove,
    ActionType.purge,
}

PERSON_TYPES = {
    ActionType.ban_add,
    ActionType.ban_remove,
    ActionType.kick,
    ActionType.quarantine_add,
    ActionType.quarantine_remove,
    ActionType.timeout_add,
    ActionType.timeout_remove,
}


def _hierarchy(
    actor: Member,
    comparison: Literal[">", "<", "==", ">=", "<="],
    target: Member,
    /,
) -> bool:
    if actor == target:
        return comparison in {"==", ">=", "<="}

    if actor == actor.guild.owner:
        return comparison in {">", ">="}

    if target == target.guild.owner:
        return comparison in {"<", "<="}

    operators: dict[str, Callable[[Role, Role], bool]] = {
        ">": gt,
        "<": lt,
        "=": eq,
        ">=": ge,
        "<=": le,
    }

    return operators[comparison](actor.top_role, target.top_role)


@final
class _ModerationModal(Modal):
    def __init__(
        self,
        action_type: ActionType,
        target: Targetable,
        *,
        purge_target: Member | None = None,
        edit_view: View | None = None,
        state: _ModerationModal | None = None,
    ) -> None:
        self.edit_view = edit_view
        self.purge_target = purge_target

        if isinstance(target, GuildMessageable) and action_type not in CHANNEL_TYPES:
            error = (
                "target cannot be GuildMessageable if action_type is not a channel type"
            )
            raise ValueError(error)

        if isinstance(target, User | Member) and action_type not in PERSON_TYPES:
            error = "target cannot be User/Member if action_type is not a user type"
            raise ValueError(error)

        title: dict[ActionType, str] = {
            ActionType.lockdown_add: f"Placing {target.name} in Lockdown",
            ActionType.lockdown_remove: f"Removing {target.name} from Lockdown",
            ActionType.ban_add: f"Banning {target.name}",
            ActionType.ban_remove: f"Unbanning {target.name}",
            ActionType.kick: f"Kicking {target.name}",
            ActionType.quarantine_add: f"Placing {target.name} in Quarantine",
            ActionType.quarantine_remove: f"Removing {target.name} from Quarantine",
            ActionType.timeout_add: f"Placing {target.name} in Timeout",
            ActionType.timeout_remove: f"Removing {target.name} from Timeout",
            ActionType.purge: f"Purging {target.name}",
        }
        name: dict[ActionType, str] = {
            ActionType.lockdown_add: "lockdown",
            ActionType.lockdown_remove: "lockdown removal",
            ActionType.ban_add: "ban",
            ActionType.ban_remove: "ban removal",
            ActionType.kick: "kick",
            ActionType.quarantine_add: "quarantine",
            ActionType.quarantine_remove: "quarantine removal",
            ActionType.timeout_add: "timeout",
            ActionType.timeout_remove: "timeout removal",
            ActionType.purge: "purge",
        }

        self.action_type = action_type
        self.target = target
        self.name = name[action_type]
        self.has_dm = action_type not in CHANNEL_TYPES

        super().__init__(title=title[action_type])

        items: list[Item[Self]] = []

        if action_type == ActionType.purge:
            self.text = Text[Self](
                f"{WARNING_EMOJI} **Use `Amount` alone, `Amount` + `Target`, or `Amount` + `Target` + `Force`.**\n"
                "## Cases\n"
                "### `Force = False (Default)`\n"
                "Finds `n` messages from the channel and purges any from the target.\n"
                "### `Force = True`\n"
                "Finds `n` messages from the target and purges them from the channel.",
            )

            items.append(self.text)

        self._reason = TextInput[Self](
            placeholder="Enter reason here...",
            default=state._reason.value if state else None,
        )
        self.reason = Label[Self](
            text="Reason",
            description=f"Reason for the {self.name}.",
            component=self._reason,
        )

        items.append(self.reason)

        if action_type == ActionType.timeout_add:
            self._length = TextInput[Self](
                placeholder="Enter length here...",
                default=state._length.value if state else None,
            )
            self.length = Label[Self](
                text="Length",
                description="Length of the timeout.",
                component=self._length,
            )

            items.append(self.length)

        match action_type:
            case ActionType.ban_add:
                self._dtd = TextInput[Self](
                    placeholder="Enter number here...",
                    required=False,
                    min_length=1,
                    max_length=1,
                    default=state._dtd.value if state else None,
                )
                self.dtd = Label[Self](
                    text="Days to Delete",
                    description="Days to delete messages of the user upon ban. Defaults to 7.",
                    component=self._dtd,
                )

                items.append(self.dtd)
            case ActionType.purge:
                self._amount = TextInput[Self](
                    placeholder='ex: "10"',
                    min_length=1,
                    max_length=3,
                    default=state._amount.value if state else None,
                )
                self.amount = Label[Self](
                    text="Amount",
                    description="The amount of messages to purge.",
                    component=self._amount,
                )

                self._force = Checkbox[Self](
                    default=state._force.value if state else False,
                )
                self.force = Label[Self](
                    text="Force",
                    description="Whether to force purge messages.",
                    component=self._force,
                )

                items.extend((self.amount, self.force))
            case _:
                pass

        if self.has_dm:
            self._dm = Checkbox[Self](default=state._dm.value if state else False)
            self.dm = Label[Self](
                text="DM",
                description=f"Whether to DM the user upon {self.name}. This can fail!",
                component=self._dm,
            )

            items.append(self.dm)

        self.append_items(items)

    def _update_defaults(self) -> None:
        self._reason.default = self._reason.value

        if self.action_type == ActionType.timeout_add:
            self._length.default = self._length.value

        match self.action_type:
            case ActionType.ban_add:
                self._dtd.default = self._dtd.value
            case ActionType.purge:
                self._amount.default = self._amount.value
                self._force.default = self._force.value
            case _:
                pass

        if self.has_dm:
            self._dm.default = self._dm.value

    async def _validate_purge(
        self,
        interaction: Interaction,
        *,
        force: bool,
    ) -> int | None:
        if not interaction.guild or not isinstance(interaction.user, Member):
            return None

        # ⸻ We already validated that target is a GuildMessageable in __init__.

        if not isinstance(self.target, GuildMessageable):
            return None

        # ⸻ Force requires Target.

        if force and self.purge_target is None:
            await send_bad_argument(
                interaction,
                subtitle={"force": "`force` is dependent on `target`."},
            )
            return None

        # ⸻ Validate amount.

        try:
            amount = int(self._amount.value)
        except ValueError, TypeError:
            await send_bad_argument(
                interaction,
                subtitle={"amount": "`amount` must be a valid integer."},
            )
            return None

        match amount:
            case 0:
                await send_bad_argument(
                    interaction,
                    subtitle={"amount": "Cannot purge zero messages."},
                )
                return None
            case 1:
                await send_bad_argument(
                    interaction,
                    subtitle={"amount": "Delete the message manually."},
                )
                return None
            case n if n < 0:
                await send_bad_argument(
                    interaction,
                    subtitle={"amount": "`amount` must be a valid integer."},
                )
                return None
            case _:
                pass

        return amount

    def _build_summary(
        self,
        *,
        reason: str,
        length: str | None,
        dtd: str | None,
        amount: int | None,
        force: bool,
        dm: bool,
    ) -> str:
        action_table: dict[str, object] = {"Reason": reason}

        if length is not None:
            action_table["Length"] = length

        if dtd is not None:
            action_table["Days to Delete"] = dtd

        if self.action_type == ActionType.purge:
            action_table["Amount"] = amount or "None"
            action_table["Force"] = force

            sections: list[str] = [
                "### Target Channel",
                format_table(
                    {
                        "Channel": self.target.mention,
                        "Name": self.target.name,
                        "Channel ID": self.target.id,
                    },
                ),
            ]

            if self.purge_target is not None:
                sections.extend(
                    (
                        "### Target Member",
                        format_table(
                            {
                                "User": self.purge_target.mention,
                                "Username": self.purge_target.name,
                                "User ID": self.purge_target.id,
                            },
                        ),
                    ),
                )

            sections.extend(
                (
                    "### Action Information",
                    format_table(action_table),
                ),
            )

            return "\n".join(sections)

        if self.has_dm:
            action_table["DM Member"] = dm

        target_table: dict[str, object] = (
            {
                "User": self.target.mention,
                "Username": self.target.name,
                "User ID": self.target.id,
            }
            if isinstance(self.target, Member | User)
            else {
                "Channel": self.target.mention,
                "Name": self.target.name,
                "Channel ID": self.target.id,
            }
        )

        return (
            "### Target\n"
            f"{format_table(target_table)}\n"
            "### Action Information\n"
            f"{format_table(action_table)}"
        )

    async def _execute(
        self,
        actions: Actions,
        moderator: Member,
        *,
        reason: str,
        length: str | None,
        dtd: str | None,
        dm: bool,
        amount: int | None,
        force: bool,
    ) -> ActionResult[int] | ActionResult[None]:
        match self.action_type:
            case ActionType.lockdown_add:
                if not isinstance(self.target, GuildMessageableChannel):
                    raise TypeError

                return await actions.lockdown_add(
                    LockdownAddPayload(
                        moderator=moderator,
                        channel=self.target,
                        reason=reason,
                    ),
                )
            case ActionType.lockdown_remove:
                if not isinstance(self.target, GuildMessageableChannel):
                    raise TypeError

                return await actions.lockdown_remove(
                    LockdownRemovePayload(
                        moderator=moderator,
                        channel=self.target,
                        reason=reason,
                    ),
                )
            case ActionType.ban_add:
                if not isinstance(self.target, Member):
                    raise TypeError

                seconds_to_delete = 7 * 86400
                if dtd is not None:
                    with suppress(ValueError):
                        seconds_to_delete = int(dtd) * 86400

                return await actions.ban_add(
                    BanAddPayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                        seconds_to_delete=seconds_to_delete,
                    ),
                )
            case ActionType.ban_remove:
                if not isinstance(self.target, User):
                    raise TypeError

                return await actions.ban_remove(
                    BanRemovePayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                    ),
                )
            case ActionType.kick:
                if not isinstance(self.target, Member):
                    raise TypeError

                return await actions.kick(
                    KickPayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                    ),
                )
            case ActionType.quarantine_add:
                if not isinstance(self.target, Member):
                    raise TypeError

                return await actions.quarantine_add(
                    QuarantineAddPayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                    ),
                )
            case ActionType.quarantine_remove:
                if not isinstance(self.target, Member):
                    raise TypeError

                return await actions.quarantine_remove(
                    QuarantineRemovePayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                    ),
                )
            case ActionType.timeout_add:
                if not isinstance(self.target, Member):
                    raise TypeError

                try:
                    timeout_length = int(length) if length is not None else 0
                except ValueError:
                    timeout_length = 0

                return await actions.timeout_add(
                    TimeoutAddPayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                        length=timeout_length,
                    ),
                )
            case ActionType.timeout_remove:
                if not isinstance(self.target, Member):
                    raise TypeError

                return await actions.timeout_remove(
                    TimeoutRemovePayload(
                        moderator=moderator,
                        target=self.target,
                        reason=reason,
                        dm_user=dm,
                    ),
                )
            case ActionType.purge:
                if not isinstance(self.target, GuildMessageable):
                    raise TypeError

                return await actions.purge(
                    PurgePayload(
                        moderator=moderator,
                        target=self.purge_target,
                        reason=reason,
                        channel=self.target,
                        amount=amount or 0,
                        force=force,
                    ),
                )

    async def _build_result_view(
        self,
        interaction: Interaction,
        guild: Guild,
        result: ActionResult[int] | ActionResult[None],
    ) -> View:
        table: dict[str, str] = {}
        statuses: list[bool] = []
        notes: list[str] = []

        if not result.failed:
            table[self.action_type.readable] = f"{ACCEPTED_EMOJI} Success."
            statuses.append(True)
        else:
            table[self.action_type.readable] = f"{DENIED_EMOJI} Failure."
            statuses.append(False)

        if result.dmed is True:
            table["DMed Member"] = f"{ACCEPTED_EMOJI} Success."
            statuses.append(True)
        elif result.dmed is False:
            table["DMed Member"] = f"{DENIED_EMOJI} Failure."
            statuses.append(False)
            notes.append(
                "**DMed Member:** This failed because the target has their DMs closed.",
            )

        if result.logged is True:
            table["Logged"] = f"{ACCEPTED_EMOJI} Success."
            statuses.append(True)
        elif result.logged is False:
            table["Logged"] = f"{DENIED_EMOJI} Failure."
            statuses.append(False)

            if not await interaction.client.config(
                guild,
            ).get_moderation_logging_channel():
                notes.append(
                    "**Logged:** This server has not set up a logging channel for moderation.",
                )

        if self.action_type == ActionType.purge and isinstance(result.data, int):
            purge_line = f"Purged {result.data} message(s).\n"
        else:
            purge_line = ""

        subtitle = f"{purge_line}{format_table(table)}"

        footer = "\n-#".join(notes)

        if all(statuses):
            title = f"The {self.name} was successful."
            msg_type = MessageType.success
        elif any(statuses):
            title = f"The {self.name} was partially successful."
            msg_type = MessageType.warning
        else:
            title = f"The {self.name} failed."
            msg_type = MessageType.error

        result_view = View()
        result_view.add_text(
            format_message(
                msg_type,
                title=title,
                subtitle=subtitle,
                footer=footer,
                override=FormatOverride(
                    prefix=False,
                    punctuation=PunctuationOverride(
                        title=False,
                        footer=False,
                    ),
                ),
            ),
        )

        return result_view

    @override
    async def on_submit(self, interaction: Interaction) -> None:
        modal = self

        self._update_defaults()

        reason = self._reason.value
        length = (
            self._length.value if self.action_type == ActionType.timeout_add else None
        )
        dtd = self._dtd.value if self.action_type == ActionType.ban_add else None
        force = self._force.value if self.action_type == ActionType.purge else False
        dm = self._dm.value if self.has_dm else False

        amount: int | None = None

        await interaction.response.defer(ephemeral=True)

        if self.action_type == ActionType.purge:
            amount = await self._validate_purge(interaction, force=force)
            if amount is None:
                return

        summary = self._build_summary(
            reason=reason,
            length=length,
            dtd=dtd,
            amount=amount,
            force=force,
            dm=dm,
        )

        class EditOrExecuteRow(ActionRow["ModerationView"]):
            @button(label="Edit", style=ButtonStyle.grey)
            async def btn_edit(
                self,
                interaction: Interaction,
                _button: Button[ModerationView],
            ) -> None:
                if not self.view:
                    return

                await interaction.response.send_modal(
                    _ModerationModal(
                        modal.action_type,
                        modal.target,
                        purge_target=modal.purge_target,
                        edit_view=self.view,
                        state=modal,
                    ),
                )

            @button(label="Execute", style=ButtonStyle.red)
            async def btn_execute(
                self,
                interaction: Interaction,
                _button: Button[ModerationView],
            ) -> None:
                moderator = interaction.user

                await interaction.response.defer(ephemeral=True)

                guild = interaction.guild
                if not guild or not isinstance(moderator, Member):
                    return

                result = await modal._execute(
                    Actions(interaction.client, guild),
                    moderator,
                    reason=reason,
                    length=length,
                    dtd=dtd,
                    dm=dm,
                    amount=amount,
                    force=force,
                )

                result_view = await modal._build_result_view(interaction, guild, result)

                await interaction.edit_original_response(view=result_view)

        class ModerationView(View):
            def __init__(self) -> None:
                super().__init__()
                self.add_items(
                    Text(summary),
                    Separator(),
                    EditOrExecuteRow(),
                )

        view = ModerationView()

        if self.edit_view:
            await interaction.edit_original_response(view=view)
        else:
            await interaction.followup.send(view=view, ephemeral=True)


# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# send_moderation_modal
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


async def send_moderation_modal(
    interaction: Interaction,
    action_type: ActionType,
    target: Targetable,
    purge_target: Member | None = None,
) -> None:
    client = interaction.client
    user = interaction.user

    guild = interaction.guild
    if not guild or not isinstance(user, Member):
        return

    if isinstance(
        check_target := purge_target if action_type == ActionType.purge else target,
        Member,
    ):
        # ⸻ You cannot moderate yourself.

        if check_target == interaction.user:
            await send_bad_argument(
                interaction,
                subtitle={"target": "You cannot moderate yourself."},
            )
            return

        if not _hierarchy(user, ">", check_target):
            relation = (
                "equal to you"
                if _hierarchy(user, "==", check_target)
                else "higher than you"
            )
            await send_bad_argument(
                interaction,
                subtitle={
                    "target": f"{check_target.mention} is {relation} in the hierarchy.",
                },
                footer="Nice try" if check_target == client.user else "Bad argument",
            )
            return

        if check_target == client.user:
            await send_bad_argument(
                interaction,
                subtitle={"target": f"{check_target.mention} cannot be moderated."},
            )
            return

        manager = QuarantineManager(client, guild)

        if (
            action_type == ActionType.quarantine_remove
            and not await manager.is_quarantined(check_target)
        ):
            await send_bad_argument(
                interaction,
                subtitle={"target": f"{check_target.mention} is not quarantined."},
            )
            return

        if action_type == ActionType.quarantine_add and await manager.is_quarantined(
            check_target,
        ):
            await send_bad_argument(
                interaction,
                subtitle={"target": f"{check_target.mention} is already quarantined."},
            )
            return

        if action_type in {
            ActionType.ban_add,
            ActionType.kick,
            ActionType.timeout_add,
        } and await manager.is_quarantined(check_target):
            moderated = {
                ActionType.ban_add: "banned",
                ActionType.kick: "kicked",
                ActionType.timeout_add: "timed out",
            }[action_type]

            await send_bad_argument(
                interaction,
                subtitle={
                    "target": f"{check_target.mention} is currently quarantined and cannot be {moderated}. Remove them from quarantine first.",
                },
            )
            return

    if action_type in {
        ActionType.lockdown_add,
        ActionType.lockdown_remove,
    } and isinstance(target, GuildMessageableChannel):
        manager = LockdownManager(client, guild)

        if action_type == ActionType.lockdown_add and await manager.is_locked_down(
            target,
        ):
            await send_bad_argument(
                interaction,
                subtitle={"target": f"{target.mention} is already in lockdown."},
            )
            return

        if (
            action_type == ActionType.lockdown_remove
            and not await manager.is_locked_down(target)
        ):
            await send_bad_argument(
                interaction,
                subtitle={"target": f"{target.mention} is not in lockdown."},
            )
            return

    await interaction.response.send_modal(
        _ModerationModal(action_type, target, purge_target=purge_target),
    )
