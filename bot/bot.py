# ruff: file-ignore[logging-error-instead-of-exception]
# pyright: reportImportCycles = false

from asyncio import to_thread
from importlib import import_module
from logging import getLogger as get_logger
from os import getenv
from pathlib import Path
from pkgutil import walk_packages
from typing import (
    TYPE_CHECKING,
    Literal,
    TypedDict,
    cast,
    final,
    overload,
    override,
)

from aiosqlite import Row
from discord import Guild, Intents, Message, Status, User
from discord import Interaction as BaseInteraction
from discord.app_commands import AppCommand as APICommand
from discord.ext.commands import Bot as BaseBot
from discord.ext.commands import (
    Cog,
    ExtensionAlreadyLoaded,
    ExtensionFailed,
    ExtensionNotFound,
    NoEntryPointError,
    when_mentioned_or,
)
from discord.ext.commands import Context as BaseContext
from discord.types.interactions import Interaction as InteractionPayload
from discord.utils import get as utils_get
from openai import AsyncOpenAI

from constants import DEVELOPER_IDS
from core.state import (
    BlocklistManager,
    Config,
    Connection,
    Restriction,
    connect,
)

if TYPE_CHECKING:
    from core.moderation import CaseManager

from .context import Context, Interaction, Tree
from .types import Route

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Bot & Client Management
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

PACKAGE_NAMES = ["commands", "core", "systems"]

log = get_logger("Cordex")

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# Cordex Class
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


