import urllib.parse
import discord
from discord.ext import commands
import config
import database
from utils.image import generate_mog_card

class Info(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def att(self, ctx):
        """Exibe as últimas atualizações do sistema (Changelog v3.2)."""
        embed = discord.Embed(
            title="V3.2 - CHANGELOG",
            description="aqui estão as últimas melhorias implementadas",
            color=0x3498db
        )
        
        updates = [
            "Aposte sua aura e tente dobrar o patrimônio (50% chance) usando !cassino.",
            "(Rollem Farm)... Ganhe +1 de aura ao tirar >75% no dado (limite 2/dia).",
            "Alvos ricos agora podem 'revidar' o mog automaticamente (33% chance).",
            "Humilhações novas ao atingir 4 mogs consecutivos.",
        ]
        
        embed.add_field(name="📅 Últimas Novidades (10/04/2026)", value="\n".join(updates), inline=False)
        embed.set_footer(text="Acompanhamento in loco da evolução sistêmica.")
        await ctx.send(embed=embed)

    @commands.command()
    async def perfil(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        stats = await database.get_user_stats(target.id) 
        if not stats:
            await ctx.send(f"📉 {target.display_name} ainda tem aura intacta.")
            return
            
        url = target.avatar.url if target.avatar else target.default_avatar.url
        safe_url = urllib.parse.quote(str(url), safe='')
        dashboard_url = f"{config.DASHBOARD_URL}/card/{target.id}?avatar={safe_url}"
        
        embed = discord.Embed(
            title=f"🃏 MogCard 3D: {target.display_name}",
            description=f"Sua aura de `{stats['aura']}` foi materializada em formato físico.\nClique no botão abaixo para interagir com sua carta holográfica no navegador!",
            color=0x3498db
        )
        
        view = discord.ui.View()
        button = discord.ui.Button(label="✨ Ver Carta Holográfica 3D", url=dashboard_url, style=discord.ButtonStyle.link)
        view.add_item(button)
        
        try:
            async with ctx.typing():
                buf = await generate_mog_card(target.display_name, stats['aura'], stats['rank'], str(url))
                await ctx.send(embed=embed, file=discord.File(buf, filename="card.png"), view=view)
        except Exception as e:
            print(f"Erro ao gerar card 2D: {e}")
            await ctx.send(embed=embed, view=view)

    @commands.command()
    async def ranking(self, ctx):
        top = await database.get_leaderboard() 
        if not top:
            await ctx.send("📉 Ranking vazio.")
            return
        txt = "\n".join([f"{i+1}. **{u[0]}**: {u[1]} aura" for i, u in enumerate(top)])
        await ctx.send(embed=discord.Embed(title="🏆 Aura Leaderboard (Top Chads)", description=txt, color=0xffd700))

async def setup(bot):
    await bot.add_cog(Info(bot))
