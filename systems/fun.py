from asyncio import sleep
from datetime import UTC, date, datetime
from secrets import choice
from typing import final, override

from discord import CustomActivity, Member, Message, User
from discord.ext.commands import Cog
from discord.ext.tasks import loop

from bot import Cordex

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Fun
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

GREETINGS = [
    "hey",
    "hi",
    "hello",
    "yo",
    "wassup",
    "sup",
    "howdy",
    "greetings",
    "salutations",
    "hola",
    "ciao",
    "bonjour",
]
RESPONSES = [
    "Hello, human.",
    "Oh, hello.",
    "Hi...",
    "Oh, hi there.",
    "Hello... I guess...",
    "Oh, hey.",
    "Um, hello. 👋",
    "Hi. Is there something I can help with?",
    "Hello there.",
    "Hey.",
]


@final
class Fun(Cog):
    """Who doesn't like a little bit of fun? Responds to messages greeting the bot, and does a rare, joke rejection for some commands."""

    def __init__(self, bot: Cordex) -> None:
        self.bot = bot

        self.rejected_members: dict[Member | User, tuple[str, int]] = {}

        self._loop_fun.start()

    @override
    async def cog_unload(self) -> None:
        self._loop_fun.cancel()

    @loop(minutes=10)
    async def _loop_fun(self) -> None:
        today = datetime.now(UTC).date()
        age = today.year - 2026

        november_first_weekday = date(today.year, 11, 1).weekday()
        thanksgiving_day = 22 + (3 - november_first_weekday) % 7

        holidays = {
            (2, 14): "Happy Valentine's Day!",
            (
                6,
                9,
            ): f"Happy birthday to me! Today, I am {age} year{'' if age == 1 else 's'} old.",
            (7, 4): "Happy 4th of July!",
            (10, 31): "Happy Halloween!",
            (11, thanksgiving_day): "Happy Thanksgiving!",
            (12, 31): "Happy New Year's Eve!",
            (1, 1): "Happy New Year!",
        }

        # ⸻ Specific days win; the rest of December falls back to the holiday season
        target_text = holidays.get(
            (today.month, today.day),
            "Happy Holidays!" if today.month == 12 else None,
        )
        activity = self.bot.activity
        activity_text = (
            (activity.name or activity.state)
            if isinstance(activity, CustomActivity)
            else None
        )

        # ⸻ change_presence() doesn't update bot.activity, so store it ourselves.
        # This also keeps the status when the bot has to log in again.
        if target_text is not None:
            if activity_text != target_text:
                new_activity = CustomActivity(target_text)
                await self.bot.change_presence(activity=new_activity)
                self.bot.activity = new_activity
        elif activity is not None:
            await self.bot.change_presence(activity=None)
            self.bot.activity = None

    @_loop_fun.before_loop
    async def _beforeloop_fun(self) -> None:
        await self.bot.wait_until_ready()

    @Cog.listener("on_message")
    async def _listener_fun_message(self, message: Message) -> None:
        reference = (
            message.reference.resolved
            if message.reference and isinstance(message.reference.resolved, Message)
            else None
        )

        if message.author.bot:
            return

        greeted_by_reply = reference and reference.author == self.bot.user
        greeted_by_mention = self.bot.user in message.mentions

        if greeted_by_reply or greeted_by_mention:
            words = [word.strip(".,!?\"'") for word in message.content.lower().split()]
            greetings = any(trigger in words for trigger in GREETINGS)
            if greetings:
                async with message.channel.typing():
                    await sleep(1)
                    await message.reply(content=choice(RESPONSES))


async def setup(bot: Cordex) -> None:  # ruff: ignore[undocumented-public-function]
    await bot.add_cog(Fun(bot))
