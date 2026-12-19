import random
import discord
from discord.ext import commands

import database
from utils.audio import play_mog_audio
from utils.tiers import get_aura_tier

MOG_GIFS = [
    "https://media1.tenor.com/m/X92mZk9J7Y4AAAAC/mewing-mew.gif",
    "https://media1.tenor.com/m/p977Xm8A8LgAAAAC/bye-bye-mewing.gif",
    "https://media.tenor.com/f0u9zL6P8xAAAAAi/bye-bye-look-maxing.gif",
    "https://media.tenor.com/fshX54PZl-QAAAAi/bye-bye.gif",
]


class PvP(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.cooldown(1, 15, commands.BucketType.user)
    async def mog(self, ctx, member: discord.Member = None):
        """Executa um ataque de aura (!mog) contra outro usuário."""
        try:
            if member and member.id == self.bot.user.id:
                if random.random() < 0.57:
                    await play_mog_audio(ctx, ctx.author.id, audio_file="jjj-laugh.mp3", bot=self.bot)
                else:
                    await ctx.message.add_reaction("🤫")
                return

            if member is None or member.id == ctx.author.id:
                await ctx.send("❌ Marque outra pessoa para obliterar!")
                return

            result = await database.process_mog(
                ctx.author.id,
                ctx.author.display_name,
                member.id,
                member.display_name,
            )
            outcome = result.get("outcome", "error")

            if outcome == "error":
                await ctx.send("⚠️ Não foi possível processar o mog no momento.")
                return

            if outcome == "shielded":
                embed = discord.Embed(
                    title="🛡️ ESCUDO DE AURA!",
                    description=(
                        f"O **Escudo de Aura** de **{member.display_name}** bloqueou o ataque de "
                        f"**{ctx.author.display_name}** e se estilhaçou!\n\n"
                        f"💠 **{ctx.author.display_name}**: `{result['attacker_aura']}` Aura\n"
                        f"💠 **{member.display_name}**: `{result['target_aura']}` Aura"
                    ),
                    color=0x38BDF8,
                )
                await ctx.send(embed=embed)
                return

            if outcome == "reversal":
                embed = discord.Embed(
                    title="💀 REVERSAL PATÉTICO!",
                    description=(
                        f"**{ctx.author.display_name}** tentou moggar alguém mais forte e tomou um **Reversal**!\n"
                        f"📉 **{ctx.author.display_name}**: `{abs(result['delta'])}` perdida (Aura: `{result['attacker_aura']}`)\n"
                        f"📈 **{member.display_name}**: `{result['target_aura']}` Aura"
                    ),
                    color=0xFF0000,
                )
                embed.set_thumbnail(url=random.choice(MOG_GIFS))
                await ctx.send(embed=embed)
                return

            # outcome in ("mog", "crit")
            consec = database.track_consecutive(member.id)
            frases = ["obliterou", "churrascou", "deletou", "amassou", "moggou"]
            acao = random.choice(frases)

            extra_emoji = ""
            if ctx.guild and any(name in member.display_name.lower() for name in ("xansex", "xandex")):
                emoji = discord.utils.get(
                    ctx.guild.emojis, name=random.choice(["xansex", "xansex2", "xansex3"])
                )
                if emoji:
                    extra_emoji = f" {emoji}"

            is_crit = outcome == "crit"
            title = "⚡ MOG CRÍTICO! (2x)" if is_crit else "🤫 MOGGED!"
            color = 0xF59E0B if is_crit else 0x2B2D31

            lines = [
                f"**{ctx.author.display_name}** {acao} a aura de **{member.display_name}**!",
                f"📉 Aura Alvo: `{result['target_aura']}`{extra_emoji}",
                f"📈 Aura Farmada: `+{result['delta']}` (Sua Aura: `{result['attacker_aura']}`)",
            ]
            if result.get("used_crit_charm"):
                lines.append("🔮 **Amuleto Crítico** ativado (Reversal anulado, +25% chance de crítico)")
            if result.get("bounty_claimed", 0) > 0:
                lines.append(f"🎯 **Bounty Coletado:** `+{result['bounty_claimed']}` de Aura extra!")
            if result.get("attacker_streak", 0) >= 3:
                lines.append(f"🔥 **Win Streak:** `{result['attacker_streak']}` vitórias seguidas!")

            embed = discord.Embed(
                title=title,
                description="\n".join(lines),
                color=color,
            )
            embed.set_thumbnail(url=random.choice(MOG_GIFS))
            await ctx.send(embed=embed)

            # Easter eggs e massacre em sequência
            is_chronno = "chronno7" in member.name.lower() or "chronno" in member.display_name.lower()
            is_lusca = "lusca991" in member.name.lower() or "lusca" in member.display_name.lower()
            is_anggelo = "anggelo088" in member.name.lower() or "anggelo" in member.display_name.lower()

            if is_chronno and consec >= 3:
                await ctx.send("it's taco time croninhos")
                await play_mog_audio(ctx, member.id, audio_file="raining-tacos.mp3", bot=self.bot)
            elif is_anggelo and consec >= 3:
                img_choice = random.choice(["gacha-1.jpg", "gacha-2.jpg", "gacha-3.jpg"])
                path = f"assets/images/{img_choice}"
                dialogos = [
                    "Como ousa moggar o main Garen?",
                    "Demacia testemunha sua audácia, e ela não é bem-vinda!",
                    "Você acha que pode silenciar a justiça? Tente novamente!",
                    "Girar é a minha arte, ser moggado é a sua falha!",
                ]
                await ctx.send(
                    content=f"🚨 **{member.display_name} INVOCA O PODER DE DEMACIA!**\n*{random.choice(dialogos)}*",
                    file=discord.File(path),
                )
                await play_mog_audio(ctx, member.id, audio_file="beta-sound-1.mp3", bot=self.bot)
            elif is_lusca and random.random() < 0.20:
                await ctx.send("🚨 Você não deveria ter mexido com o Ω...")
                await play_mog_audio(ctx, ctx.author.id, audio_file="rick-roll.mp3", bot=self.bot)
            elif consec >= 4:
                await ctx.send(f"🚨 **MASSACRE!** {member.mention} está sendo totalmente churrascado!")
                sounds = ["beta-sound-1.mp3", "beta-sound-2.mp3", "beta-sound-3.mp3", "robocop.mp3"]
                await play_mog_audio(ctx, member.id, audio_file=random.choice(sounds), bot=self.bot)

        except Exception as e:
            await ctx.send("⚠️ Erro ao moggar: Algo deu errado.")
            print(f"❌ Erro Mog: {e}")

    @commands.command()
    async def bounty(self, ctx, member: discord.Member, amount: int):
        """Coloca uma recompensa (mín. 5 aura) pela cabeça de outro jogador."""
        if member.bot:
            await ctx.send("❌ Você não pode colocar um bounty na cabeça de um bot!")
            return
        if member.id == ctx.author.id:
            await ctx.send("❌ Você não pode colocar um bounty em si mesmo!")
            return
        if amount < 5:
            await ctx.send("❌ O valor mínimo para um bounty é **5** de Aura!")
            return

        res = await database.place_bounty(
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
                    f"❌ Saldo insuficiente! Você tem apenas `{res['placer_aura']}` de Aura."
                )
            elif reason in ("min_amount", "min_bounty"):
                await ctx.send("❌ O valor mínimo para um bounty é **5** de Aura!")
            elif reason == "self_bounty":
                await ctx.send("❌ Você não pode colocar um bounty em si mesmo!")
            else:
                await ctx.send("⚠️ Não foi possível registrar o bounty no momento.")
            return

        embed = discord.Embed(
            title="🎯 RECOMPENSA ATIVA!",
            description=(
                f"**{ctx.author.display_name}** colocou um prêmio de `{amount}` Aura pela cabeça de **{member.display_name}**!\n\n"
                f"💰 **Bounty Total no Alvo:** `{res['target_bounty']}` Aura\n"
                f"📉 **Sua Aura Restante:** `{res['placer_aura']}` Aura"
            ),
            color=0xDC2626,
        )
        embed.set_footer(text="Quem moggar o alvo primeiro coleta o bounty integralmente!")
        await ctx.send(embed=embed)

    @commands.command(aliases=["recompensas", "procurados"])
    async def bounties(self, ctx):
        """Lista as recompensas ativas no servidor."""
        active = await database.get_active_bounties(limit=10)
        if not active:
            await ctx.send(
                "🎯 Nenhuma recompensa ativa no momento. Use `!bounty @usuario <valor>` para caçar alguém!"
            )
            return

        lines = []
        for idx, entry in enumerate(active, start=1):
            tier = get_aura_tier(entry["aura"])
            lines.append(
                f"**{idx}. {entry['user_name']}** ({tier['name']}) — "
                f"🎯 `{entry['bounty']}` Aura | ✨ Aura: `{entry['aura']}`"
            )

        embed = discord.Embed(
            title="🎯 Mural de Procurados (Bounties Ativos)",
            description="\n".join(lines),
            color=0xDC2626,
        )
        embed.set_footer(text="Use !mog @usuario para reivindicar a recompensa!")
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(PvP(bot))
