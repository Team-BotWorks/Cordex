# pyright: reportIncompatibleMethodOverride = false

from collections.abc import Mapping
from typing import Literal, Self, final, override

from discord import (
    Color,
    DisplayNameEffect,
    DisplayNameFont,
    DisplayNameStyle,
    HTTPException,
    SelectOption,
    TextStyle,
)

from bot import Interaction
from bot.ui import (
    ActionRow,
    Button,
    FileUpload,
    Label,
    Modal,
    Section,
    Select,
    TextDisplay,
    TextInput,
)
from constants import (
    EIGHTBIT_FONT_EMOJI,
    GG_SANS_FONT_EMOJI,
    HEADBANG_FONT_EMOJI,
    JELLYBEAN_FONT_EMOJI,
    JOURNAL_FONT_EMOJI,
    MAINFRAME_FONT_EMOJI,
    MEDIA_EMOJI,
    MEDIEVAL_FONT_EMOJI,
    MEMBER_EMOJI,
    MODERN_FONT_EMOJI,
    MONKEY_BARS_FONT_EMOJI,
    QUERY_EMOJI,
    SAKURA_FONT_EMOJI,
    TEMPO_FONT_EMOJI,
    VAMPYRE_FONT_EMOJI,
)
from core.exceptions import send_bad_argument, send_bad_operation
from core.paginator import NamedPaginator, PageData

from ._base import (
    COLOR_PATTERN,
    ResetButton,
    ResetCandidate,
    ResetHandler,
    find_violation,
)

type _ImageTypes   = Literal["avatar", "banner"]
type _StyleDetails = tuple[str, str, str | None]

_FONT_DETAILS   : dict[DisplayNameFont, _StyleDetails]   = {
    DisplayNameFont.cherry_bomb   : ("Sakura",      "Sakura font.",            SAKURA_FONT_EMOJI),
    DisplayNameFont.chicle        : ("Jellybean",   "Jellybean font.",         JELLYBEAN_FONT_EMOJI),
    DisplayNameFont.museo_moderno : ("Modern",      "Modern font.",            MODERN_FONT_EMOJI),
    DisplayNameFont.neo_castel    : ("Medieval",    "Medieval font.",          MEDIEVAL_FONT_EMOJI),
    DisplayNameFont.pixelify      : ("8Bit",        "8Bit font.",              EIGHTBIT_FONT_EMOJI),
    DisplayNameFont.sinistre      : ("Vampyre",     "Vampyre font.",           VAMPYRE_FONT_EMOJI),
    DisplayNameFont.default       : ("GG Sans",     "Discord's GG Sans font.", GG_SANS_FONT_EMOJI),
    DisplayNameFont.zilla_slab    : ("Tempo",       "Tempo font.",             TEMPO_FONT_EMOJI),
    DisplayNameFont.playpen_sans  : ("Monkey Bars", "Monkey Bars font.",       MONKEY_BARS_FONT_EMOJI),
    DisplayNameFont.orbitron      : ("Mainframe",   "Mainframe font.",         MAINFRAME_FONT_EMOJI),
    DisplayNameFont.new_rocker    : ("Headbang",    "Headbang font.",          HEADBANG_FONT_EMOJI),
    DisplayNameFont.kalam         : ("Journal",     "Journal font.",           JOURNAL_FONT_EMOJI),
}
_EFFECT_DETAILS : dict[DisplayNameEffect, _StyleDetails] = {
    DisplayNameEffect.solid    : ("Solid",    "1 color with no effect.",                                             None),
    DisplayNameEffect.gradient : ("Gradient", "1-5 colors with a static gradient.",                                  None),
    DisplayNameEffect.neon     : ("Neon",     "1 color with a neon glow.",                                           None),
    DisplayNameEffect.toon     : ("Toon",     "1 color with a subtle vertical gradient and stroke around the name.", None),
    DisplayNameEffect.pop      : ("Pop",      "1 color with a colored dropshadow.",                                  None),
    DisplayNameEffect.prism    : ("Prism",    "1-5 colors with a horizontally-moving gradient.",                     None),
    DisplayNameEffect.gummy    : ("Gummy",    "1-5 colors that squash and stretch.",                                 None),
}

# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻
# /server personalize Logic
# ⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻⸻


def _style_options(
    details : Mapping[DisplayNameFont, _StyleDetails] | Mapping[DisplayNameEffect, _StyleDetails],
) -> list[SelectOption]:
    return [
        SelectOption(
            label       = label,
            value       = str(style.value),
            description = description,
            emoji       = emoji,
        ) for style, (label, description, emoji) in details.items()
    ]


