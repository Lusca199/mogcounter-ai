import discord
from discord.ext import commands
import database

class Economia(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def cassino(self, ctx, amount: str = None):
        if not amount:
            await ctx.send("🎰 **Mediação Necessária:** Você precisa informar quanto de aura quer apostar! Ex: `!cassino 10` ou `!cassino all`")
            return
            
        stats = await database.get_user_stats(ctx.author.id)
        current_aura = stats['aura'] if stats else 0
        
        if amount.lower() in ['all', 'tudo']:
            bet_amount = current_aura
        else:
            try:
                bet_amount = int(amount)
            except ValueError:
                await ctx.send("❌ **Erro de Sintaxe:** Valor inválido. Use um número ou 'all'.")
                return
                
        if bet_amount <= 0:
            await ctx.send("❌ Você não pode apostar 0 ou valores negativos na curadoria da sua aura!")
            return
            
        if current_aura < bet_amount:
            await ctx.send(f"❌ **Saldo Insuficiente:** Você tem apenas `{current_aura}` de aura. Acompanhamento in loco indica falência.")
            return
            
        win, new_aura = await database.process_cassino(ctx.author.id, ctx.author.display_name, bet_amount)
        
        if win is None:
            await ctx.send("❌ Erro ao processar a aposta no banco de dados.")
            return
            
        if win:
            embed = discord.Embed(
                title="🎰 CASSINO DA AURA: VITÓRIA!",
                description=f"**{ctx.author.display_name}** apostou `{bet_amount}` de aura e **GANHOU**!\n📈 Nova Aura: `{new_aura}`",
                color=0x2ecc71
            )
        else:
            embed = discord.Embed(
                title="🎰 CASSINO DA AURA: DERROTA!",
                description=f"**{ctx.author.display_name}** apostou `{bet_amount}` de aura e **PERDEU TUDO**!\n📉 Nova Aura: `{new_aura}`",
                color=0xe74c3c
            )
            
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Economia(bot))
