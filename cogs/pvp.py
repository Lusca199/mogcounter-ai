import discord
from discord.ext import commands
import random
import database
from utils.audio import play_mog_audio

MOG_GIFS = [
    "https://media1.tenor.com/m/X92mZk9J7Y4AAAAC/mewing-mew.gif",
    "https://media1.tenor.com/m/p977Xm8A8LgAAAAC/bye-bye-mewing.gif",
    "https://media.tenor.com/f0u9zL6P8xAAAAAi/bye-bye-look-maxing.gif",
    "https://media.tenor.com/fshX54PZl-QAAAAi/bye-bye.gif"
]

class PvP(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def mog(self, ctx, member: discord.Member = None):
        try:
            if member and member.id == self.bot.user.id:
                if random.random() < 0.57:
                    await play_mog_audio(ctx, ctx.author.id, audio_file='jjj-laugh.mp3', bot=self.bot)
                else:
                    await ctx.message.add_reaction("🤫")
                return

            if member is None or member.id == ctx.author.id:
                await ctx.send("❌ Marque outra pessoa para obliterar!")
                return

            frases = ["obliterou", "churrascou", "deletou", "amassou", "moggou"]
            acao = random.choice(frases)
            novo_atacante, novo_alvo, roubo = await database.process_mog(
                ctx.author.id, ctx.author.display_name, 
                member.id, member.display_name
            )

            consec = database.track_consecutive(member.id)

            extra_emoji = ""
            if any(name in member.display_name.lower() for name in ["xansex", "xandex"]):
                emoji = discord.utils.get(ctx.guild.emojis, name=random.choice(["xansex", "xansex2", "xansex3"]))
                if emoji: extra_emoji = f" {emoji}"

            if roubo < 0:
                embed = discord.Embed(
                    title="💀 REVERSAL PATÉTICO!",
                    description=f"**{ctx.author.display_name}** tentou moggar alguém mais rico e se fodeu!\n📉 **{ctx.author.display_name}** perdeu `{abs(roubo)}` de aura. (Restante: `{novo_atacante}`)\n📈 **{member.display_name}** ficou mais rico ainda: `{novo_alvo}`",
                    color=0xff0000
                )
                embed.set_thumbnail(url=random.choice(MOG_GIFS))
                await ctx.send(embed=embed)
                return

            embed = discord.Embed(
                title="🤫 MOGGED!",
                description=f"**{ctx.author.display_name}** {acao} a aura de **{member.display_name}**!\n📉 Aura Alvo: `{novo_alvo}`{extra_emoji}\n📈 Aura Farmada: `+{roubo}`",
                color=0x2b2d31
            )
            embed.set_thumbnail(url=random.choice(MOG_GIFS))
            await ctx.send(embed=embed)

            is_chronno = "chronno7" in member.name.lower() or "chronno" in member.display_name.lower()
            is_lusca = "lusca991" in member.name.lower() or "lusca" in member.display_name.lower()
            is_anggelo = "anggelo088" in member.name.lower() or "anggelo" in member.display_name.lower()

            if is_chronno and consec >= 3:
                await ctx.send("it's taco time croninhos")
                await play_mog_audio(ctx, member.id, audio_file='raining-tacos.mp3', bot=self.bot)
            elif is_anggelo and consec >= 3:
                gacha_images = ["gacha-1.jpg", "gacha-2.jpg", "gacha-3.jpg"]
                img_choice = random.choice(gacha_images)
                path = f"assets/images/{img_choice}"
                
                dialogos = [
                    "Como ousa moggar o main Garen?",
                    "Demacia testemunha sua audácia, e ela não é bem-vinda!",
                    "Você acha que pode silenciar a justiça? Tente novamente!",
                    "Girar é a minha arte, ser moggado é a sua falha!"
                ]
                
                await ctx.send(
                    content=f"🚨 **{member.display_name} INVOCA O PODER DE DEMACIA!**\n*{random.choice(dialogos)}*",
                    file=discord.File(path)
                )
                
                # Tentativa de Massacre Sonoro (Independente do sucesso, o visual já foi enviado)
                await play_mog_audio(ctx, member.id, audio_file='beta-sound-1.mp3', bot=self.bot)
            elif is_lusca and random.random() < 0.20:
                await ctx.send(f"🚨 Você não deveria ter mexido com o Ω...")
                await play_mog_audio(ctx, ctx.author.id, audio_file='rick-roll.mp3', bot=self.bot)
            elif consec >= 4:
                await ctx.send(f"🚨 **MASSACRE!** {member.mention} está sendo totalmente churrascado!")
                sounds = ['beta-sound-1.mp3', 'beta-sound-2.mp3', 'beta-sound-3.mp3', 'robocop.mp3']
                await play_mog_audio(ctx, member.id, audio_file=random.choice(sounds), bot=self.bot)

        except Exception as e:
            await ctx.send(f"⚠️ Erro ao moggar: Algo deu errado.")
            print(f"❌ Erro Mog: {e}")

async def setup(bot):
    await bot.add_cog(PvP(bot))