@final
class _FontSelect(Select["_PersonalizationView"]):
    def __init__(self) -> None:
        super().__init__(
            placeholder = "Select a font...",
            options     = _style_options(_FONT_DETAILS),
        )

    @override
    async def callback(self, interaction : Interaction) -> None:
        if not self.view:
            return

        await self.view.apply(interaction, font = DisplayNameFont(int(self.values[0])))


@final
class _EffectSelect(Select["_PersonalizationView"]):
    def __init__(self) -> None:
        super().__init__(
            placeholder = "Select an effect...",
            options     = _style_options(_EFFECT_DETAILS),
        )

    @override
    async def callback(self, interaction : Interaction) -> None:
        if not self.view:
            return

        await self.view.apply(interaction, effect = DisplayNameEffect(int(self.values[0])))


@final
class _ColorsModal(Modal, title = "Editing Effect Colors"):
    def __init__(self, view : _PersonalizationView) -> None:
        super().__init__()
        self.view = view

        colors = "-".join(f"{color.value:06X}" for color in view.name_colors)

        self._colors = TextInput[Self](
            placeholder = "ABCDEF or ABCDEF-123456-...",
            default     = colors,
            min_length  = 6,
            max_length  = 34,
        )
        self.colors  = Label[Self](
            text        = "Color(s)",
            description = "The display name's color(s), as hex without the #.",
            component   = self._colors,
        )

        self.add_item(self.colors)

    @override
    async def on_submit(self, interaction : Interaction) -> None:
        value       = self._colors.value.strip()
        multi_color = self.view.name_effect in {
            DisplayNameEffect.prism,
            DisplayNameEffect.gradient,
            DisplayNameEffect.gummy,
        }
        color_set   = value.split("-")

        if not COLOR_PATTERN.match(value) or (not multi_color and len(color_set) > 1) or len(color_set) > 5:
            error = (
                "Prism, Gradient, and Gummy must have between 1 and 5 colors of the form `ABCDEF-123456-...`."
                if multi_color else
                "Color must be of the form `ABCDEF`."
            )

            await send_bad_argument(
                interaction,
                title    = "set display name colors",
                subtitle = {"colors" : error},
            )
            return

        await self.view.apply(
            interaction,
            colors = [Color(int(color, 16)) for color in color_set],
        )


@final
class _ColorsButton(Button["_PersonalizationView"]):
    def __init__(self) -> None:
        super().__init__(label = "Edit Effect Colors")

    @override
    async def callback(self, interaction : Interaction) -> None:
        if not self.view:
            return

        await interaction.response.send_modal(_ColorsModal(self.view))


@final
class _ImageModal(Modal):
    def __init__(self, view : _PersonalizationView, target : _ImageTypes) -> None:
        super().__init__(title = f"Editing {target.title()}")
        self.view   = view
        self.target = target

        self._upload = FileUpload[Self]()
        self.upload  = Label[Self](
            text        = target.title(),
            description = f"The new {target} image (PNG, JPG, or GIF).",
            component   = self._upload,
        )

        self.add_item(self.upload)

    @override
    async def on_submit(self, interaction : Interaction) -> None:
        guild = interaction.guild
        if not guild:
            return

        me = guild.me
        if not me:
            return

        attachment = self._upload.values[0]

        try:
            data = await attachment.read()
            if self.target == "avatar":
                member = await me.edit(avatar = data)
            else:
                member = await me.edit(banner = data)
        except HTTPException:
            await send_bad_operation(interaction, title = f"set {self.target}")
            return

        if not member:
            return

        if self.target == "avatar":
            self.view.avatar_url = member.guild_avatar.url if member.guild_avatar else None
        if self.target == "banner":
            self.view.banner_url = member.guild_banner.url if member.guild_banner else None

        self.view.update_pages()

        await interaction.response.edit_message(view = self.view)


@final
class _ImageButton(Button["_PersonalizationView"]):
    def __init__(self, target : _ImageTypes) -> None:
        super().__init__(label = f"Edit {target.title()}")
        self.target : _ImageTypes = target

    @override
    async def callback(self, interaction : Interaction) -> None:
        if not self.view:
            return

        await interaction.response.send_modal(_ImageModal(self.view, self.target))


