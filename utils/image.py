"""Gerador de MogCard 2D (PNG 360x500) usando Pillow e tiers oficiais."""

import asyncio
import io
import os
import re

try:
    import aiohttp
except ImportError:
    aiohttp = None
from PIL import Image, ImageDraw, ImageFont, ImageOps

from utils.tiers import get_aura_tier

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FONT_CANDIDATES = [
    os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/fonts-go/Go-Bold.ttf",
]
FONT_PATH = next((p for p in _FONT_CANDIDATES if os.path.exists(p)), None)

CARD_WIDTH = 360
CARD_HEIGHT = 500

# Paleta neutra fosca (técnico-industrial escura)
_BG_CANVAS = (15, 17, 21, 255)
_BG_PANEL = (21, 23, 29, 255)
_BG_GRID = (17, 19, 24, 255)
_BORDER_HAIRLINE = (46, 51, 61, 255)
_BORDER_SUBTLE = (38, 42, 51, 255)
_TEXT_PRIMARY = (238, 240, 244, 255)
_TEXT_SECONDARY = (168, 174, 187, 255)
_TEXT_MUTED = (116, 123, 137, 255)
_AMBER_SIGNAL = (238, 171, 66, 255)
_SHIELD_SIGNAL = (114, 184, 166, 255)
_DANGER_SIGNAL = (232, 108, 108, 255)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if FONT_PATH:
        try:
            return ImageFont.truetype(FONT_PATH, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _lift_rgb_for_dark_bg(rgb: tuple[int, ...], min_luma: float = 138.0) -> tuple[int, int, int, int]:
    """Eleva levemente a luminância de cores escuras para manter contraste legível no fundo escuro."""
    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if luma >= min_luma:
        return (r, g, b, 255)
    factor = min(0.55, (min_luma - luma) / max(1.0, 255.0 - luma))
    return (
        min(255, int(r + (242 - r) * factor)),
        min(255, int(g + (242 - g) * factor)),
        min(255, int(b + (242 - b) * factor)),
        255,
    )


def _extract_initials(name: str) -> str:
    tokens = [t for t in re.split(r"[\s_\-.]+", (name or "").strip()) if t]
    if not tokens:
        return "?"
    if len(tokens) == 1:
        return tokens[0][:2].upper()
    return (tokens[0][0] + tokens[1][0]).upper()


def _truncate_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> str:
    """Trunca texto por largura em pixels adicionando reticências quando necessário."""
    clean = (text or "").strip()
    if not clean:
        return "Desconhecido"
    if draw.textlength(clean, font=font) <= max_width:
        return clean
    ellipsis = "…"
    trimmed = clean
    while trimmed and draw.textlength(trimmed + ellipsis, font=font) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed.rstrip() + ellipsis) if trimmed else ellipsis


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    max_lines: int = 3,
) -> list[str]:
    """Quebra texto em linhas respeitando limites de palavras e largura em pixels."""
    words = (text or "").split()
    if not words:
        return []

    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines - 1:
                break

    used_words = sum(len(line.split()) for line in lines)
    remainder = " ".join(words[used_words:])
    if remainder:
        lines.append(_truncate_text(draw, remainder, font, max_width))

    return lines[:max_lines]


def _make_circular_avatar(avatar_bytes: bytes, size: int) -> Image.Image | None:
    """Recorta e aplica máscara circular com antialiasing (supersampling 4x)."""
    try:
        raw = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
    except Exception:
        return None

    scale = 4
    fitted = ImageOps.fit(raw, (size * scale, size * scale), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (size * scale, size * scale), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * scale - 1, size * scale - 1), fill=255)

    out = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)
    return out.resize((size, size), Image.Resampling.LANCZOS)


def _draw_monogram_circle(
    canvas: Image.Image,
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    initials: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    accent_rgba: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = box
    draw.ellipse(box, fill=(28, 31, 39, 255), outline=_BORDER_HAIRLINE, width=1)
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    bbox = draw.textbbox((0, 0), initials, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        (cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]),
        initials,
        font=font,
        fill=accent_rgba,
    )


