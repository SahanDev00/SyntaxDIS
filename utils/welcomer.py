import os
import requests
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

async def create_welcome_card(member):
    # 1. Setup Canvas and Fonts
    bg_w, bg_h = 800, 450
    bg_path = "assets/welcome_bg.png"
    font_path = "./assets/ARIAL.ttf"
    
    # Check for font; fallback to default if missing (Prevents crashing)
    try:
        main_font = ImageFont.truetype(font_path, 50)
        small_font = ImageFont.truetype(font_path, 25)
    except:
        main_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    if not os.path.exists(bg_path):
        bg = Image.new('RGBA', (bg_w, bg_h), color=(20, 24, 28))
    else:
        bg = Image.open(bg_path).convert("RGBA").resize((bg_w, bg_h))

    # 2. Process Avatar (Circle & Resize)
    size = 200
    response = requests.get(member.display_avatar.url)
    avatar_img = Image.open(BytesIO(response.content)).convert("RGBA").resize((size, size))
    
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    
    # 3. Calculate Center for Avatar
    avatar_x = (bg_w - size) // 2
    bg.paste(avatar_img, (avatar_x, 50), mask)

    # 4. Center the Text
    draw = ImageDraw.Draw(bg)
    welcome_txt = "WELCOME"
    name_txt = member.name.upper()

    # Use anchor="mm" to align text by its exact middle
    draw.text((bg_w//2, 280), welcome_txt, font=small_font, fill=(180, 180, 180), anchor="mm")
    draw.text((bg_w//2, 330), name_txt, font=main_font, fill="white", anchor="mm")

    out_path = f"temp_welcome_{member.id}.png"
    bg.save(out_path)
    return out_path