@final
class _BioModal(Modal, title = "Editing Biography"):
    def __init__(self, view : _PersonalizationView) -> None:
        super().__init__()
        self.view = view

        self._bio = TextInput[Self](
            style       = TextStyle.paragraph,
            placeholder = "Write a short biography...",
            default     = view.biography or view.default_biography,
            required    = False,
            max_length  = 300,
        )
        self.bio  = Label[Self](
            text        = "Biography",
            description = "The bot's server biography. Leave blank to remove it.",
            component   = self._bio,
        )

        self.add_item(self.bio)

    @override
    async def on_submit(self, interaction : Interaction) -> None:
        guild = interaction.guild
        if not guild:
            return

        me = guild.me
        if not me:
            return

        biography = self._bio.value.strip() or None

        if biography is not None and (violation := find_violation(biography)):
            await send_bad_argument(
                interaction,
                title    = "set biography",
                subtitle = {"biography" : violation},
            )
            return

        try:
            await me.edit(bio = biography)
        except HTTPException:
            await send_bad_operation(interaction, title = "set biography")
            return

        self.view.biography = biography
        self.view.update_pages()

        await interaction.response.edit_message(view = self.view)


@final
class _BioButton(Button["_PersonalizationView"]):
    def __init__(self) -> None:
        super().__init__(label = "Edit Biography")

    @override
    async def callback(self, interaction : Interaction) -> None:
        if not self.view:
            return

        await interaction.response.send_modal(_BioModal(self.view))