def _draw_badge_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int],
    text_color: tuple[int, int, int, int],
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x = 8
    height = 20
    width = int(tw) + pad_x * 2
    draw.rounded_rectangle([x, y, x + width, y + height], radius=4, fill=fill, outline=outline, width=1)
    draw.text(
        (x + pad_x - bbox[0], y + (height - th) / 2 - bbox[1]),
        text,
        font=font,
        fill=text_color,
    )
    return width


def _measure_pill_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0]) + 16


def draw_card_sync(
    user_name: str,
    aura: int,
    rank,
    avatar_bytes: bytes | None,
    stats: dict | None = None,
    stats_dict: dict | None = None,
) -> io.BytesIO:
    """Renderiza o card 2D (360x500 PNG) de forma síncrona para execução em thread."""
    aura_val = int(aura)
    tier = get_aura_tier(aura_val)
    tier_rgb = tier["color_rgb"]
    accent_text = _lift_rgb_for_dark_bg(tier_rgb)
    display_name = str(user_name or "Desconhecido")
    initials = _extract_initials(display_name)
    stats_dict = stats if isinstance(stats, dict) else None

    card = Image.new("RGBA", (CARD_WIDTH, CARD_HEIGHT), _BG_CANVAS)
    draw = ImageDraw.Draw(card)

    # Moldura externa e painel interno com raios concêntricos (R_ext = R_int + padding)
    draw.rounded_rectangle(
        [2, 2, CARD_WIDTH - 3, CARD_HEIGHT - 3],
        radius=18,
        fill=_BG_CANVAS,
        outline=(*tier_rgb[:3], 210),
        width=2,
    )
    draw.rounded_rectangle(
        [12, 12, CARD_WIDTH - 13, CARD_HEIGHT - 13],
        radius=8,
        fill=_BG_PANEL,
        outline=_BORDER_HAIRLINE,
        width=1,
    )

    f_name = _load_font(15)
    f_aura = _load_font(20)
    f_tier = _load_font(9)
    f_label = _load_font(9)
    f_stat = _load_font(14)
    f_stat_sub = _load_font(9)
    f_flavor = _load_font(11)
    f_badge = _load_font(9)
    f_mono_lg = _load_font(36)
    f_mono_sm = _load_font(12)
    f_footer = _load_font(8)

    # Cabeçalho: avatar pequeno + nome + tier | aura numérica à direita
    aura_str = str(aura_val)
    aura_color = _DANGER_SIGNAL if aura_val < 0 else _TEXT_PRIMARY
    aura_w = int(draw.textlength(aura_str, font=f_aura))
    aura_caption_w = int(draw.textlength("AURA", font=f_label))
    right_edge = CARD_WIDTH - 24
    aura_block_w = max(aura_w, aura_caption_w)

    draw.text((right_edge - aura_caption_w, 25), "AURA", font=f_label, fill=_TEXT_MUTED)
    draw.text((right_edge - aura_w, 37), aura_str, font=f_aura, fill=aura_color)

    small_size = 36
    small_x, small_y = 24, 27
    small_ava = _make_circular_avatar(avatar_bytes, small_size) if avatar_bytes else None
    if small_ava is not None:
        card.paste(small_ava, (small_x, small_y), small_ava)
        draw.ellipse(
            (small_x - 1, small_y - 1, small_x + small_size, small_y + small_size),
            outline=tier_rgb,
            width=2,
        )
    else:
        _draw_monogram_circle(
            card,
            draw,
            (small_x, small_y, small_x + small_size, small_y + small_size),
            initials,
            f_mono_sm,
            accent_text,
        )

    name_x = small_x + small_size + 10
    max_name_w = max(60, (right_edge - aura_block_w) - name_x - 12)
    safe_name = _truncate_text(draw, display_name.upper(), f_name, max_name_w)
    draw.text((name_x, 26), safe_name, font=f_name, fill=_TEXT_PRIMARY)

    # Indicador discreto de tier abaixo do nome (quadrado arredondado alinhado ao dashboard)
    swatch_y = 50
    draw.rounded_rectangle((name_x, swatch_y, name_x + 7, swatch_y + 7), radius=2, fill=tier_rgb)
    tier_label = _truncate_text(draw, tier["name"].upper(), f_tier, max(40, max_name_w - 11))
    draw.text((name_x + 12, 48), tier_label, font=f_tier, fill=accent_text)

    # Linha divisória do cabeçalho
    draw.line([(24, 76), (CARD_WIDTH - 24, 76)], fill=_BORDER_HAIRLINE, width=1)

    # Avatar central emoldurado (116x116)
    big_size = 116
    big_x = (CARD_WIDTH - big_size) // 2
    big_y = 94
    draw.ellipse(
        (big_x - 6, big_y - 6, big_x + big_size + 5, big_y + big_size + 5),
        outline=_BORDER_SUBTLE,
        width=1,
    )
    big_ava = _make_circular_avatar(avatar_bytes, big_size) if avatar_bytes else None
    if big_ava is not None:
        card.paste(big_ava, (big_x, big_y), big_ava)
    else:
        _draw_monogram_circle(
            card,
            draw,
            (big_x, big_y, big_x + big_size, big_y + big_size),
            initials,
            f_mono_lg,
            accent_text,
        )
    draw.ellipse(
        (big_x - 2, big_y - 2, big_x + big_size + 1, big_y + big_size + 1),
        outline=tier_rgb,
        width=3,
    )

    # Faixa de tags abaixo do avatar: título do tier + Bounty/Escudo (quando ativos)
    bounty_val = max(0, int(stats_dict.get("bounty", 0) or 0)) if stats_dict else 0
    shield_active = bool(stats_dict.get("shield_active", False)) if stats_dict else False

    pills: list[tuple[str, tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int]]] = [
        (tier["title"].upper(), (26, 29, 36, 255), _BORDER_HAIRLINE, _TEXT_SECONDARY)
    ]
    if bounty_val > 0:
        pills.append((f"BOUNTY +{bounty_val}", (42, 33, 20, 255), (145, 102, 38, 255), _AMBER_SIGNAL))
    if shield_active:
        pills.append(("ESCUDO", (20, 36, 33, 255), (60, 118, 104, 255), _SHIELD_SIGNAL))

    pill_gap = 6
    total_pills_w = sum(_measure_pill_width(draw, p[0], f_badge) for p in pills) + pill_gap * (len(pills) - 1)
    cursor_x = (CARD_WIDTH - total_pills_w) // 2
    for label, fill, outline, tcolor in pills:
        pw = _draw_badge_pill(draw, cursor_x, 224, label, f_badge, fill, outline, tcolor)
        cursor_x += pw + pill_gap

    # Grade tabular de estatísticas (2 colunas x 3 linhas com fios de 1px)
    grid_x0, grid_y0 = 24, 256
    grid_x1, grid_y1 = CARD_WIDTH - 24, 406
    mid_x = (grid_x0 + grid_x1) // 2
    row_h = (grid_y1 - grid_y0) // 3

    draw.rounded_rectangle(
        [grid_x0, grid_y0, grid_x1, grid_y1],
        radius=6,
        fill=_BG_GRID,
        outline=_BORDER_HAIRLINE,
        width=1,
    )
    draw.line([(mid_x, grid_y0), (mid_x, grid_y1)], fill=_BORDER_HAIRLINE, width=1)
    draw.line([(grid_x0, grid_y0 + row_h), (grid_x1, grid_y0 + row_h)], fill=_BORDER_HAIRLINE, width=1)
    draw.line([(grid_x0, grid_y0 + row_h * 2), (grid_x1, grid_y0 + row_h * 2)], fill=_BORDER_HAIRLINE, width=1)

    if stats_dict is not None:
        peak_str = str(int(stats_dict.get("peak_aura", aura_val) or 0))
        win_streak = int(stats_dict.get("win_streak", 0) or 0)
        best_streak = int(stats_dict.get("best_streak", 0) or 0)
        streak_str = str(win_streak)
        streak_sub = f"máx {best_streak}" if best_streak > 0 else ""
        mogs_given = int(stats_dict.get("mogs_given", 0) or 0)
        mogs_received = int(stats_dict.get("mogs_received", 0) or 0)
        mogs_str = f"{mogs_given}/{mogs_received}"
        duels_won = int(stats_dict.get("duels_won", 0) or 0)
        duels_lost = int(stats_dict.get("duels_lost", 0) or 0)
        duels_str = f"{duels_won}/{duels_lost}"
        bounty_str = f"+{bounty_val}" if bounty_val > 0 else "—"
        bounty_color = _AMBER_SIGNAL if bounty_val > 0 else _TEXT_MUTED
    else:
        peak_str = "—"
        streak_str = "—"
        streak_sub = ""
        mogs_str = "—"
        duels_str = "—"
        bounty_str = "—"
        bounty_color = _TEXT_MUTED

    rank_str = f"#{rank}"
    rank_color = accent_text if str(rank).isdigit() and int(rank) <= 3 else _TEXT_PRIMARY

    cells = [
        (0, 0, "RANK", rank_str, "", rank_color),
        (1, 0, "PICO DE AURA", peak_str, "", _TEXT_PRIMARY),
        (0, 1, "SEQUÊNCIA", streak_str, streak_sub, _TEXT_PRIMARY),
        (1, 1, "MOGS (G/R)", mogs_str, "", _TEXT_PRIMARY),
        (0, 2, "DUELOS (V/D)", duels_str, "", _TEXT_PRIMARY),
        (1, 2, "RECOMPENSA", bounty_str, "", bounty_color),
    ]

    for col, row, label, value, sub, val_color in cells:
        cx0 = grid_x0 if col == 0 else mid_x
        cy0 = grid_y0 + row * row_h
        draw.text((cx0 + 12, cy0 + 9), label, font=f_label, fill=_TEXT_MUTED)
        draw.text((cx0 + 12, cy0 + 23), value, font=f_stat, fill=val_color)
        if sub:
            val_w = int(draw.textlength(value, font=f_stat))
            draw.text((cx0 + 12 + val_w + 6, cy0 + 27), sub, font=f_stat_sub, fill=_TEXT_MUTED)

    # Texto de flavor com quebra de linha real
    flavor_lines = _wrap_text(draw, f'"{tier["flavor"]}"', f_flavor, CARD_WIDTH - 64, max_lines=3)
    line_h = 15
    block_h = len(flavor_lines) * line_h
    flavor_y = 415 + max(0, (48 - block_h) // 2)
    for idx, line in enumerate(flavor_lines):
        lw = draw.textlength(line, font=f_flavor)
        draw.text(((CARD_WIDTH - lw) / 2, flavor_y + idx * line_h), line, font=f_flavor, fill=_TEXT_SECONDARY)

    # Rodapé técnico discreto
    footer_text = "MOGCOUNTER AI  ·  RANKING DE AURA"
    fw = draw.textlength(footer_text, font=f_footer)
    draw.text(((CARD_WIDTH - fw) / 2, 469), footer_text, font=f_footer, fill=_TEXT_MUTED)

    buf = io.BytesIO()
    card.save(buf, format="PNG")
    buf.seek(0)
    return buf


async def generate_mog_card(
    user_name: str,
    aura: int,
    rank,
    avatar_url: str | None,
    stats: dict | None = None,
) -> io.BytesIO:
    """Delega o download do avatar para aiohttp e a renderização Pillow para thread separada."""
    avatar_bytes: bytes | None = None
    if aiohttp is not None and avatar_url and str(avatar_url).startswith(("http://", "https://")):
        try:
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(str(avatar_url)) as response:
                    if response.status == 200:
                        avatar_bytes = await response.read()
        except Exception as exc:
            print(f"⚠️ Erro ao baixar Avatar: {exc}")

    return await asyncio.to_thread(draw_card_sync, user_name, aura, rank, avatar_bytes, stats)
