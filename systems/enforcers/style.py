from typing import final

from discord import Guild
from discord.enums import DisplayNameEffect, DisplayNameFont
from discord.ext.commands import Cog

from bot import Cordex
from constants import COLOR_BLACK, COLOR_WHITE

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Style Enforcing
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class StyleEnforcer(Cog):
    """Sets the bot's name style upon joining a guild."""

    def __init__(self, bot : Cordex) -> None:
        self.bot = bot

    @Cog.listener("on_guild_join")
    async def _listener_styleenforce_guildjoin(self, guild : Guild) -> None:
        await guild.me.edit(
            display_name_font   = DisplayNameFont.zilla_slab,
            display_name_effect = DisplayNameEffect.gradient,
            display_name_colors = [COLOR_WHITE, COLOR_BLACK],
        )


async def setup(bot : Cordex) -> None:  # ruff: ignore[undocumented-public-function]
    await bot.add_cog(StyleEnforcer(bot))
