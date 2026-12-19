import discord
from discord.ext import commands

import database


class Economia(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def cassino(self, ctx, amount: str = None):
        """Aposta aura no cassino (50% base, 60% com Moeda Viciada, chance de Jackpot 2.5x)."""
        if not amount:
            await ctx.send(
                "🎰 Você precisa informar quanto de aura quer apostar! Ex.: `!cassino 10` ou `!cassino all`"
            )
            return

        stats = await database.get_user_stats(ctx.author.id)
        current_aura = stats["aura"] if stats else 0

        if amount.lower() in ("all", "tudo"):
            bet_amount = current_aura
        else:
            try:
                bet_amount = int(amount)
            except ValueError:
                await ctx.send("❌ Valor inválido. Use um número inteiro positivo ou `all`/`tudo`.")
                return

        if bet_amount <= 0:
            await ctx.send("❌ Você precisa apostar um valor positivo de aura!")
            return

        if current_aura < bet_amount:
            await ctx.send(
                f"❌ **Saldo Insuficiente:** Você tem apenas `{current_aura}` de aura."
            )
            return

        res = await database.process_cassino(
            ctx.author.id, ctx.author.display_name, bet_amount
        )
        status = res.get("status", "error")
        new_aura = res.get("new_aura", current_aura)
        delta = res.get("delta", 0)
        used_coin = bool(res.get("used_lucky_coin"))

        coin_note = "\n🪙 **Moeda Viciada** ativada (chance de vitória aumentada para 60%)!" if used_coin else ""

        if status == "jackpot":
            embed = discord.Embed(
                title="🎰💎 JACKPOT 2.5x NO CASSINO!",
                description=(
                    f"**{ctx.author.display_name}** apostou `{bet_amount}` de aura e acertou o **JACKPOT**!\n"
                    f"💰 Lucro: `+{delta}` Aura\n"
                    f"📈 Nova Aura: `{new_aura}`{coin_note}"
                ),
                color=0xF59E0B,
            )
            await ctx.send(embed=embed)
        elif status == "win":
            embed = discord.Embed(
                title="🎰 CASSINO DA AURA: VITÓRIA!",
                description=(
                    f"**{ctx.author.display_name}** apostou `{bet_amount}` de aura e **GANHOU**!\n"
                    f"💰 Lucro: `+{delta}` Aura\n"
                    f"📈 Nova Aura: `{new_aura}`{coin_note}"
                ),
                color=0x2ECC71,
            )
            await ctx.send(embed=embed)
        elif status == "loss":
            embed = discord.Embed(
                title="🎰 CASSINO DA AURA: DERROTA!",
                description=(
                    f"**{ctx.author.display_name}** apostou `{bet_amount}` de aura e **PERDEU TUDO**!\n"
                    f"📉 Variação: `{delta}` Aura\n"
                    f"💠 Nova Aura: `{new_aura}`{coin_note}"
                ),
                color=0xE74C3C,
            )
            await ctx.send(embed=embed)
        elif status == "insufficient":
            await ctx.send(
                f"❌ **Saldo Insuficiente:** Você tem apenas `{new_aura}` de aura."
            )
        else:
            await ctx.send("⚠️ Erro ao processar a aposta no banco de dados.")

    @commands.command()
    async def daily(self, ctx):
        """Resgata sua recompensa diária de aura (cresce com sequência até 8/dia)."""
        res = await database.claim_daily(ctx.author.id, ctx.author.display_name)
        if not res.get("claimed"):
            embed = discord.Embed(
                title="⏳ Daily já resgatado hoje!",
                description=(
                    f"**{ctx.author.display_name}**, você já coletou seu daily hoje.\n"
                    f"🔥 **Sequência Atual:** `{res.get('streak', 0)}` dia(s)\n"
                    f"✨ **Aura Atual:** `{res.get('new_aura', 0)}`"
                ),
                color=0x64748B,
            )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title="🎁 RECOMPENSA DIÁRIA RESGATADA!",
            description=(
                f"**{ctx.author.display_name}** coletou `+{res['reward']}` de Aura!\n"
                f"🔥 **Sequência Diária:** `{res['streak']}` dia(s)\n"
                f"✨ **Nova Aura:** `{res['new_aura']}`"
            ),
            color=0x22C55E,
        )
        embed.set_footer(text="Volte amanhã para manter sua sequência (máx. 8 Aura/dia a partir do dia 6).")
        await ctx.send(embed=embed)

    @commands.command(aliases=["transferir"])
    async def doar(self, ctx, member: discord.Member, amount: int):
        """Transfere aura para outro usuário (taxa de 5% em valores >= 20)."""
        if member.bot:
            await ctx.send("❌ Você não pode doar aura para bots!")
            return
        if member.id == ctx.author.id:
            await ctx.send("❌ Você não pode doar aura para si mesmo!")
            return
        if amount <= 0:
            await ctx.send("❌ O valor da doação deve ser positivo!")
            return

        res = await database.transfer_aura(
            ctx.author.id,
            ctx.author.display_name,
            member.id,
            member.display_name,
            amount,
        )
        if not res.get("ok"):
            reason = res.get("reason")
            if reason == "insufficient":
                await ctx.send(
                    f"❌ Saldo insuficiente! Você tem apenas `{res['sender_aura']}` de aura."
                )
            elif reason == "self_transfer":
                await ctx.send("❌ Você não pode doar aura para si mesmo!")
            elif reason == "invalid_amount":
                await ctx.send("❌ Informe um valor positivo para doar!")
            else:
                await ctx.send("⚠️ Não foi possível concluir a transferência no momento.")
            return

        tax = res["tax"]
        tax_line = f"\n🔥 **Taxa de Transferência (5%):** `{tax}` Aura" if tax > 0 else ""

        embed = discord.Embed(
            title="💸 TRANSFERÊNCIA DE AURA!",
            description=(
                f"**{ctx.author.display_name}** transferiu `{res['net_amount']}` de Aura líquidos para **{member.display_name}**!"
                f"{tax_line}\n\n"
                f"💠 **{ctx.author.display_name}:** `{res['sender_aura']}` Aura\n"
                f"💠 **{member.display_name}:** `{res['receiver_aura']}` Aura"
            ),
            color=0x0EA5E9,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Economia(bot))
