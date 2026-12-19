import os
import io
import aiohttp
import asyncio
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FONT_CANDIDATES = [
    os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/fonts-go/Go-Bold.ttf",
]
FONT_PATH = next((p for p in _FONT_CANDIDATES if os.path.exists(p)), None)

def draw_card_sync(user_name, aura, rank, avatar_bytes):
    width, height = 320, 440
    card = Image.new('RGBA', (width, height), color=(17, 17, 17, 255))
    draw = ImageDraw.Draw(card)
    
    primary_color = (59, 130, 246, 255) # #3b82f6 default
    if aura < -20:
        primary_color = (220, 38, 38, 255)
    elif aura > 50:
        primary_color = (245, 158, 11, 255)
        
    # Outer border / Glow simulation
    draw.rounded_rectangle([2, 2, width-2, height-2], radius=18, outline=primary_color, width=4)
    
    # Inner background
    draw.rounded_rectangle([15, 15, width-15, height-15], radius=10, fill=(10, 10, 10, 255), outline=(50, 50, 50, 255), width=1)
    
    try:
        f_name = ImageFont.truetype(FONT_PATH, 18) if FONT_PATH else ImageFont.load_default()
        f_hp = ImageFont.truetype(FONT_PATH, 16) if FONT_PATH else ImageFont.load_default()
        f_stats = ImageFont.truetype(FONT_PATH, 16) if FONT_PATH else ImageFont.load_default()
        f_flavor = ImageFont.truetype(FONT_PATH, 12) if FONT_PATH else ImageFont.load_default()
    except:
        f_name = f_hp = f_stats = f_flavor = ImageFont.load_default()
        
    # Header line
    draw.line([(15, 60), (width-15, 60)], fill=primary_color, width=2)
    
    # Avatar Processing
    if avatar_bytes:
        try:
            avatar_img = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
            
            # Small Header Avatar
            small_ava = avatar_img.resize((30, 30))
            mask_small = Image.new('L', (30, 30), 0)
            ImageDraw.Draw(mask_small).ellipse((0, 0, 30, 30), fill=255)
            card.paste(small_ava, (20, 20), mask_small)
            draw.ellipse((19, 19, 50, 50), outline=primary_color, width=2)
            
            # Big Center Avatar (replaces the text badge)
            big_ava = avatar_img.resize((100, 100))
            mask_big = Image.new('L', (100, 100), 0)
            ImageDraw.Draw(mask_big).ellipse((0, 0, 100, 100), fill=255)
            card.paste(big_ava, (110, 90), mask_big)
            draw.ellipse((106, 86, 214, 194), outline=primary_color, width=4)
        except Exception as e:
            print(f"⚠️ Erro ao desenhar Avatar na PIL: {e}")
            
    # Draw Name and HP
    draw.text((60, 25), user_name.upper()[:12], font=f_name, fill=(255, 255, 255, 255))
    draw.text((200, 25), "AURA", font=f_flavor, fill=(170, 170, 170, 255))
    draw.text((245, 22), str(aura), font=f_hp, fill=(255, 71, 87, 255))
    
    # Stats Box 1
    draw.rounded_rectangle([25, 220, width-25, 260], radius=8, fill=(25, 25, 25, 255))
    draw.line([(25, 220), (25, 260)], fill=(251, 191, 36, 255), width=4)
    draw.text((40, 230), "Ranking Global", font=f_stats, fill=(255, 255, 255, 255))
    draw.text((230, 230), f"#{rank}", font=f_name, fill=(251, 191, 36, 255))
    
    # Stats Box 2
    draw.rounded_rectangle([25, 280, width-25, 320], radius=8, fill=(25, 25, 25, 255))
    draw.line([(25, 280), (25, 320)], fill=(251, 191, 36, 255), width=4)
    draw.text((40, 290), "Aura de Combate", font=f_stats, fill=(255, 255, 255, 255))
    draw.text((230, 290), str(aura), font=f_name, fill=(245, 158, 11, 255))
    
    # Flavor text
    flavor = "Neutro. Um mero espectador no tribunal do mewing."
    if aura > 100: flavor = "A divindade suprema. Distorce a realidade."
    elif aura > 50: flavor = "Seu queixo rasga os céus de Demacia."
    elif aura > 0: flavor = "Um guerreiro formidável caçando aura."
    elif aura < -20: flavor = "Atestado de Óbito. Completamente esfarelado."
    elif aura < 0: flavor = "Vítima de Presa. Congelado no abismo beta."
    
    # Simple word wrap for flavor text
    draw.text((40, 360), f'"{flavor[:32]}"', font=f_flavor, fill=(170, 170, 170, 255))
    if len(flavor) > 32:
        draw.text((40, 380), f'{flavor[32:]}', font=f_flavor, fill=(170, 170, 170, 255))
    
    buf = io.BytesIO()
    card.save(buf, format="PNG")
    buf.seek(0)
    return buf

async def generate_mog_card(user_name, aura, rank, avatar_url):
    """Delega o I/O para aiohttp e o CPU Bound para asyncio.to_thread, liberando o Event Loop."""
    avatar_bytes = None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(avatar_url, timeout=5) as response:
                if response.status == 200:
                    avatar_bytes = await response.read()
    except Exception as e:
        print(f"⚠️ Erro ao baixar Avatar: {e}")
        
    return await asyncio.to_thread(draw_card_sync, user_name, aura, rank, avatar_bytes)
