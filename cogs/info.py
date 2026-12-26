import asyncio
import io
import re
import shlex
import urllib.parse
import aiohttp
import discord
from discord.ext import commands
from PIL import Image, ImageOps

import config
import database
from utils.image import generate_mog_card
from utils.tiers import (
    CARD_FINISHES,
    CARD_OPACITIES,
    CARD_OPACITY_ALIASES,
    TAGLINE_MAX_LEN,
    get_aura_tier,
)
from version import PATCH_DATE, SEASON, SEASON_LABEL, VERSION

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_BG_BYTES = 6 * 1024 * 1024
DISCORD_CDN_PREFIXES = (
    "https://cdn.discordapp.com/",
    "https://media.discordapp.net/",
)

_CUSTOMIZE_KEY_MAP = {
    "cor": "cor",
    "color": "cor",
    "fundo": "fundo",
    "bg": "fundo",
    "finish": "finish",
    "acabamento": "finish",
    "opacidade": "opacidade",
    "opacity": "opacidade",
    "tag": "tag",
    "tagline": "tag",
    "callsign": "tag",
    "frase": "tag",
}


def _process_bg_image_sync(raw_bytes: bytes) -> tuple[bytes, str]:
    """Converte e redimensiona uma imagem para WebP 360x500 (aspect-fill) para o card."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        fitted = ImageOps.fit(img, (360, 500), method=Image.Resampling.LANCZOS).convert("RGB")
        out = io.BytesIO()
        fitted.save(out, format="WEBP", quality=82)
        return out.getvalue(), "image/webp"


async def _download_and_process_bg(url: str) -> tuple[bytes, str]:
    """Baixa uma imagem via HTTPS (até 6 MB) e converte para WebP 360x500."""
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise ValueError(f"HTTP {resp.status}")
            if resp.content_length and resp.content_length > MAX_BG_BYTES:
                raise ValueError("Imagem excede 6 MB.")
            raw = await resp.content.read(MAX_BG_BYTES + 1)
            if not raw:
                raise ValueError("Resposta vazia.")
            if len(raw) > MAX_BG_BYTES:
                raise ValueError("Imagem excede 6 MB.")
    return await asyncio.to_thread(_process_bg_image_sync, raw)


def _tokenize_customize_args(raw_args: str) -> list[str]:
    try:
        raw_tokens = shlex.split(raw_args)
    except ValueError:
        raw_tokens = raw_args.split()

    tokens: list[str] = []
    for tok in raw_tokens:
        if "=" in tok:
            left, right = tok.split("=", 1)
            if left.lower() in _CUSTOMIZE_KEY_MAP:
                tokens.append(left)
                tokens.append(right)
                continue
        tokens.append(tok)
    return tokens


def _format_prefs_summary(prefs: dict) -> tuple[str, str, str, str, str]:
    color_label = f"`{prefs['card_color']}`" if prefs.get("card_color") else "Automática (Tier)"
    if prefs.get("has_bg_blob"):
        bg_label = "Upload salvo (WebP)"
    elif prefs.get("background_url"):
        bg_label = prefs["background_url"]
    else:
        bg_label = "Nenhum"

    finish_key = prefs.get("finish", "matte")
    finish_info = CARD_FINISHES.get(finish_key, CARD_FINISHES["matte"])
    finish_label = f"`{finish_key}` — {finish_info['label']}"

    opacity_key = prefs.get("bg_opacity", "subtle")
    opacity_pct = int(round(CARD_OPACITIES.get(opacity_key, 0.16) * 100))
    opacity_label = f"`{opacity_key}` ({opacity_pct}%)"

    tagline = prefs.get("tagline") or ""
    tag_label = f"`{tagline}`" if tagline else "Nenhum"
    return color_label, bg_label, finish_label, opacity_label, tag_label


def _format_ledger_entry(ev: dict) -> str:
    ev_type = ev.get("event_type", "")
    actor = ev.get("actor_name") or "?"
    target = ev.get("target_name") or "?"
    delta = int(ev.get("delta") or 0)
    details = ev.get("details") or ""
    created_at = ev.get("created_at")
    ts = f"<t:{int(created_at.timestamp())}:R>" if created_at else ""
    delta_str = f"+{delta}" if delta > 0 else str(delta)

    if ev_type == "mog":
        msg = f"🤫 **{actor}** moggou **{target}** (`{delta_str}`)"
    elif ev_type == "reversal":
        msg = f"💀 **{actor}** tomou Reversal de **{target}** (`{delta_str}`)"
    elif ev_type == "shield_blocked":
        msg = f"🛡️ **{target}** bloqueou ataque de **{actor}** com Escudo"
    elif ev_type == "bounty":
        msg = f"🎯 **{actor}** coletou bounty de **{target}** (`{delta_str}`)"
    elif ev_type == "bounty_placed":
        msg = f"🎯 **{actor}** colocou bounty em **{target}** (`{delta_str}`)"
    elif ev_type == "duel":
        msg = f"⚔️ **{actor}** venceu **{target}** no duelo (`{delta_str}`)"
    elif ev_type == "cassino":
        msg = f"🎰 **{actor}** no cassino (`{delta_str}`)"
    elif ev_type == "daily":
        msg = f"🎁 **{actor}** resgatou daily (`{delta_str}`)"
    elif ev_type == "transfer":
        msg = f"💸 **{actor}** doou `{delta_str}` para **{target}**"
    elif ev_type == "shop_buy":
        msg = f"🛒 **{actor}** comprou item (`{delta_str}`)"
    elif ev_type == "rollem_bad":
        msg = f"🎲 **{actor}** teve azar no Rollem (`{delta_str}`)"
    elif ev_type == "rollem_luck":
        msg = f"🍀 **{actor}** teve sorte no Rollem (`{delta_str}`)"
    else:
        msg = f"• `{ev_type}` **{actor}** (`{delta_str}`)"

    if details and ev_type in ("cassino", "shop_buy", "daily"):
        msg += f" — _{details}_"
    if ts:
        msg = f"{ts} {msg}"
    return msg


class Info(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def att(self, ctx):
        """Exibe as notas da atualização atual no formato Valve / Dota 2."""
        embed = discord.Embed(
            title=f"📜 Atualização {VERSION} — {SEASON_LABEL}",
            description=f"Início oficial da **{SEASON_LABEL}** ({PATCH_DATE}). Notas da atualização `{VERSION}`:",
            color=0x3B82F6,
        )
        embed.add_field(
            name="🌐 Geral & Dashboard",
            value=(
                "• Abertura oficial da Season 1 com ranking zerado e servidor dedicado 24/7.\n"
                "• Interface do Ranking simplificada e Hall da Fama disponível em `!temporadas`."
            ),
            inline=False,
        )
        embed.add_field(
            name="⚔️ Combate & Recompensas",
            value=(
                "• `!mog` (cooldown 15s, crítico 2x e risco de Reversal).\n"
                "• `!duelo` 1v1 direto (taxa de queima de 5%) e sistema de `!bounty` / `!bounties` (mín. 5 Aura)."
            ),
            inline=False,
        )
        embed.add_field(
            name="💰 Economia & Itens da Loja",
            value=(
                "• `!daily` progressivo (3 a 8 Aura), `!cassino` (50/50 ou 60/40 c/ Moeda, jackpot 2.5x) e `!doar` (taxa 5% >= 20).\n"
                "• Loja (`!loja` / `!comprar`): `shield` (15), `crit_charm` (20) e `lucky_coin` (25)."
            ),
            inline=False,
        )
        embed.add_field(
            name="🃏 MogCard 2D/3D",
            value=(
                "• `!perfil` e `!customizar` com paridade 2D/3D, 4 acabamentos físicos (`matte`, `anodized`, `grid`, `halftone`), upload WebP e bancada live no navegador."
            ),
            inline=False,
        )
        embed.set_footer(text=f"MogCounter AI · Patch {VERSION} ({SEASON_LABEL}) · Use !ajuda para comandos")
        await ctx.send(embed=embed)

    @commands.command()
    async def perfil(self, ctx, member: discord.Member = None):
        """Exibe o perfil completo de aura, tier, stats e MogCard."""
        target = member or ctx.author
        stats = await database.get_user_stats(target.id)
        if not stats:
            await ctx.send(f"📉 **{target.display_name}** ainda não possui registros de aura no banco.")
            return

        tier = get_aura_tier(stats["aura"])
        tier_color = int(tier["color_hex"].lstrip("#"), 16)

        url = target.avatar.url if target.avatar else target.default_avatar.url
        await database.update_user_avatar(target.id, target.display_name, str(url))
        safe_url = urllib.parse.quote(str(url), safe="")
        card_url = f"{config.DASHBOARD_URL}/card/{target.id}?avatar={safe_url}"

        embed = discord.Embed(
            title=f"🃏 Perfil de Aura: {target.display_name}",
            description=f"*{tier['flavor']}*",
            color=tier_color,
        )
        embed.add_field(name="✨ Aura", value=f"`{stats['aura']}`", inline=True)
        embed.add_field(name="🏅 Tier", value=f"`{tier['name']} — {tier['title']}`", inline=True)
        embed.add_field(name="🏆 Rank", value=f"`#{stats['rank']}`", inline=True)

        embed.add_field(name="📈 Peak Aura", value=f"`{stats['peak_aura']}`", inline=True)
        embed.add_field(name="🔥 Win Streak", value=f"`{stats['win_streak']}` (máx. `{stats['best_streak']}`)", inline=True)
        embed.add_field(
            name="🤫 Mogs G/R",
            value=f"`{stats['mogs_given']}G / {stats['mogs_received']}R`",
            inline=True,
        )

        shield_status = "🛡️ Ativo" if stats.get("shield_active") else "Inativo"
        embed.add_field(name="🛡️ Escudo", value=shield_status, inline=True)

        if stats.get("bounty", 0) > 0:
            embed.add_field(name="🎯 Bounty", value=f"`{stats['bounty']}` Aura", inline=True)

        view = discord.ui.View()
        view.add_item(
            discord.ui.Button(
                label="✨ Ver Carta Holográfica 3D",
                url=card_url,
                style=discord.ButtonStyle.link,
            )
        )
        view.add_item(
            discord.ui.Button(
                label="📊 Ranking Web",
                url=config.DASHBOARD_URL,
                style=discord.ButtonStyle.link,
            )
        )

        try:
            async with ctx.typing():
                prefs = await database.get_card_preferences(target.id)
                bg_tuple = (
                    await database.get_card_bg_blob(target.id)
                    if prefs.get("has_bg_blob")
                    else None
                )
                try:
                    buf = await generate_mog_card(
                        target.display_name,
                        stats["aura"],
                        stats["rank"],
                        str(url),
                        stats=stats,
                        prefs=prefs,
                        bg_bytes=(bg_tuple[0] if bg_tuple else None),
                    )
                except TypeError:
                    try:
                        buf = await generate_mog_card(
                            target.display_name,
                            stats["aura"],
                            stats["rank"],
                            str(url),
                            stats=stats,
                        )
                    except TypeError:
                        buf = await generate_mog_card(
                            target.display_name,
                            stats["aura"],
                            stats["rank"],
                            str(url),
                        )
                await ctx.send(embed=embed, file=discord.File(buf, filename="card.png"), view=view)
        except Exception as e:
            print(f"Erro ao gerar card 2D: {e}")
            await ctx.send(embed=embed, view=view)

    @commands.command(aliases=["top", "leaderboard"])
    async def ranking(self, ctx):
        """Exibe o ranking global dos Top 10 jogadores."""
        top = await database.get_leaderboard(limit=10)
        if not top:
            await ctx.send("📉 Ranking vazio.")
            return

        lines = []
        for idx, u in enumerate(top, start=1):
            tier = get_aura_tier(u["aura"])
            badges = []
            if u.get("win_streak", 0) >= 2:
                badges.append(f"🔥{u['win_streak']}")
            if u.get("bounty", 0) > 0:
                badges.append(f"🎯{u['bounty']}")
            badge_str = f" {' '.join(badges)}" if badges else ""
            lines.append(
                f"**{idx}. {u['user_name']}** [{tier['name']}] — `{u['aura']}` Aura{badge_str}"
            )

        embed = discord.Embed(
            title="🏆 Aura Leaderboard (Top 10)",
            description="\n".join(lines),
            color=0xFFD700,
        )
        embed.set_footer(text="🔥 = Win Streak | 🎯 = Bounty Ativo")
        await ctx.send(embed=embed)

    @commands.command(aliases=["hist", "ledger"])
    async def historico(self, ctx, member: discord.Member = None):
        """Exibe os 10 eventos mais recentes do ledger (global ou de um usuário)."""
        events = await database.get_recent_ledger(
            user_id=member.id if member else None,
            limit=10,
        )
        if not events:
            scope = f"para **{member.display_name}**" if member else "no servidor"
            await ctx.send(f"📜 Nenhum evento registrado {scope} ainda.")
            return

        title = (
            f"📜 Histórico de {member.display_name}"
            if member
            else "📜 Histórico Global (Últimos 10 Eventos)"
        )
        lines = [_format_ledger_entry(ev) for ev in events]
        embed = discord.Embed(
            title=title,
            description="\n".join(lines),
            color=0x64748B,
        )
        await ctx.send(embed=embed)

    @commands.command(aliases=["seasons", "hall"])
    async def temporadas(self, ctx):
        """Exibe o Hall da Fama das temporadas arquivadas."""
        records = await database.get_season_history(limit=15)
        if not records:
            await ctx.send(
                f"🏛️ **{SEASON_LABEL}** em andamento (Patch `{VERSION}`)! "
                "Nenhuma temporada anterior arquivada no Hall da Fama ainda."
            )
            return

        grouped: dict[int, list[dict]] = {}
        for row in records:
            grouped.setdefault(row["season_id"], []).append(row)

        embed = discord.Embed(
            title="🏛️ Hall da Fama — Temporadas Anteriores",
            color=0xF59E0B,
        )
        for season_id in sorted(grouped.keys(), reverse=True):
            entries = sorted(grouped[season_id], key=lambda r: r["rank"])
            lines = [
                f"**#{r['rank']}** {r['user_name']} — `{r['aura']}` Aura"
                for r in entries
            ]
            embed.add_field(
                name=f"Temporada {season_id}",
                value="\n".join(lines),
                inline=False,
            )

        await ctx.send(embed=embed)

    @commands.command(aliases=["card", "tema"])
    async def customizar(self, ctx, *, raw_args: str = ""):
        """Personaliza cor, fundo (upload/URL), acabamento, opacidade e callsign do seu MogCard."""
        raw_args = (raw_args or "").strip()
        attachments = ctx.message.attachments or []

        if not raw_args and not attachments:
            prefs = await database.get_card_preferences(ctx.author.id)
            color_label, bg_label, finish_label, opacity_label, tag_label = _format_prefs_summary(prefs)

            if prefs.get("card_color"):
                embed_color = int(prefs["card_color"].lstrip("#"), 16)
            else:
                stats = await database.get_user_stats(ctx.author.id)
                tier = get_aura_tier(stats["aura"] if stats else 0)
                embed_color = int(tier["color_hex"].lstrip("#"), 16)

            card_url = f"{config.DASHBOARD_URL}/card/{ctx.author.id}"
            embed = discord.Embed(
                title="🎨 Customização do MogCard",
                description=(
                    f"**Cor:** {color_label}\n"
                    f"**Fundo:** {bg_label}\n"
                    f"**Acabamento:** {finish_label}\n"
                    f"**Opacidade:** {opacity_label}\n"
                    f"**Callsign:** {tag_label}"
                ),
                color=embed_color,
            )
            embed.add_field(
                name="🛠️ Exemplos de uso",
                value=(
                    "`!customizar cor #f59e0b finish anodized opacidade media tag \"Aura Suprema\"`\n"
                    "`!customizar cor tier` • `!customizar fundo clear` • `!customizar reset`\n"
                    "Você também pode **anexar uma imagem** diretamente ao comando `!customizar`."
                ),
                inline=False,
            )
            embed.add_field(
                name="🎛️ Opções válidas",
                value=(
                    "**finish:** `matte`, `anodized`, `grid`, `halftone`\n"
                    "**opacidade:** `sutil` (`subtle`), `media` (`medium`), `forte` (`bold`)\n"
                    f"**tag:** até {TAGLINE_MAX_LEN} caracteres (`tag clear` limpa)"
                ),
                inline=False,
            )
            view = discord.ui.View()
            view.add_item(
                discord.ui.Button(
                    label="✨ Abrir Bancada 3D",
                    url=card_url,
                    style=discord.ButtonStyle.link,
                )
            )
            await ctx.send(embed=embed, view=view)
            return

        if raw_args.lower() == "reset" and not attachments:
            prefs = await database.update_card_preferences(
                ctx.author.id,
                card_color="",
                background_url="",
                clear_bg_blob=True,
                finish="matte",
                bg_opacity="subtle",
                tagline="",
            )
            embed = discord.Embed(
                title="♻️ MogCard Restaurado!",
                description=(
                    "Todas as preferências visuais foram resetadas para o padrão "
                    "(cor automática do Tier, sem fundo, acabamento `matte`, opacidade `subtle`, sem callsign)."
                ),
                color=0x64748B,
            )
            await ctx.send(embed=embed)
            return

        card_color: str | None = None
        background_url: str | None = None
        clear_bg_blob = False
        finish: str | None = None
        bg_opacity: str | None = None
        tagline: str | None = None
        bg_blob: bytes | None = None
        bg_mime: str | None = None

        if attachments:
            att = attachments[0]
            if att.size > MAX_BG_BYTES:
                await ctx.send("❌ A imagem anexada excede o limite de 6 MB.")
                return
            if att.content_type and not att.content_type.startswith("image/"):
                await ctx.send("❌ O anexo precisa ser uma imagem válida (PNG, JPG ou WebP).")
                return
            try:
                raw_bytes = await att.read()
                bg_blob, bg_mime = await asyncio.to_thread(_process_bg_image_sync, raw_bytes)
            except Exception:
                await ctx.send("❌ Não foi possível processar a imagem anexada. Use PNG, JPG ou WebP válidos.")
                return

        if raw_args:
            tokens = _tokenize_customize_args(raw_args)
            idx = 0

            # Sintaxe legada posicional: !customizar <#hex> [https://...|clear]
            if tokens and HEX_COLOR_RE.match(tokens[0]):
                card_color = tokens[0].lower()
                idx = 1
                if idx < len(tokens) and tokens[idx].lower() not in _CUSTOMIZE_KEY_MAP:
                    second = tokens[idx]
                    if second.lower() in ("clear", "reset"):
                        background_url = ""
                        clear_bg_blob = True
                    elif second.startswith("https://"):
                        background_url = second
                    else:
                        await ctx.send(
                            "❌ A URL de fundo deve começar com `https://` (ou use `clear` para remover o fundo)."
                        )
                        return
                    idx += 1
            elif len(tokens) == 1 and tokens[0].startswith("https://"):
                background_url = tokens[0]
                idx = 1

            while idx < len(tokens):
                raw_key = tokens[idx].lower()
                key = _CUSTOMIZE_KEY_MAP.get(raw_key)
                if key is None:
                    await ctx.send(
                        f"❌ Parâmetro desconhecido: `{tokens[idx]}`.\n"
                        "Use chaves como `cor #f59e0b`, `fundo https://...`, `finish anodized`, `opacidade media`, `tag \"Texto\"` ou `!customizar reset`."
                    )
                    return

                if idx + 1 >= len(tokens):
                    await ctx.send(f"❌ Faltou informar o valor para `{raw_key}`.")
                    return

                if key == "tag":
                    first_val = tokens[idx + 1]
                    if first_val.lower() in ("clear", "reset") or first_val == "":
                        tagline = ""
                        idx += 2
                    else:
                        parts = [first_val]
                        j = idx + 2
                        while j < len(tokens) and tokens[j].lower() not in _CUSTOMIZE_KEY_MAP:
                            parts.append(tokens[j])
                            j += 1
                        tagline = " ".join(parts)
                        idx = j
                    continue

                val = tokens[idx + 1]
                idx += 2

                if key == "cor":
                    if val.lower() in ("tier", "reset", "clear"):
                        card_color = ""
                    elif HEX_COLOR_RE.match(val):
                        card_color = val.lower()
                    else:
                        await ctx.send("❌ Cor inválida! Informe `#RRGGBB` ou `tier`/`reset`.")
                        return
                elif key == "fundo":
                    if val.lower() in ("clear", "reset"):
                        background_url = ""
                        clear_bg_blob = True
                    elif val.startswith("https://"):
                        background_url = val
                        clear_bg_blob = True
                    else:
                        await ctx.send(
                            "❌ A URL de fundo deve começar com `https://` (ou use `clear` para remover)."
                        )
                        return
                elif key == "finish":
                    f_val = val.lower()
                    if f_val not in CARD_FINISHES:
                        valid = ", ".join(f"`{k}`" for k in CARD_FINISHES)
                        await ctx.send(f"❌ Acabamento inválido! Opções: {valid}.")
                        return
                    finish = f_val
                elif key == "opacidade":
                    op_val = CARD_OPACITY_ALIASES.get(val.lower())
                    if op_val is None:
                        await ctx.send(
                            "❌ Opacidade inválida! Use `sutil` (`subtle`), `media` (`medium`) ou `forte` (`bold`)."
                        )
                        return
                    bg_opacity = op_val

        if bg_blob is not None and background_url is not None:
            await ctx.send("❌ Envie apenas um anexo de imagem ou um parâmetro `fundo`, não ambos.")
            return

        if background_url and background_url.startswith(DISCORD_CDN_PREFIXES):
            try:
                bg_blob, bg_mime = await _download_and_process_bg(background_url)
                background_url = None
                clear_bg_blob = False
            except Exception as exc:
                await ctx.send(
                    f"❌ Não foi possível importar a imagem do Discord ({exc}). Envie como anexo ou use outra URL `https://`."
                )
                return

        prefs = await database.update_card_preferences(
            ctx.author.id,
            card_color=card_color,
            background_url=background_url,
            finish=finish,
            bg_opacity=bg_opacity,
            tagline=tagline,
            bg_blob=bg_blob,
            bg_mime=bg_mime,
            clear_bg_blob=clear_bg_blob,
        )

        color_label, bg_label, finish_label, opacity_label, tag_label = _format_prefs_summary(prefs)
        if prefs.get("card_color"):
            embed_color = int(prefs["card_color"].lstrip("#"), 16)
        else:
            stats = await database.get_user_stats(ctx.author.id)
            tier = get_aura_tier(stats["aura"] if stats else 0)
            embed_color = int(tier["color_hex"].lstrip("#"), 16)

        card_url = f"{config.DASHBOARD_URL}/card/{ctx.author.id}"
        embed = discord.Embed(
            title="🎨 MogCard Personalizado!",
            description=(
                f"**Cor:** {color_label}\n"
                f"**Fundo:** {bg_label}\n"
                f"**Acabamento:** {finish_label}\n"
                f"**Opacidade:** {opacity_label}\n"
                f"**Callsign:** {tag_label}"
            ),
            color=embed_color,
        )
        view = discord.ui.View()
        view.add_item(
            discord.ui.Button(
                label="✨ Ver Carta Holográfica 3D",
                url=card_url,
                style=discord.ButtonStyle.link,
            )
        )
        await ctx.send(embed=embed, view=view)

    @commands.command(aliases=["help", "comandos"])
    async def ajuda(self, ctx):
        """Lista todos os comandos organizados por categoria."""
        embed = discord.Embed(
            title=f"📖 Guia de Comandos — MogCounter AI ({VERSION})",
            description="Comandos disponíveis no servidor:",
            color=0x3B82F6,
        )
        embed.add_field(
            name="⚔️ PvP & Bounties",
            value=(
                "`!mog @usuario` — Rouba aura do alvo (cooldown 15s; risco de Reversal; Escudo bloqueia)\n"
                "`!bounty @usuario <valor>` — Coloca recompensa pela cabeça do alvo (mín. 5 Aura)\n"
                "`!bounties` — Lista as recompensas ativas no servidor\n"
                "`!duelo @usuario <valor>` — Desafia para um duelo direto 1v1 (50/50, taxa de 5%)"
            ),
            inline=False,
        )
        embed.add_field(
            name="💰 Economia & Loja",
            value=(
                "`!daily` — Resgata recompensa diária progressiva (3 a 8 Aura)\n"
                "`!cassino <valor|all>` — Aposta aura (50% / 60% c/ Moeda, chance de Jackpot 2.5x)\n"
                "`!doar @usuario <valor>` — Transfere aura (taxa de 5% para >= 20)\n"
                "`!loja` — Mostra itens disponíveis\n"
                "`!comprar <chave>` — Compra `shield`, `crit_charm` ou `lucky_coin`\n"
                "`!mochila` — Mostra seus itens e tempo restante do Escudo"
            ),
            inline=False,
        )
        embed.add_field(
            name="📊 Perfil & Histórico",
            value=(
                "`!perfil [@usuario]` — Card 2D, stats completos, tier e link para Carta 3D\n"
                "`!ranking` — Top 10 jogadores do servidor\n"
                "`!historico [@usuario]` — Últimos 10 eventos e confrontos\n"
                "`!temporadas` — Hall da Fama de temporadas anteriores\n"
                "`!customizar [cor|fundo|finish|opacidade|tag|reset]` — Personaliza seu MogCard (aceita anexo de imagem)\n"
                f"`!att` — Notas da atualização {VERSION}"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Info(bot))
