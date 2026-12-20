from bot import Context
from constants import COG_EMOJI

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# .shutdown Logic
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


async def run_botowner_shutdown(ctx: Context) -> None:
    await ctx.send(
        f"{COG_EMOJI} **Shutting down bot.**\nShutting down bot...",
    )
    await ctx.bot.close()
