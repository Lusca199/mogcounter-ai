import asyncio
import discord
from discord.ext import commands

import database

TACTICAL_MOVES = {
    "ataque": ("⚔️ Ataque", "🎭 Finta"),
    "finta": ("🎭 Finta", "🛡️ Guarda"),
    "guarda": ("🛡️ Guarda", "⚔️ Ataque"),
}
# chave vence valor
BEATS = {
    "ataque": "finta",
    "finta": "guarda",
    "guarda": "ataque",
}


def _build_duel_result_embed(
    attacker: discord.Member,
    target: discord.Member,
    bet_amount: int,
    result: dict,
    mode_label: str,
    history: list[str] | None = None,
) -> discord.Embed:
    winner_is_atk = result["winner_id"] == str(attacker.id)
    winner_name = attacker.display_name if winner_is_atk else target.display_name

    lines = [
        f"Modo: **{mode_label}**",
        "",
        f"👑 **VENCEDOR:** `{winner_name}`",
        f"💰 **PRÊMIO LÍQUIDO:** `+{result['net_gain']}` Aura (Taxa queimada: `{result['tax']}`)",
        "",
        f"💠 **{attacker.display_name}**: `{result['attacker_aura']}` Aura",
        f"💠 **{target.display_name}**: `{result['target_aura']}` Aura",
    ]
    if history:
        lines.append("")
        lines.append("**Resumo das Rodadas:**")
        lines.extend(history)

    embed = discord.Embed(
        title="⚔️ RESULTADO DO DUELO!",
        description="\n".join(lines),
        color=0xFFD700,
    )
    embed.set_footer(text="A sorte favorece os determinados.")
    return embed


