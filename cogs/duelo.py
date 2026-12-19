import asyncio
import discord
from discord.ext import commands

import database


def _build_duel_result_embed(
    attacker: discord.Member,
    target: discord.Member,
    result: dict,
) -> discord.Embed:
    winner_is_atk = result["winner_id"] == str(attacker.id)
    winner_name = attacker.display_name if winner_is_atk else target.display_name

    lines = [
        f"👑 **VENCEDOR:** `{winner_name}`",
        f"💰 **PRÊMIO LÍQUIDO:** `+{result['net_gain']}` Aura (Taxa queimada: `{result['tax']}`)",
        "",
        f"💠 **{attacker.display_name}**: `{result['attacker_aura']}` Aura",
        f"💠 **{target.display_name}**: `{result['target_aura']}` Aura",
    ]

    embed = discord.Embed(
        title="⚔️ RESULTADO DO DUELO!",
        description="\n".join(lines),
        color=0xFFD700,
    )
    embed.set_footer(text="A sorte favorece os determinados.")
    return embed


class DueloChallengeView(discord.ui.View):
    def __init__(self, ctx, target: discord.Member, bet_amount: int, timeout: float = 60):
        super().__init__(timeout=timeout)
        self.ctx = ctx
        self.target = target
        self.bet_amount = bet_amount
        self.message: discord.Message | None = None
        self.resolved = False
        self._lock = asyncio.Lock()

    @discord.ui.button(label="Aceitar Duelo", emoji="⚔️", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message(
                "❌ Você não é o alvo deste duelo!", ephemeral=True
            )
            return

        async with self._lock:
            if self.resolved:
                await interaction.response.send_message(
                    "⚠️ Este desafio já foi encerrado.", ephemeral=True
                )
                return
            self.resolved = True
            self.stop()

        res = await database.process_duel(
            self.ctx.author.id,
            self.ctx.author.display_name,
            self.target.id,
            self.target.display_name,
            self.bet_amount,
        )

        if res.get("status") == "insufficient":
            await interaction.response.edit_message(
                content="❌ Um dos duelistas faliu durante o processo! Duelo cancelado.",
                embed=None,
                view=None,
            )
            return
        if res.get("status") != "ok":
            await interaction.response.edit_message(
                content="⚠️ Erro ao processar o duelo no banco de dados.",
                embed=None,
                view=None,
            )
            return

        embed = _build_duel_result_embed(self.ctx.author, self.target, res)
        await interaction.response.edit_message(content=None, embed=embed, view=None)

    @discord.ui.button(label="Rejeitar", emoji="🏳️", style=discord.ButtonStyle.danger)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message(
                "❌ Você não pode recusar pelos outros!", ephemeral=True
            )
            return

        async with self._lock:
            if self.resolved:
                await interaction.response.send_message(
                    "⚠️ Este desafio já foi encerrado.", ephemeral=True
                )
                return
            self.resolved = True
            self.stop()

        await interaction.response.edit_message(
            content=f"🏳️ **{self.target.display_name}** rejeitou o duelo contra **{self.ctx.author.display_name}**!",
            embed=None,
            view=None,
        )

    async def on_timeout(self) -> None:
        if self.resolved:
            return
        self.resolved = True
        if self.message is not None:
            try:
                await self.message.edit(
                    content="⌛ O duelo expirou. O alvo demorou demais para responder.",
                    embed=None,
                    view=None,
                )
            except discord.HTTPException:
                pass


class Duelo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def duelo(self, ctx, member: discord.Member, bet: int):
        """Inicia um duelo direto (50/50) de aura contra outro usuário."""
        if member.bot:
            await ctx.send("❌ Você não pode duelar contra bots!")
            return

        if member.id == ctx.author.id:
            await ctx.send("❌ Você não pode duelar contra si mesmo, narcisista!")
            return

        if bet <= 0:
            await ctx.send("❌ A aposta deve ser um valor positivo de aura!")
            return

        stats_atk = await database.get_user_stats(ctx.author.id)
        stats_tgt = await database.get_user_stats(member.id)

        if not stats_atk or stats_atk["aura"] < bet:
            await ctx.send(f"❌ Você não tem `{bet}` de aura para apostar!")
            return

        if not stats_tgt or stats_tgt["aura"] < bet:
            await ctx.send(f"❌ **{member.display_name}** não tem `{bet}` de aura para aceitar este duelo!")
            return

        view = DueloChallengeView(ctx, member, bet, timeout=60)
        msg = await ctx.send(
            f"⚔️ **{ctx.author.display_name}** DESAFIOU **{member.mention}** PARA UM DUELO!\n"
            f"💰 **APOSTA:** `{bet}` de Aura (Taxa de 5% no prêmio do vencedor)",
            view=view,
        )
        view.message = msg


async def setup(bot):
    await bot.add_cog(Duelo(bot))
