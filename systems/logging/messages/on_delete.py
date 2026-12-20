from io import BytesIO
from typing import Self, final

from discord import AllowedMentions, Message
from discord import File as DiscordFile
from discord.ext.commands import Cog
from discord.utils import format_dt, utcnow

from bot import Cordex
from bot.types import GuildMessageable
from bot.ui import Container, File, Separator, TextDisplay, View
from constants import COLOR_RED
from core.utilities import format_table, is_bot_owner

from ._base import attachments_display, channel_display, clean_and_truncate

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Message Delete Logging
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class MessageDeleteLogging(Cog):
    """Logs message deletion for guilds with it enabled."""

    def __init__(self, bot: Cordex) -> None:
        self.bot = bot

    @Cog.listener("on_message_delete")
    async def _listener_delete_messagedelete(self, message: Message) -> None:
        content = message.content
        attachments = message.attachments
        author = message.author
        channel = message.channel
        guild = message.guild

        if author.bot:
            return

        if not guild or not isinstance(channel, GuildMessageable):
            return

        log_channel = await self.bot.config(guild).get_messages_delete_logging_channel()
        if (
            log_channel is None
            or not log_channel.permissions_for(guild.me).send_messages
        ):
            return

        if content.startswith(".eval") and is_bot_owner(author):
            return

        @final
        class DeleteView(View):
            container = Container[Self](
                TextDisplay(f"# Message Deleted | {format_dt(utcnow(), 'F')}"),
                TextDisplay(
                    format_table(
                        {
                            "Author": f"{author.mention} | {author.id}",
                            "Channel": channel_display(channel),
                        },
                    ),
                ),
                color=COLOR_RED,
            )

            if attachments:
                container.add_items(
                    Separator(),
                    TextDisplay(
                        f"### Attachments\n{attachments_display(attachments)}",
                    ),
                )

            container.add_items(
                Separator(),
                TextDisplay(
                    "### Content\n"
                    f"{clean_and_truncate(content or '[No content, likely an embed or attachment]')}",
                ),
            )

            if len(clean_and_truncate(content)) > 1500:
                container.add_item(
                    File(
                        DiscordFile(
                            BytesIO(content.encode(encoding="utf-8")),
                            filename="deleted.txt",
                        ),
                    ),
                )

        await log_channel.send(
            view=DeleteView(),
            allowed_mentions=AllowedMentions.none(),
        )


async def setup(bot: Cordex) -> None:  # ruff: ignore[undocumented-public-function]
    await bot.add_cog(MessageDeleteLogging(bot))
