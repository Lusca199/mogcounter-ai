"""Tiers de aura, catálogo da loja e regras puras de cálculo (MogCounter AI v4.0)."""

TIERS: list[dict] = [
    {
        "key": "sovereign",
        "name": "Sovereign",
        "title": "Divindade da Aura",
        "color_hex": "#f59e0b",
        "color_rgb": (245, 158, 11, 255),
        "flavor": "Uma divindade que distorce a realidade à sua volta.",
    },
    {
        "key": "apex",
        "name": "Apex",
        "title": "Rasga-Céus",
        "color_hex": "#ea580c",
        "color_rgb": (234, 88, 12, 255),
        "flavor": "Seu queixo rasga os céus. Presença dominante.",
    },
    {
        "key": "ascendant",
        "name": "Ascendant",
        "title": "Caçador de Aura",
        "color_hex": "#2563eb",
        "color_rgb": (37, 99, 235, 255),
        "flavor": "Guerreiro formidável em plena ascensão.",
    },
    {
        "key": "contender",
        "name": "Contender",
        "title": "Competidor",
        "color_hex": "#0d9488",
        "color_rgb": (13, 148, 136, 255),
        "flavor": "Entrou na arena e já começou a farmar.",
    },
    {
        "key": "neutral",
        "name": "Neutro",
        "title": "Espectador",
        "color_hex": "#64748b",
        "color_rgb": (100, 116, 139, 255),
        "flavor": "Neutro. Um mero espectador no tribunal.",
    },
    {
        "key": "subzero",
        "name": "Subzero",
        "title": "Abismo Beta",
        "color_hex": "#6366f1",
        "color_rgb": (99, 102, 241, 255),
        "flavor": "Aura congelada no abismo beta.",
    },
    {
        "key": "obliterated",
        "name": "Obliterated",
        "title": "Esfarelado",
        "color_hex": "#dc2626",
        "color_rgb": (220, 38, 38, 255),
        "flavor": "Atestado de óbito de aura. Completamente esfarelado.",
    },
]

_TIERS_BY_KEY: dict[str, dict] = {tier["key"]: tier for tier in TIERS}

SHOP_ITEMS: dict[str, dict] = {
    "shield": {
        "name": "Escudo de Aura",
        "price": 15,
        "description": "Bloqueia o próximo !mog contra você (dura 2h ou 1 defesa).",
    },
    "crit_charm": {
        "name": "Amuleto Crítico",
        "price": 20,
        "description": "No próximo !mog, anula Reversal e garante +25% chance extra de Crítico (2x).",
    },
    "lucky_coin": {
        "name": "Moeda Viciada",
        "price": 25,
        "description": "No próximo !cassino, aumenta sua chance de vitória de 50% para 60%.",
    },
}

CARD_FINISHES: dict[str, dict] = {
    "matte": {
        "label": "Fosco Padrão",
        "description": "Superfície escura fosca com reflexo especular neutro contido.",
    },
    "anodized": {
        "label": "Alumínio Anodizado",
        "description": "Micro-textura escovada com reflexo especular tingido pela cor do card.",
    },
    "grid": {
        "label": "Retícula Técnica",
        "description": "Malha milimetrada industrial de 1px no painel interno.",
    },
    "halftone": {
        "label": "Trama Industrial",
        "description": "Matriz de pontos revelada sob o foco de luz ao inclinar o card.",
    },
}

CARD_OPACITIES: dict[str, float] = {
    "subtle": 0.16,
    "medium": 0.28,
    "bold": 0.42,
}

CARD_OPACITY_ALIASES: dict[str, str] = {
    "subtle": "subtle",
    "sutil": "subtle",
    "baixa": "subtle",
    "16": "subtle",
    "medium": "medium",
    "medio": "medium",
    "médio": "medium",
    "media": "medium",
    "média": "medium",
    "28": "medium",
    "bold": "bold",
    "forte": "bold",
    "alta": "bold",
    "destaque": "bold",
    "42": "bold",
}

TAGLINE_MAX_LEN = 28



def get_aura_tier(aura: int) -> dict:
    """Retorna uma cópia do dicionário de tier correspondente à aura informada."""
    value = int(aura)
    if value >= 100:
        return dict(_TIERS_BY_KEY["sovereign"])
    if value >= 50:
        return dict(_TIERS_BY_KEY["apex"])
    if value >= 15:
        return dict(_TIERS_BY_KEY["ascendant"])
    if value >= 1:
        return dict(_TIERS_BY_KEY["contender"])
    if value == 0:
        return dict(_TIERS_BY_KEY["neutral"])
    if value >= -19:
        return dict(_TIERS_BY_KEY["subzero"])
    return dict(_TIERS_BY_KEY["obliterated"])


def calculate_mog_steal(attacker_aura: int, target_aura: int, crit: bool = False) -> int:
    """Calcula a aura roubada em um !mog conforme a diferença e acerto crítico."""
    diff = int(target_aura) - int(attacker_aura)
    if diff >= 10:
        base = 3
    elif diff >= 5:
        base = 2
    else:
        base = 1
    return base * 2 if crit else base


def calculate_duel_tax(bet_amount: int) -> tuple[int, int]:
    """Calcula a taxa de queima de 5% no duelo e retorna (taxa, ganho_liquido)."""
    bet = max(0, int(bet_amount))
    taxa = int(bet * 0.05)
    return taxa, bet - taxa


def calculate_transfer_tax(amount: int) -> tuple[int, int]:
    """Calcula a taxa de transferência (>= 20 aura: 5%, mín. 1) e retorna (taxa, valor_liquido)."""
    amt = max(0, int(amount))
    taxa = max(1, int(amt * 0.05)) if amt >= 20 else 0
    return taxa, amt - taxa


def calculate_daily_reward(streak: int) -> int:
    """Calcula a recompensa diária pela sequência (dia 1 = 3, ..., dia 6+ = 8)."""
    return min(8, 3 + max(0, int(streak) - 1))
