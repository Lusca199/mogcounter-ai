import random
import re
import traceback
import discord
from discord.ext import commands

import config
import database


class Eventos(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.rollem_ids = config.ROLLEM_IDS

    @commands.Cog.listener()
    async def on_ready(self):
        try:
            await database.init_db()
            if not discord.opus.is_loaded():
                print("⚠️ Opus não carregado. Voz pode não funcionar em alguns sistemas.")
        except Exception as e:
            print(f"⚠️ Erro ao iniciar: {e}")
        print(f"✅ {self.bot.user.name} ONLINE (Sensores de Perseguição Prontos)")

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.CommandOnCooldown):
            await ctx.send(
                f"⏳ Calma aí! Comando em cooldown. Tente novamente em **{error.retry_after:.1f}s**."
            )
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(
                f"❌ Argumento obrigatório ausente: `{error.param.name}`. Use `!ajuda` para ver como utilizar este comando."
            )
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send(
                "❌ Usuário não encontrado no servidor. Marque um membro válido com `@usuario`."
            )
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send(
                "❌ Argumento inválido. Verifique os valores informados e tente novamente."
            )
            return

        cmd_name = ctx.command.qualified_name if ctx.command else "desconhecido"
        print(f"❌ Erro inesperado no comando !{cmd_name}:")
        traceback.print_exception(type(error), error, error.__traceback__)
        try:
            await ctx.send("⚠️ Ocorreu um erro inesperado ao executar esse comando.")
        except discord.HTTPException:
            pass

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.id == self.bot.user.id:
            return

        if (
            any(name in message.author.display_name.lower() for name in ["xansex", "xandex"])
            and message.content.startswith("!mog")
        ):
            if random.random() < 0.05:
                await message.add_reaction("🤫")
                if message.guild:
                    emoji_name = random.choice(["xansex", "xansex2", "xansex3"])
                    emoji = discord.utils.get(message.guild.emojis, name=emoji_name)
                    if emoji:
                        await message.add_reaction(emoji)
                return

        full_text = message.content or ""
        for embed in message.embeds:
            full_text += f" {embed.title or ''} {embed.description or ''}"
            if embed.fields:
                for field in embed.fields:
                    full_text += f" {field.name} {field.value}"

        if message.components:
            for action_row in message.components:
                for component in action_row.children:
                    if hasattr(component, "label") and component.label:
                        label = str(component.label).strip()
                        full_text += f" {label}"

        is_rollem_by_name = "rollem" in (message.author.name or "").lower()
        is_rollem_by_id = message.author.id in self.rollem_ids
        has_rollem_symbols = any(arrow in full_text for arrow in ["←", "→", "⟵", "⟶"])

        if is_rollem_by_name or is_rollem_by_id or has_rollem_symbols:
            is_rollem = True
            print(f"🔍 [DEBUG ROLLEM] Detectado! Autor: {message.author.name} (ID: {message.author.id})")
        else:
            is_rollem = False

        if is_rollem:
            clean_content = re.sub(r"<@!?\d+>", "", full_text)
            clean_content = re.sub(r"[*_~|`]", "", clean_content)

            regex_pattern = r"(?P<result>-?\d+)\s*[\u2190\u2192\u27F5\u27F6].*?(?P<qty>\d*)d(?P<max>\d+)"
            match_roll = re.search(regex_pattern, clean_content, re.IGNORECASE)

            if match_roll:
                final_result = int(match_roll.group("result"))
                qty_str = match_roll.group("qty")
                qty = int(qty_str) if qty_str else 1
                base_max = int(match_roll.group("max"))
                true_max = qty * base_max

                print(f"🎯 [AZAR CHECK] Resultado: {final_result} | Max True: {true_max}")

                target = None

                if message.interaction_metadata:
                    target = message.interaction_metadata.user

                if not target and message.reference:
                    try:
                        if hasattr(message.reference, "resolved") and isinstance(
                            message.reference.resolved, discord.Message
                        ):
                            target = message.reference.resolved.author
                        else:
                            ref_msg = await message.channel.fetch_message(
                                message.reference.message_id
                            )
                            target = ref_msg.author
                    except Exception as e:
                        print(f"⚠️ Erro ao buscar referência: {e}")

                if (not target or target.bot) and message.mentions:
                    target = message.mentions[0]

                if not target or target.bot:
                    async for msg in message.channel.history(limit=5):
                        if not msg.author.bot and any(
                            x in msg.content.lower() for x in ["!r", "roll", "d"]
                        ):
                            target = msg.author
                            break

                if target and not target.bot:
                    if final_result < (true_max / 2):
                        print(f"🎯 [PUNIÇÃO] {target.display_name} tirou {final_result}/{true_max}")
                        aura = await database.add_mog(
                            target.id, target.display_name, reason="rollem_bad"
                        )

                        embed = discord.Embed(
                            title="🎲 AZAR DETECTADO!",
                            description=(
                                f"O destino esfarelou a aura de **{target.display_name}**!\n"
                                f"📉 Resultado Beta: `{final_result}/{true_max}`\n"
                                f"🤫 Aura Atual: `{aura}`"
                            ),
                            color=0xE74C3C,
                        )
                        embed.set_footer(text="Mogged por falta de sorte (Rollem App Detection).")
                        await message.channel.send(embed=embed)
                    elif final_result > (true_max * 0.75):
                        print(f"🍀 [SORTE CHECK] {target.display_name} tirou {final_result}/{true_max}")
                        sucesso, nova_aura, restantes = await database.process_daily_farm(
                            target.id, target.display_name
                        )
                        if sucesso:
                            embed = discord.Embed(
                                title="🍀 SORTE ABSOLUTA!",
                                description=(
                                    f"**{target.display_name}** foi abençoado pelos deuses do RNG!\n"
                                    f"📈 Resultado Sigma: `{final_result}/{true_max}`\n"
                                    f"✨ Ganhou `+1` de Aura! (Aura Atual: `{nova_aura}`)"
                                ),
                                color=0xF1C40F,
                            )
                            embed.set_footer(text=f"Farms diários restantes: {restantes}/2")
                            await message.channel.send(embed=embed)

        elif message.author.bot:
            print(
                f"🤖 [BOT DESCONHECIDO] Nome: {message.author.name} | ID: {message.author.id} | "
                f"Msg: {message.content[:30] if message.content else 'Embed/Botão'}"
            )


async def setup(bot):
    await bot.add_cog(Eventos(bot))