@final
class Cordex(BaseBot["Interaction"]):
    """The main bot class."""

    def __init__(self) -> None:
        super().__init__(
            chunk_guilds_at_startup=True,
            case_insensitive=True,
            command_prefix=when_mentioned_or("."),
            help_command=None,
            intents=Intents.all(),
            status=Status.online,
            tree_cls=Tree,
        )
        self.version = "0.9.0"

        self.db: Connection

        self.blocklist = BlocklistManager(self)

        self._api_commands_cache: list[APICommand] = []
        self._command_restrictions_cache: dict[tuple[int, str], Restriction] = {}

        self.restarting: bool = False

        self.developers: list[User] = []

    @property
    def ai(self) -> AsyncOpenAI:
        """
        OpenAI client. Uses the `GEMINI_API_KEY` environment variable.

        Raises
        ------
        ValueError
            No key named GEMINI_API_KEY was found in the environment variables.
        """
        api_key = getenv("GEMINI_API_KEY")
        if not api_key:
            error = "No key named GEMINI_API_KEY found in environment variables"
            raise ValueError(error)

        return AsyncOpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        )

    @override
    async def add_cog(self, cog: Cog, /) -> None:  # pyright: ignore[reportIncompatibleMethodOverride]
        await super().add_cog(cog)

        if getattr(cog.__class__, "__requires_restriction__", False):
            for command in cog.walk_app_commands():
                command.extras["requires_restriction"] = True

        if getattr(cog.__class__, "__unrestrictable__", False):
            for command in cog.walk_app_commands():
                command.extras["unrestrictable"] = True

    def get_message(self, message_id: int) -> Message | None:
        """
        Get a `Message` by it's ID from the cache.

        Parameters
        ----------
        message_id : `int`
            The message ID to get in the cache.

        Returns
        -------
        `Message | None`
            The message, if found, otherwise `None`.
        """
        return utils_get(self.cached_messages, id=message_id)

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Cases
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def cases(self, guild: Guild, /) -> CaseManager:
        """
        Get the case manager for a guild.

        Parameters
        ----------
        guild : `Guild`
            The guild to get the case manager for.
        /

        Returns
        -------
        `CaseManager`
            The case manager for this guild.
        """
        from core.moderation import CaseManager  # ruff: ignore[import-outside-top-level]

        return CaseManager(self, guild)

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Configuration
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    def config(self, guild: Guild, /) -> Config:
        """
        Get the configuration for a guild.

        Parameters
        ----------
        guild : `Guild`
            The guild to get the configuration for.
        /

        Returns
        -------
        `Config`
            The configuration for this guild.
        """
        return Config(self, guild)

    async def delete_configs(self, *guild_ids: int) -> None:
        """
        Delete configurations for guilds.

        Parameters
        ----------
        *guild_ids : `int`
            The IDs of the guilds to delete the configuration for.
        /
        """
        await self.db.execute(t"DELETE FROM Config WHERE guild_id IN {guild_ids}")
        await self.db.commit()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Biography
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @overload
    async def get_biography(
        self,
        guild: Guild,
        /,
        *,
        fallback: Literal[True] = True,
    ) -> str: ...

    @overload
    async def get_biography(
        self,
        guild: Guild,
        /,
        *,
        fallback: Literal[False],
    ) -> str | None: ...

    async def get_biography(
        self,
        guild: Guild,
        /,
        *,
        fallback: bool = True,
    ) -> str | None:
        """
        Get the bot's biography for this guild.

        Parameters
        ----------
        guild : `Guild`
            The guild to get the biography for.
        fallback : `bool`
            Whether to fall back to the application's global biography when the guild has none.

        Returns
        -------
        `str` | `None`
            The biography for this guild, or `None` if there is none and `fallback` is `False`.
        """
        biography = (
            cast(
                "TypedDict[{'bio' : str}]",
                await self.http.request(
                    route=Route("PATCH", t"/guilds/{guild.id}/members/@me"),
                    json={},
                ),
            )["bio"]
            or None
        )

        if biography is None and fallback:
            application = await self.application_info()
            return application.description

        return biography

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Custom Context & Interaction
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @override
    async def get_context[ContextT: BaseContext[Cordex]](
        self,
        origin: Message | Interaction,
        *,
        cls: type[ContextT] = Context,
    ) -> ContextT | Context:
        return await super().get_context(origin, cls=cls)

    @overload
    def get_interaction(self, data: InteractionPayload) -> Interaction: ...

    @overload
    def get_interaction[InteractionT: BaseInteraction[Cordex]](
        self,
        data: InteractionPayload,
        *,
        cls: type[InteractionT],
    ) -> InteractionT: ...

    @override
    def get_interaction[OtherInteractionT: BaseInteraction[Cordex]](
        self,
        data: InteractionPayload,
        *,
        cls: type[OtherInteractionT | Interaction] = Interaction,
    ) -> OtherInteractionT | Interaction:
        return super().get_interaction(data, cls=cls)

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Startup
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    async def _load_cogs(self) -> None:
        seen: set[str] = set()

        for package_name in PACKAGE_NAMES:
            try:
                package = import_module(package_name)
            except Exception:
                log.exception("Failed to import package %s", package_name)
                continue

            modules_to_check = [package_name] + [
                info.name
                for info in walk_packages(package.__path__, f"{package.__name__}.")
            ]

            for name in modules_to_check:
                if name in seen or name.endswith("._base"):
                    continue

                try:
                    module = import_module(name)
                except Exception:
                    log.exception("Failed to import module %s", name)
                    continue

                if callable(getattr(module, "setup", None)):
                    seen.add(name)

        cogs = sorted(seen)

        for cog in cogs:
            cog_path = f"{cog.replace('.', '/')}.py"
            try:
                await self.load_extension(cog)
            except ExtensionNotFound:
                log.error(
                    "Failed to load cog %s; file was not found.",
                    cog_path,
                    exc_info=False,
                )
            except ExtensionAlreadyLoaded:
                log.warning(
                    "Failed to load cog %s; cog is already loaded.",
                    cog_path,
                    exc_info=False,
                )
            except NoEntryPointError:
                log.error(
                    "Failed to load cog %s; did you forget a setup function?",
                    cog_path,
                    exc_info=False,
                )
            except ExtensionFailed as e:
                log.error(
                    "Failed to load cog %s: %s",
                    cog_path,
                    e.original,
                    exc_info=False,
                )
            except Exception:
                log.exception("Failed to load cog %s", cog_path)
            else:
                log.info("Loaded cog '%s'", cog_path)

    @override
    async def setup_hook(self) -> None:
        if self.user:
            log.info("Logging in as %s with user ID %s", self.user.name, self.user.id)
            log.info("Serving %s guilds; %s users", len(self.guilds), len(self.users))

        self.developers = [
            user
            for developer_id in DEVELOPER_IDS
            if (user := await self.fetch_user(developer_id))
        ]

        # ⸻ aiosqlite

        db_path = Path("data/database.db")
        db_path.parent.mkdir(parents=True, exist_ok=True)

        self.db = await connect(str(db_path))
        self.db.row_factory = Row

        def read_schemas() -> list[tuple[Path, str]]:
            return [
                (schema, schema.read_text(encoding="utf-8"))
                for schema in Path("schemas").glob("*.sql")
            ]

        for path, schema in await to_thread(read_schemas):
            try:
                await self.db.executescript(schema)
            except Exception:
                log.exception("Failed to execute schema %s", path)
            else:
                log.info("Executed schema '%s'", path)

        await self.db.commit()

        # ⸻ Cogs

        await self._load_cogs()

        # ⸻ Cache

        await self._build_api_commands_cache()
        await self._build_command_restrictions_cache()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Commands Cache
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    async def _build_api_commands_cache(self) -> None:
        self._api_commands_cache = await self.tree.fetch_commands()

    def get_api_commands_cache(self) -> list[APICommand]:
        """
        Get all Discord-side app commands found in the cache.

        Returns
        -------
        `list[APICommand]`
            All Discord-side app commands found in the cache.
        """
        return self._api_commands_cache

    async def rebuild_api_commands_cache(self) -> None:
        """Rebuild the Discord-side app commands cache."""
        self._api_commands_cache.clear()
        await self._build_api_commands_cache()

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # Command Restrictions Cache
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    async def _build_command_restrictions_cache(self) -> None:
        grouped: dict[tuple[int, str], tuple[set[int], set[int]]] = {}

        async with self.db.execute(
            t"SELECT guild_id, command_name, target_type, target_id FROM CommandRestrictions",
        ) as cursor:
            rows = await cursor.fetchall()

        for row in rows:
            guild_id = cast("int", row[0])
            command_name = cast("str", row[1])
            target_type = cast("str", row[2])
            target_id = cast("int", row[3])

            users, roles = grouped.setdefault((guild_id, command_name), (set(), set()))

            if target_type == "role":
                roles.add(target_id)
            else:
                users.add(target_id)

        self._command_restrictions_cache = {
            key: Restriction(frozenset(users), frozenset(roles))
            for key, (users, roles) in grouped.items()
        }

    def get_command_restriction(
        self,
        guild: Guild,
        command_name: str,
        /,
    ) -> Restriction | None:
        """
        Get the restrictions for a command.

        Parameters
        ----------
        guild : `Guild`
            The guild to get the restrictions for.
        command_name : `str`
            The name of the command to get the restrictions for.
        /

        Returns
        -------
        `Restriction | None`
            The restrictions for the command. Possibly `None` if the command is not restricted or the command was not found.
        """
        return self._command_restrictions_cache.get((guild.id, command_name))

    def set_command_restriction(
        self,
        guild: Guild,
        command_name: str,
        restriction: Restriction | None,
        /,
    ) -> None:
        """
        Set the restrictions for a command.

        Parameters
        ----------
        guild : `Guild`
            The guild to set the restrictions for.
        command_name : `str`
            The name of the command to set the restrictions for.
        /
        """
        key = (guild.id, command_name)

        if restriction is None:
            self._command_restrictions_cache.pop(key, None)
        else:
            self._command_restrictions_cache[key] = restriction

    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
    # close
    # ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻

    @override
    async def close(self) -> None:
        if self.db:
            await self.db.close()

        await super().close()


cordex = Cordex()