class TacticalDuelView(discord.ui.View):
    def __init__(
        self,
        attacker: discord.Member,
        target: discord.Member,
        bet_amount: int,
        message: discord.Message | None = None,
        timeout: float = 60,
    ):
        super().__init__(timeout=timeout)
        self.attacker = attacker
        self.target = target
        self.bet_amount = bet_amount
        self.message = message
        self.round_num = 1
        self.scores = {attacker.id: 0, target.id: 0}
        self.choices: dict[int, str] = {}
        self.history: list[str] = []
        self.resolved = False
        self._lock = asyncio.Lock()

    def build_embed(self, last_round_note: str | None = None) -> discord.Embed:
        atk_ready = "✅ Pronto" if self.attacker.id in self.choices else "⏳ Escolhendo..."
        tgt_ready = "✅ Pronto" if self.target.id in self.choices else "⏳ Escolhendo..."

        lines = [
            f"💰 **Aposta:** `{self.bet_amount}` Aura (MD3 — primeiro a **2 vitórias**)",
            f"📊 **Placar:** `{self.attacker.display_name}` **{self.scores[self.attacker.id]}** × **{self.scores[self.target.id]}** `{self.target.display_name}`",
            "",
            f"• **{self.attacker.display_name}:** {atk_ready}",
            f"• **{self.target.display_name}:** {tgt_ready}",
            "",
            "*Regras: ⚔️ Ataque vence 🎭 Finta • 🎭 Finta vence 🛡️ Guarda • 🛡️ Guarda vence ⚔️ Ataque*",
        ]
        if last_round_note:
            lines.insert(0, f"📌 {last_round_note}\n")

        embed = discord.Embed(
            title=f"🧠 DUELO TÁTICO — RODADA {self.round_num}",
            description="\n".join(lines),
            color=0x3B82F6,
        )
        embed.set_footer(text="Escolha secretamente abaixo (60s por rodada).")
        return embed

    async def _handle_pick(self, interaction: discord.Interaction, move: str) -> None:
        uid = interaction.user.id
        if uid not in (self.attacker.id, self.target.id):
            await interaction.response.send_message(
                "❌ Apenas os dois duelistas podem jogar neste duelo tático!",
                ephemeral=True,
            )
            return

        async with self._lock:
            if self.resolved:
                await interaction.response.send_message(
                    "⚠️ Este duelo já foi encerrado.", ephemeral=True
                )
                return

            if uid in self.choices:
                current_label = TACTICAL_MOVES[self.choices[uid]][0]
                await interaction.response.send_message(
                    f"⏳ Você já travou **{current_label}** na Rodada {self.round_num}. Aguarde o oponente!",
                    ephemeral=True,
                )
                return

            self.choices[uid] = move
            move_label = TACTICAL_MOVES[move][0]
            current_round = self.round_num

            await interaction.response.send_message(
                f"🔒 Jogada secreta confirmada para a Rodada {current_round}: **{move_label}**!",
                ephemeral=True,
            )

            target_msg = self.message or interaction.message

            # Aguarda o outro jogador
            if len(self.choices) < 2:
                if target_msg is not None:
                    try:
                        await target_msg.edit(embed=self.build_embed(), view=self)
                    except discord.HTTPException:
                        pass
                return

            # Ambos escolheram: resolve a rodada
            atk_move = self.choices[self.attacker.id]
            tgt_move = self.choices[self.target.id]
            atk_label = TACTICAL_MOVES[atk_move][0]
            tgt_label = TACTICAL_MOVES[tgt_move][0]

            if atk_move == tgt_move:
                round_note = (
                    f"Rodada {current_round}: Empate! Ambos escolheram {atk_label}."
                )
                self.history.append(f"• R{current_round}: {atk_label} × {tgt_label} → Empate")
            elif BEATS[atk_move] == tgt_move:
                self.scores[self.attacker.id] += 1
                round_note = (
                    f"Rodada {current_round}: **{self.attacker.display_name}** venceu "
                    f"({atk_label} > {tgt_label})!"
                )
                self.history.append(
                    f"• R{current_round}: {atk_label} × {tgt_label} → **{self.attacker.display_name}**"
                )
            else:
                self.scores[self.target.id] += 1
                round_note = (
                    f"Rodada {current_round}: **{self.target.display_name}** venceu "
                    f"({tgt_label} > {atk_label})!"
                )
                self.history.append(
                    f"• R{current_round}: {atk_label} × {tgt_label} → **{self.target.display_name}**"
                )

            winner_id = None
            if self.scores[self.attacker.id] >= 2:
                winner_id = self.attacker.id
            elif self.scores[self.target.id] >= 2:
                winner_id = self.target.id

            if winner_id is not None:
                self.resolved = True
                self.stop()

                res = await database.process_duel(
                    self.attacker.id,
                    self.attacker.display_name,
                    self.target.id,
                    self.target.display_name,
                    self.bet_amount,
                    winner_id_override=winner_id,
                )

                if target_msg is not None:
                    try:
                        if res.get("status") == "insufficient":
                            await target_msg.edit(
                                content="❌ Um dos duelistas ficou sem saldo suficiente durante o duelo! Duelo cancelado.",
                                embed=None,
                                view=None,
                            )
                        elif res.get("status") != "ok":
                            await target_msg.edit(
                                content="⚠️ Não foi possível finalizar o duelo no banco de dados.",
                                embed=None,
                                view=None,
                            )
                        else:
                            final_embed = _build_duel_result_embed(
                                self.attacker,
                                self.target,
                                self.bet_amount,
                                res,
                                mode_label="Duelo Tático (MD3)",
                                history=self.history,
                            )
                            await target_msg.edit(content=None, embed=final_embed, view=None)
                    except discord.HTTPException:
                        pass
                return

            # Próxima rodada
            self.choices.clear()
            self.round_num += 1
            if target_msg is not None:
                try:
                    await target_msg.edit(
                        embed=self.build_embed(last_round_note=round_note),
                        view=self,
                    )
                except discord.HTTPException:
                    pass

    @discord.ui.button(label="Ataque", emoji="⚔️", style=discord.ButtonStyle.danger)
    async def pick_ataque(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_pick(interaction, "ataque")

    @discord.ui.button(label="Finta", emoji="🎭", style=discord.ButtonStyle.primary)
    async def pick_finta(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_pick(interaction, "finta")

    @discord.ui.button(label="Guarda", emoji="🛡️", style=discord.ButtonStyle.secondary)
    async def pick_guarda(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle_pick(interaction, "guarda")

    async def on_timeout(self) -> None:
        if self.resolved:
            return
        self.resolved = True
        if self.message is not None:
            try:
                await self.message.edit(
                    content="⌛ Duelo Tático cancelado por inatividade (60s). Nenhuma aura foi perdida.",
                    embed=None,
                    view=None,
                )
            except discord.HTTPException:
                pass


class DueloChallengeView(discord.ui.View):
    def __init__(self, ctx, target: discord.Member, bet_amount: int, timeout: float = 60):
        super().__init__(timeout=timeout)
        self.ctx = ctx
        self.target = target
        self.bet_amount = bet_amount
        self.message: discord.Message | None = None
        self.resolved = False
        self._lock = asyncio.Lock()

    @discord.ui.button(label="Duelo Rápido (50/50)", emoji="⚡", style=discord.ButtonStyle.success)
    async def quick_duel(self, interaction: discord.Interaction, button: discord.ui.Button):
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
            winner_id_override=None,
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

        embed = _build_duel_result_embed(
            self.ctx.author,
            self.target,
            self.bet_amount,
            res,
            mode_label="Duelo Rápido (50/50)",
        )
        await interaction.response.edit_message(content=None, embed=embed, view=None)

    @discord.ui.button(label="Duelo Tático (MD3)", emoji="🧠", style=discord.ButtonStyle.primary)
    async def tactical_duel(self, interaction: discord.Interaction, button: discord.ui.Button):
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

        target_msg = self.message or interaction.message
        tactical_view = TacticalDuelView(
            self.ctx.author,
            self.target,
            self.bet_amount,
            message=target_msg,
            timeout=60,
        )
        await interaction.response.edit_message(
            content=None,
            embed=tactical_view.build_embed(),
            view=tactical_view,
        )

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
        """Inicia um duelo de aura (Rápido 50/50 ou Tático MD3) contra outro usuário."""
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
            f"💰 **APOSTA:** `{bet}` de Aura (Taxa de 5% no prêmio do vencedor)\n"
            f"⚠️ *Escolha abaixo entre **Duelo Rápido (50/50)** ou **Duelo Tático (MD3)**!*",
            view=view,
        )
        view.message = msg


async def setup(bot):
    await bot.add_cog(Duelo(bot))
