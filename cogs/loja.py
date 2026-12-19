import datetime
import discord
from discord.ext import commands

import database
from utils.tiers import SHOP_ITEMS


def _format_remaining(shield_until: datetime.datetime) -> str:
    now = (
        datetime.datetime.now(datetime.timezone.utc)
        if shield_until.tzinfo is not None
        else datetime.datetime.now()
    )
    delta = shield_until - now
    total_seconds = max(0, int(delta.total_seconds()))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours}h {minutes:02d}m"
    if minutes > 0:
        return f"{minutes}m {seconds:02d}s"
    return f"{seconds}s"


class Loja(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(aliases=["shop"])
    async def loja(self, ctx):
        """Exibe os itens disponíveis na Loja de Aura."""
        embed = discord.Embed(
            title="🛒 Loja do MogCounter",
            description="Adquira vantagens táticas gastando sua Aura.\nUse `!comprar <chave>` para comprar.",
            color=0xF59E0B,
        )

        for key, item in SHOP_ITEMS.items():
            embed.add_field(
                name=f"{item['name']} — `{item['price']} Aura` (chave: `{key}`)",
                value=f"{item['description']}\nUso: `!comprar {key}`",
                inline=False,
            )

        embed.set_footer(text="Use !mochila para conferir seus itens e o status do seu Escudo.")
        await ctx.send(embed=embed)

    @commands.command(aliases=["buy"])
    async def comprar(self, ctx, item_key: str = None):
        """Compra um item da loja usando sua chave."""
        if not item_key:
            valid_keys = ", ".join(f"`{k}`" for k in SHOP_ITEMS.keys())
            await ctx.send(
                f"🛒 Informe a chave do item! Itens disponíveis: {valid_keys}. Veja detalhes em `!loja`."
            )
            return

        res = await database.buy_item(ctx.author.id, ctx.author.display_name, item_key)
        if not res.get("ok"):
            reason = res.get("reason")
            if reason in ("unknown_item", "invalid_item"):
                valid_keys = ", ".join(f"`{k}`" for k in SHOP_ITEMS.keys())
                await ctx.send(
                    f"❌ Item `{item_key}` não encontrado! Chaves válidas: {valid_keys}."
                )
            elif reason in ("insufficient", "insufficient_funds"):
                await ctx.send(
                    f"❌ **Saldo Insuficiente!** **{res['item_name']}** custa `{res['price']}` Aura e você tem `{res['new_aura']}`."
                )
            elif reason == "shield_already_active":
                await ctx.send(
                    "🛡️ Você já possui um **Escudo de Aura** ativo no momento!"
                )
            else:
                await ctx.send("⚠️ Não foi possível concluir a compra no momento.")
            return

        key = item_key.strip().lower()
        extra = (
            "🛡️ Seu **Escudo de Aura** foi ativado imediatamente por **2 horas** (ou 1 defesa)."
            if key == "shield"
            else f"🎒 **{res['item_name']}** foi adicionado à sua `!mochila` e será consumido automaticamente quando usado."
        )
        embed = discord.Embed(
            title="✅ COMPRA REALIZADA!",
            description=(
                f"**{ctx.author.display_name}** comprou **{res['item_name']}** por `{res['price']}` Aura!\n"
                f"{extra}\n\n"
                f"✨ **Aura Restante:** `{res['new_aura']}`"
            ),
            color=0x22C55E,
        )
        await ctx.send(embed=embed)

    @commands.command(aliases=["inv", "inventario"])
    async def mochila(self, ctx):
        """Exibe os itens consumíveis e o Escudo de Aura ativo do usuário."""
        inv = await database.get_inventory(ctx.author.id)
        items = inv.get("items", {})
        shield_active = bool(inv.get("shield_active"))
        shield_until = inv.get("shield_until")

        embed = discord.Embed(
            title=f"🎒 Mochila de {ctx.author.display_name}",
            color=0x3B82F6,
        )

        if shield_active and shield_until is not None:
            remaining = _format_remaining(shield_until)
            shield_text = f"🛡️ **Ativo** — expira em `{remaining}` (ou após bloquear 1 `!mog`)"
        else:
            shield_text = "Inativo (compre na `!loja` com `!comprar shield`)"

        embed.add_field(name="Escudo de Aura", value=shield_text, inline=False)

        owned_lines = []
        for key, qty in items.items():
            if qty <= 0:
                continue
            meta = SHOP_ITEMS.get(key)
            name = meta["name"] if meta else key
            desc = meta["description"] if meta else ""
            owned_lines.append(f"• **{name}** (`{key}`): **x{qty}**\n  _{desc}_")

        if owned_lines:
            embed.add_field(
                name="Itens Consumíveis",
                value="\n".join(owned_lines),
                inline=False,
            )
        else:
            embed.add_field(
                name="Itens Consumíveis",
                value="Nenhum item na mochila. Visite a `!loja`!",
                inline=False,
            )

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Loja(bot))
