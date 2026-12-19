import discord
from discord.ext import commands
import database
import asyncio
import random

class DueloView(discord.ui.View):
    def __init__(self, ctx, target, bet_amount, timeout=60):
        super().__init__(timeout=timeout)
        self.ctx = ctx
        self.target = target
        self.bet_amount = bet_amount
        self.accepted = False

    @discord.ui.button(label="ACEITAR DUELO ⚔️", style=discord.ButtonStyle.green)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            return await interaction.response.send_message("❌ Você não é o alvo deste duelo!", ephemeral=True)
        
        self.accepted = True
        self.stop()
        
        winner_id, atk_aura, tgt_aura, ganho = await database.process_duel(
            self.ctx.author.id, self.ctx.author.display_name,
            self.target.id, self.target.display_name,
            self.bet_amount
        )

        if winner_id == "saldo_insuficiente":
            return await interaction.response.send_message(f"❌ Um dos duelistas faliu durante o processo! Duelo cancelado.", ephemeral=False)

        winner_name = self.ctx.author.display_name if winner_id == self.ctx.author.id else self.target.display_name
        
        embed = discord.Embed(
            title="⚔️ RESULTADO DO DUELO!",
            description=f"O sangue de aura correu solto!\n\n👑 **VENCEDOR:** `{winner_name}`\n💰 **PRÊMIO LÍQUIDO:** `+{ganho}` (Taxa de 5% paga ao MogCounter)\n\n📉 **{self.ctx.author.display_name}**: `{atk_aura}`\n📉 **{self.target.display_name}**: `{tgt_aura}`",
            color=0xffd700
        )
        embed.set_footer(text="A sorte favorece os determinados.")
        await interaction.response.edit_message(content=None, embed=embed, view=None)

    @discord.ui.button(label="REJEITAR (COVARDE) 🏳️", style=discord.ButtonStyle.red)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            return await interaction.response.send_message("❌ Você não pode recusar pelos outros!", ephemeral=True)
        
        self.stop()
        await interaction.response.edit_message(content=f"🏳️ **{self.target.display_name}** fugiu do duelo como um verdadeiro beta!", view=None)

class Duelo(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def duelo(self, ctx, member: discord.Member, bet: int):
        """Inicia um duelo de aura contra outro usuário."""
        if member.id == ctx.author.id:
            return await ctx.send("❌ Você não pode duelar contra si mesmo, narcisista!")
        
        if bet <= 0:
            return await ctx.send("❌ A aposta deve ser um valor positivo de aura!")

        # Validação inicial de saldo (Check in loco)
        stats_atk = await database.get_user_stats(ctx.author.id)
        stats_tgt = await database.get_user_stats(member.id)

        if not stats_atk or stats_atk['aura'] < bet:
            return await ctx.send(f"❌ Você não tem `{bet}` de aura para apostar!")
        
        if not stats_tgt or stats_tgt['aura'] < bet:
            return await ctx.send(f"❌ **{member.display_name}** é muito pobre para este duelo!")

        view = DueloView(ctx, member, bet)
        msg = await ctx.send(
            f"⚔️ **{ctx.author.display_name}** DESAFIOU **{member.mention}** PARA UM DUELO!\n💰 **APOSTA:** `{bet}` de Aura.\n⚠️ *O perdedor perderá o montante integral!*",
            view=view
        )

        await view.wait()
        if not view.accepted and not view.is_finished():
            await msg.edit(content="⌛ O duelo expirou. O alvo demorou demais para responder.", view=None)

async def setup(bot):
    await bot.add_cog(Duelo(bot))
