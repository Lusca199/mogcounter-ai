import re
import urllib.parse
import discord
from discord.ext import commands

import config
import database
from utils.image import generate_mog_card
from utils.tiers import get_aura_tier

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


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
        """Exibe o changelog do MogCounter AI v4.0."""
        embed = discord.Embed(
            title="🚀 v4.0 — MogCounter AI Evolved",
            description="Principais novidades da atualização v4.0:",
            color=0x3B82F6,
        )
        updates = [
            "• **Sistema de Tiers:** Evolua de *Obliterated* até *Sovereign* com badges e cores dinâmicas.",
            "• **Loja & Inventário (`!loja`, `!comprar`, `!mochila`):** Escudo de Aura (2h), Amuleto Crítico e Moeda Viciada.",
            "• **Bounties (`!bounty`, `!bounties`):** Coloque recompensas na cabeça de alvos para quem moggar primeiro.",
            "• **Duelo Direto (`!duelo`):** Desafio 1v1 rápido (Aceitar/Rejeitar) com taxa de queima de 5% e registro no ledger.",
            "• **Economia & Ledger (`!daily`, `!doar`, `!historico`, `!temporadas`):** Sequência diária progressiva, transferências com taxa, histórico auditável e Hall da Fama.",
            "• **Card Personalizado (`!customizar`):** Configure a cor HEX e imagem de fundo do seu MogCard 3D.",
        ]
        embed.add_field(name="📦 Novidades da Versão 4.0", value="\n".join(updates), inline=False)
        embed.set_footer(text="Use !ajuda para ver todos os comandos disponíveis.")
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
            await ctx.send("🏛️ Nenhuma temporada arquivada ainda. A temporada atual segue em andamento!")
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
    async def customizar(self, ctx, cor_hex: str = None, bg_url: str = None):
        """Personaliza a cor HEX e a URL de fundo (https:// ou clear) do seu MogCard."""
        if not cor_hex or not HEX_COLOR_RE.match(cor_hex):
            await ctx.send(
                "❌ Informe uma cor HEX válida no formato `#RRGGBB`! Ex.: `!customizar #f59e0b` ou `!customizar #3b82f6 clear`"
            )
            return

        resolved_bg = None
        if bg_url is not None:
            if bg_url.lower() == "clear":
                resolved_bg = ""
            elif bg_url.startswith("https://"):
                resolved_bg = bg_url
            else:
                await ctx.send(
                    "❌ A URL de fundo deve começar com `https://` (ou use `clear` para remover o fundo)."
                )
                return

        prefs = await database.update_card_preferences(
            ctx.author.id,
            card_color=cor_hex.lower(),
            background_url=resolved_bg,
        )
        bg_status = (
            "Removido"
            if prefs["background_url"] == ""
            else prefs["background_url"]
        )
        embed = discord.Embed(
            title="🎨 MogCard Personalizado!",
            description=(
                f"**Cor Principal:** `{prefs['card_color']}`\n"
                f"**Imagem de Fundo:** {bg_status}"
            ),
            color=int(prefs["card_color"].lstrip("#"), 16),
        )
        await ctx.send(embed=embed)

    @commands.command(aliases=["help", "comandos"])
    async def ajuda(self, ctx):
        """Lista todos os comandos organizados por categoria."""
        embed = discord.Embed(
            title="📖 Guia de Comandos — MogCounter AI v4.0",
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
                "`!historico [@usuario]` — Últimos 10 eventos no ledger\n"
                "`!temporadas` — Hall da Fama de temporadas anteriores\n"
                "`!customizar <#hex> [https://...|clear]` — Personaliza seu MogCard\n"
                "`!att` — Changelog da versão 4.0"
            ),
            inline=False,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Info(bot))