@final
class _PersonalizationView(NamedPaginator):
    def __init__(
        self,
        style             : DisplayNameStyle | None,
        *,
        avatar_url        : str              | None,
        banner_url        : str              | None,
        biography         : str              | None,
        default_biography : str,
    ) -> None:
        self.name_font         = style.font         if style else DisplayNameFont.default
        self.name_effect       = style.effect       if style else DisplayNameEffect.solid
        self.name_colors       = list(style.colors) if style else []
        self.avatar_url        = avatar_url
        self.banner_url        = banner_url
        self.biography         = biography
        self.default_biography = default_biography

        self.font_select      = _FontSelect()
        self.effect_select    = _EffectSelect()
        self.color_button     = _ColorsButton()
        self.avatar_button    = _ImageButton("avatar")
        self.banner_button    = _ImageButton("banner")
        self.biography_button = _BioButton()

        self.reset_handler = ResetHandler(
            candidates = self._reset_candidates,
            apply      = self._reset_apply,
            refresh    = self.update_pages,
        )

        self.style_reset_button     = ResetButton("Name Style", self.reset_handler)
        self.media_reset_button     = ResetButton("Avatar & Banner", self.reset_handler)
        self.biography_reset_button = ResetButton("Biography", self.reset_handler)

        initial_pages = [
            PageData(
                name        = "Name Style",
                emoji       = MEMBER_EMOJI,
                description = "Personalize my display name style's font, effect, and colors.",
                content     = [],
            ),
            PageData(
                name        = "Avatar & Banner",
                emoji       = MEDIA_EMOJI,
                description = "Personalize my avatar and banner.",
                content     = [],
            ),
            PageData(
                name        = "Biography",
                emoji       = QUERY_EMOJI,
                description = "Personalize my biography.",
                content     = [],
            ),
        ]

        super().__init__(initial_pages, container = True)
        self.update_pages()

    def _reset_candidates(self, category : str) -> list[ResetCandidate]:
        match category:
            case "Name Style":
                return [
                    ("font",   "Font",   self.name_font   != DisplayNameFont.default),
                    ("effect", "Effect", self.name_effect != DisplayNameEffect.solid),
                    ("colors", "Colors", bool(self.name_colors)),
                ]
            case "Avatar & Banner":
                return [
                    ("avatar", "Avatar", bool(self.avatar_url)),
                    ("banner", "Banner", bool(self.banner_url)),
                ]
            case "Biography":
                return [("biography", "Biography", bool(self.biography))]
            case _:
                return []

    async def _reset_apply(self, interaction : Interaction, keys : set[str]) -> None:
        guild = interaction.guild
        if not guild:
            return

        me = guild.me
        if not me:
            return

        if keys & {"font", "effect", "colors"}:
            font   = DisplayNameFont.default if "font"   in keys else self.name_font
            effect = DisplayNameEffect.solid if "effect" in keys else self.name_effect
            colors = []                      if "colors" in keys else list(self.name_colors)

            if effect not in {
                DisplayNameEffect.prism,
                DisplayNameEffect.gradient,
                DisplayNameEffect.gummy,
            }:
                colors = colors[:1]

            await me.edit(
                display_name_font   = font,
                display_name_effect = effect,
                display_name_colors = [*colors],
            )
            self.name_font   = font
            self.name_effect = effect
            self.name_colors = colors
        if "avatar" in keys:
            await me.edit(avatar = None)
            self.avatar_url = None
        if "banner" in keys:
            await me.edit(banner = None)
            self.banner_url = None
        if "biography" in keys:
            await me.edit(bio = None)
            self.biography = None

    async def apply(
        self,
        interaction : Interaction,
        *,
        font        : DisplayNameFont   | None = None,
        effect      : DisplayNameEffect | None = None,
        colors      : list[Color]       | None = None,
    ) -> None:
        guild = interaction.guild
        if not guild:
            return

        me = guild.me
        if not me:
            return

        font       = font   if font   is not None else self.name_font
        effect     = effect if effect is not None else self.name_effect
        color_list = colors if colors is not None else self.name_colors

        multi_color = effect in {
            DisplayNameEffect.prism,
            DisplayNameEffect.gradient,
            DisplayNameEffect.gummy,
        }

        if multi_color:
            if len(color_list) > 5:
                color_list = color_list[:5]
        elif len(color_list) > 1:
            if colors is not None:
                await send_bad_argument(
                    interaction,
                    title    = "set display name style",
                    subtitle = {"colors" : "Only Prism, Gradient, and Gummy accept multiple colors."},
                )
                return

            color_list = color_list[:1]

        try:
            await me.edit(
                display_name_font   = font,
                display_name_effect = effect,
                display_name_colors = [*color_list],
            )
        except HTTPException:
            await send_bad_operation(interaction, title = "set display name style")
            return

        self.name_font   = font
        self.name_effect = effect
        self.name_colors = color_list

        self.update_pages()

        await interaction.response.edit_message(view = self)

    def update_pages(self) -> None:
        colors = "-".join(f"`{color.value:06X}`" for color in self.name_colors) or "None"

        for option in self.font_select.options:
            option.default = option.value == str(self.name_font.value)

        for option in self.effect_select.options:
            option.default = option.value == str(self.name_effect.value)

        s = "s" if len(self.name_colors) > 1 else ""
        txt_colors = (
           f"**Color{s}**\n"
           f"{colors}\n"
            "Set one hex color, or up to five for Prism, Gradient, and Gummy."
        )

        txt_avatar = (
            (
                f"**Avatar**\n"
                f"[View current avatar.]({self.avatar_url})"
            ) if self.avatar_url else (
                "**Avatar**\n"
                "No server avatar is set."
            )
        )

        txt_banner = (
            (
                f"**Banner**\n"
                f"[View current banner.]({self.banner_url})"
            ) if self.banner_url else (
                "**Banner**\n"
                "No server banner is set."
            )
        )

        biography = self.biography or self.default_biography
        txt_biography = (
            (
                "**Biography**\n"
                f">>> {biography}"
            ) if biography else (
                "**Biography**\n"
                "No server biography is set."
            )
        )

        self.style_reset_button.disabled = not (
            self.name_font      != DisplayNameFont.default
            or self.name_effect != DisplayNameEffect.solid
            or self.name_colors
        )
        self.media_reset_button.disabled     = not (self.avatar_url or self.banner_url)
        self.biography_reset_button.disabled = not self.biography

        self.pages = [
            PageData(
                name        = "Name Style",
                emoji       = MEMBER_EMOJI,
                description = "Personalize my display name style's font, effect, and colors.",
                content     = [
                    Section("# Name Style", accessory = self.style_reset_button),
                    TextDisplay("**Font**"),
                    ActionRow(self.font_select),
                    TextDisplay("**Effect**"),
                    ActionRow(self.effect_select),
                    Section(txt_colors, accessory = self.color_button),
                ],
            ),
            PageData(
                name        = "Avatar & Banner",
                emoji       = MEDIA_EMOJI,
                description = "Personalize my avatar and banner.",
                content     = [
                    Section("# Avatar & Banner", accessory = self.media_reset_button),
                    Section(txt_avatar, accessory = self.avatar_button),
                    Section(txt_banner, accessory = self.banner_button),
                ],
            ),
            PageData(
                name        = "Biography",
                emoji       = QUERY_EMOJI,
                description = "Personalize my biography.",
                content     = [
                    Section("# Biography", accessory = self.biography_reset_button),
                    Section(txt_biography, accessory = self.biography_button),
                ],
            ),
        ]


async def run_server_personalize(interaction : Interaction) -> None:
    """
    Personalize Cordex's avatar, banner, biography, and display name style.

    Parameters
    ----------
    interaction : `Interaction`
        The interaction context to run the command with.
    """
    guild = interaction.guild
    if not guild:
        return

    me = guild.me
    if not me:
        return

    biography         = await interaction.client.get_biography(guild, fallback = False)
    default_biography = (await interaction.client.application_info()).description

    avatar = me.guild_avatar
    banner = me.guild_banner

    view = _PersonalizationView(
        me.display_name_style,
        avatar_url        = avatar.url if avatar else None,
        banner_url        = banner.url if banner else None,
        biography         = biography,
        default_biography = default_biography,
    )
    view.user = interaction.user
    await interaction.response.send_message(view = view)
    view.message = await interaction.original_response()
