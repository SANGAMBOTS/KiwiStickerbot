# -*- coding: utf-8 -*-
"""
handlers/quote.py
=================
/q, /quote, and /r — turn a replied message into a quote-card sticker (avatar + name + text).
Supports:
- Forwarded messages (uses original sender's name & avatar)
- `/q r` and `/r` to include the replied-to parent message box inside the sticker
"""
import asyncio
import io
import unicodedata

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from pyrogram import Client, filters
from pyrogram.errors import RPCError
from pyrogram.types import Message

W = 512  # sticker side that must stay exactly 512
HMAX = 512
CARD_BG = (24, 37, 51, 255)         # Telegram dark bubble background (#182533)
TEXT_C = (255, 255, 255, 255)       # crisp white message text
NAME_C = (100, 181, 246, 255)       # Telegram sky-blue name & reply accent (#64B5F6)
WHITE = (255, 255, 255, 255)
AVATAR_BG = (43, 82, 120, 255)      # fallback avatar circle (#2B5278)
REPLY_BG = (35, 56, 77, 255)        # lighter slate-blue for the quoted reply box (#23384D)

# (bold, regular) pairs, first existing wins — Linux (Docker/VPS), Windows, macOS
_FONT_PAIRS = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
     "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
    ("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
     "/usr/share/fonts/truetype/freefont/FreeSans.ttf"),
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeui.ttf"),
    ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
     "/System/Library/Fonts/Supplemental/Arial.ttf"),
]

# Fallback mapping for small-caps & stylized Unicode letters that NFKC does not normalize
_FANCY_CHAR_MAP = str.maketrans({
    "ᴀ": "A", "ʙ": "B", "ᴄ": "C", "ᴅ": "D", "ᴇ": "E", "ꜰ": "F", "ɢ": "G",
    "ʜ": "H", "ɪ": "I", "ᴊ": "J", "ᴋ": "K", "ʟ": "L", "ᴍ": "M", "ɴ": "N",
    "ᴏ": "O", "ᴘ": "P", "ǫ": "Q", "ʀ": "R", "ꜱ": "S", "ᴛ": "T", "ᴜ": "U",
    "ᴠ": "V", "ᴡ": "W", "x": "x", "ʏ": "Y", "ᴢ": "Z",
    "ғ": "F", "ᴀ": "A", "ᴁ": "AE", "ᴃ": "B", "ᴆ": "D", "ᴌ": "L", "ᴎ": "N",
    "ᴐ": "O", "ᴑ": "O", "ᴔ": "OE", "ᴕ": "OU", "ᴙ": "R", "ᴚ": "R", "ᴦ": "G",
    "ᴧ": "L", "ᴨ": "P", "ᴩ": "R", "ᴪ": "PS", "ᴫ": "L",
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o",
    "ρ": "p", "σ": "s", "τ": "t", "υ": "u", "χ": "x",
    "ᵃ": "a", "ᵇ": "b", "ᶜ": "c", "ᵈ": "d", "ᵉ": "e", "ᶠ": "f", "ᵍ": "g",
    "ʰ": "h", "ⁱ": "i", "ʲ": "j", "ᵏ": "k", "ˡ": "l", "ᵐ": "m", "ⁿ": "n",
    "ᵒ": "o", "ᵖ": "p", "ʳ": "r", "ˢ": "s", "ᵗ": "t", "ᵘ": "u", "ᵛ": "v",
    "ʷ": "w", "ˣ": "x", "ʸ": "y", "ᶻ": "z",
    # Common Greek / Cyrillic / Cherokee / Lisu lookalikes
    "Α": "A", "А": "A", "Ꭺ": "A", "ꓮ": "A", "ᗅ": "A",
    "Β": "B", "В": "B", "ꓐ": "B",
    "С": "C", "Ϲ": "C", "ꓚ": "C",
    "Ꭰ": "D", "ꓓ": "D",
    "Ε": "E", "Е": "E", "Ꭼ": "E", "ꓰ": "E",
    "ꓝ": "F", "Ғ": "F",
    "Ԍ": "G", "ꓖ": "G",
    "Η": "H", "Н": "H", "Ꮋ": "H", "ꓧ": "H",
    "Ι": "I", "І": "I", "ꓲ": "I",
    "Ј": "J", "Ꭻ": "J", "ꓙ": "J",
    "Κ": "K", "К": "K", "Ꮶ": "K", "ꓗ": "K",
    "Ꮮ": "L", "ꓡ": "L",
    "Μ": "M", "М": "M", "Ꮇ": "M", "ꓟ": "M",
    "Ν": "N", "ꓠ": "N",
    "Ο": "O", "О": "O", "ꓳ": "O",
    "Ρ": "P", "Р": "P", "Ꮲ": "P", "ꓑ": "P",
    "Ѕ": "S", "Տ": "S", "ꓢ": "S",
    "Τ": "T", "Т": "T", "Ꭲ": "T", "ꓔ": "T",
    "ꓴ": "U", "Ѵ": "V", "ꓦ": "V", "Ԝ": "W", "ꓪ": "W",
    "Χ": "X", "Х": "X", "ꓫ": "X",
    "Υ": "Y", "Ү": "Y", "ꓬ": "Y",
    "Ζ": "Z", "Ꮓ": "Z", "ꓜ": "Z",
})


def _fonts():
    for bold, regular in _FONT_PAIRS:
        try:
            return (
                ImageFont.truetype(bold, 30),
                ImageFont.truetype(regular, 34),
                ImageFont.truetype(bold, 22),
                ImageFont.truetype(regular, 24),
            )
        except OSError:
            continue
    d = ImageFont.load_default()
    return d, d, d, d


_NAME_F, _TEXT_F, _REPLY_NAME_F, _REPLY_TEXT_F = _fonts()


def _is_glyph_renderable(ch, font, notdef, has_notdef):
    if ch.isspace():
        return True
    m = bytes(font.getmask(ch))
    if has_notdef and m == notdef:
        return False
    if not any(m) and ord(ch) > 0x2000:
        return False
    return True


def _renderable(text, font):
    """Normalize fancy Unicode math/script letters via NFKC + fallback map, then drop unrenderable glyphs."""
    try:
        text = unicodedata.normalize("NFKC", text)
        notdef = bytes(font.getmask("\ue010"))
        has_notdef = any(notdef)
        out = []
        for ch in text:
            if _is_glyph_renderable(ch, font, notdef, has_notdef):
                out.append(ch)
                continue
            mapped = ch.translate(_FANCY_CHAR_MAP)
            if mapped != ch:
                for mch in mapped:
                    if _is_glyph_renderable(mch, font, notdef, has_notdef):
                        out.append(mch)
        return "".join(out)
    except Exception:
        return text


def _truncate_px(text, font, max_px):
    text = _renderable(text, font).strip()
    if not text:
        return ""
    if font.getlength(text) <= max_px:
        return text
    while text and font.getlength(text + "…") > max_px:
        text = text[:-1]
    return text.rstrip() + "…"


def _wrap(text, font, max_w):
    """Greedy word wrap; hard-break words wider than the line."""
    draw = ImageDraw.Draw(Image.new("L", (8, 8)))
    lines, line = [], ""
    for word in text.split():
        probe = f"{line} {word}".strip()
        if draw.textlength(probe, font=font) <= max_w:
            line = probe
            continue
        if line:
            lines.append(line)
            line = ""
        while draw.textlength(word, font=font) > max_w:
            cut = len(word)
            while cut > 1 and draw.textlength(word[:cut], font=font) > max_w:
                cut -= 1
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    if line:
        lines.append(line)
    return lines


def _circle_avatar(data: bytes, size=96):
    """Circular-crop a downloaded profile photo; returns RGBA or None."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        side = min(img.size)
        img = img.crop((
            (img.width - side) // 2,
            (img.height - side) // 2,
            (img.width + side) // 2,
            (img.height + side) // 2,
        )).resize((size, size))
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
        img.putalpha(mask)
        return img
    except Exception:
        return None


def _fallback_avatar(name: str, size=72):
    av = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(av)
    d.ellipse((0, 0, size, size), fill=AVATAR_BG)
    clean = _renderable(name or "?", _NAME_F).strip()
    letter = (clean or "?")[0].upper()
    f = _NAME_F
    for bold, _ in _FONT_PAIRS:  # ~46% of the circle, first font that exists
        try:
            f = ImageFont.truetype(bold, max(18, int(size * 0.46)))
            break
        except OSError:
            continue
    bb = d.textbbox((0, 0), letter, font=f)
    d.text(
        ((size - (bb[2] - bb[0])) // 2 - bb[0], (size - (bb[3] - bb[1])) // 2 - bb[1]),
        letter,
        font=f,
        fill=WHITE,
    )
    return av


def _selected_text(command):
    quote = getattr(command, "quote", None)
    text = getattr(quote, "text", quote) or getattr(command, "quote_text", None)
    return text.strip() if isinstance(text, str) else ""


async def _photo_bytes(client, source):
    photo = source.photo or source.sticker
    target = source
    if source.sticker and (source.sticker.is_animated or source.sticker.is_video):
        thumbs = source.sticker.thumbs or []
        if not thumbs:
            return None
        photo = max(thumbs, key=lambda t: t.width*t.height)
        target = photo.file_id
    if not photo or getattr(source, "has_protected_content", False) or getattr(source, "has_media_spoiler", False):
        return None
    if (getattr(photo, "file_size", 0) or 0) > 12 * 1024**2:
        return None
    try:
        stream = await asyncio.wait_for(client.download_media(target, in_memory=True), 20)
        if stream:
            with stream:
                return stream.getvalue()
    except (OSError, asyncio.TimeoutError, ValueError, RPCError):
        return None


def _picture(data):
    with Image.open(io.BytesIO(data)) as src:
        if src.width * src.height > 20000000:
            raise ValueError("Oversized photo")
        layer = ImageOps.exif_transpose(src).convert("RGBA")
        image = Image.new("RGB", layer.size, CARD_BG[:3])
        image.paste(layer, mask=layer.getchannel("A"))
        return image


def _photo_card(name, data, avatar, caption, parent=None):
    # Keep the whole picture visible, even on portrait screenshots.
    left, width = 68, W - 68
    lines = _wrap(_renderable(caption, _REPLY_TEXT_F), _REPLY_TEXT_F, width-32) if caption else []
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = _truncate_px(lines[-1] + "...", _REPLY_TEXT_F, width-32)
    footer = 16 + 30*len(lines) if lines else 0
    top = 58 + (64 if parent else 0)
    photo = _picture(data)
    height = min(HMAX-top-footer, max(144, round(width*photo.height/photo.width)))
    h = top + height + footer
    card = Image.new("RGBA", (width,h), "#332c40")
    d = ImageDraw.Draw(card)
    d.text((16,29), _truncate_px(name, _NAME_F, width-32), fill=LAVENDER, font=_NAME_F, anchor="lm")
    if parent:
        d.rounded_rectangle((12,54,width-12,112), radius=10, fill=REPLY_BG)
        for y, label, font, color in ((57,parent[0],_REPLY_NAME_F,NAME_C),(82,parent[1],_REPLY_TEXT_F,TEXT_C)):
            d.text((20,y), _truncate_px(" ".join(label.split()),font,width-40),font=font,fill=color)
    frame = ImageOps.fit(photo,(width,height)).filter(ImageFilter.GaussianBlur(14))
    thumb = ImageOps.contain(photo,(width,height),Image.Resampling.LANCZOS)
    frame.paste(thumb, ((width-thumb.width)//2,(height-thumb.height)//2))
    card.paste(frame,(0,top))
    for index,line in enumerate(lines):
        d.text((16,top+height+6+30*index),line,font=_REPLY_TEXT_F,fill=TEXT_C)
    mask = Image.new("L",card.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,width-1,h-1),radius=26,fill=255)
    canvas = Image.new("RGBA",(W,h))
    canvas.paste(card,(left,0),mask)
    av = _circle_avatar(avatar, size=60) if avatar else None
    av = av or _fallback_avatar(name, size=60)
    canvas.paste(av,(0,h-60),av)
    buf = io.BytesIO()
    canvas.save(buf,format="WEBP",quality=90,method=5)
    buf.seek(0)
    buf.name = "quote.webp"
    return buf


LAVENDER = "#c1a2ff"


def _bubble(canvas, y, height, left, name, avatar, compact=False, right_side=False):
    width = W-left
    radius = min(36, height//4)
    mask = Image.new("L",(width,height))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,width-1,height-1),radius,fill=255)
    ramp = Image.linear_gradient("L").rotate(45, resample=Image.Resampling.BILINEAR, fillcolor=128)
    ramp = ramp.crop((40,40,216,216)).resize((width,height))
    bg = ImageOps.colorize(ramp, "#473d52", "#201c29").convert("RGBA")
    canvas.paste(bg,(left,y),mask)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((left,y,W-1,y+height-1), radius, outline="#62576e",width=1)
    d.polygon([(left,y+height-radius),(left-2,y+height-10),
               (left-13,y+height-1),(left+radius,y+height-1)],fill=bg.getpixel((0,height-1)))
    if right_side:
        canvas.paste(ImageOps.mirror(canvas))
        left = 0
    size = W-width-16
    av = _circle_avatar(avatar, size=size) if avatar else None
    av = av or _fallback_avatar(name, size=size)
    canvas.paste(av,(W-size if right_side else 0,y+height-size),av)
    font = _REPLY_NAME_F if compact else _NAME_F
    inset = 16 if compact else 23
    name = _truncate_px(name, font, width-2*inset) or "Anonymous"
    d.text((left+inset,y+(20 if compact else 36)),name,font=font,fill=LAVENDER,anchor="lm")


def _strip(canvas, x, y, right, lines, compact=False):
    d = ImageDraw.Draw(canvas)
    font = _REPLY_TEXT_F if compact else _TEXT_F
    step = 29 if compact else 40
    end = y + len(lines)*step + (8 if compact else 12)
    d.rounded_rectangle((x,y,right,end),radius=10,fill="#40374f")
    d.rounded_rectangle((x,y,x+5,end),radius=3,fill=LAVENDER)
    for dx in (0,9):
        a = right-25+dx
        d.ellipse((a,y+8,a+5,y+13),fill=LAVENDER)
        d.line((a+4,y+12,a+1,y+18),fill=LAVENDER,width=2)
    for n,line in enumerate(lines):
        d.text((x+17,y+(4 if compact else 6)+step//2+n*step),line,
               font=font,fill=TEXT_C,anchor="lm")


def _lines(text,font,width,limit):
    lines = []
    for part in text.splitlines():
        lines.extend(_wrap(_renderable(part,font),font,width))
    if len(lines)>limit:
        lines = lines[:limit]
        lines[-1] = _truncate_px(lines[-1],font,width-32) + "..."
    return lines or ["..."]


def _quote_sticker(name, text, avatar=None, reply_name=None, reply_text=None):
    parent = bool(reply_name and reply_text)
    y = 68 + (76 if parent else 0)
    lines = _lines(text,_TEXT_F,318,(HMAX-y-34)//40)
    h = y + len(lines)*40 + 34
    canvas = Image.new("RGBA",(W,h))
    _bubble(canvas,0,h,88,name,avatar)
    if parent:
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle((111,64,489,130),radius=10,fill="#292334")
        d.text((125,68),_truncate_px(reply_name,_REPLY_NAME_F,345),font=_REPLY_NAME_F,fill=LAVENDER)
        d.text((125,96),_truncate_px(" ".join(reply_text.split()),_REPLY_TEXT_F,345),font=_REPLY_TEXT_F,fill=WHITE)
    _strip(canvas,111,y,489,lines)
    buf = io.BytesIO()
    canvas.save(buf,format="WEBP",lossless=True)
    buf.seek(0)
    buf.name = "quote.webp"
    return buf


def _is_forwarded(msg: Message) -> bool:
    if hasattr(msg, 'forward_origin'):
        return bool(msg.forward_origin)
    return bool(msg.forward_from or msg.forward_from_chat or msg.forward_sender_name)


def _extract_sender_name(msg: Message):
    """Prefer original forwarded author when the message is forwarded."""
    origin = getattr(msg, "forward_origin", None)
    legacy_sender = None
    if not hasattr(msg, "forward_origin"):
        if msg.forward_sender_name:
            return msg.forward_sender_name, None
        legacy_sender = msg.forward_from or msg.forward_from_chat
    if getattr(origin, "sender_user_name", None):
        return origin.sender_user_name, None
    src = (legacy_sender or getattr(origin, "sender_user", None) or getattr(origin, "chat", None)
           or getattr(origin, "sender_chat", None) or msg.from_user or msg.sender_chat)

    first = getattr(src, "first_name", "") or ""
    last = getattr(src, "last_name", "") or ""
    full_name = f"{first} {last}".strip()
    username = getattr(src, "username", None)
    title = getattr(src, "title", None)
    raw_name = full_name or title or (f"@{username}" if username else None) or "Anonymous"
    # If the user's display name is purely emojis/unrenderable symbols, fall back to @username
    if not _renderable(raw_name, _NAME_F).strip() and username:
        raw_name = f"@{username}"
    return raw_name, src


def _extract_msg_preview(msg: Message):
    txt = (msg.text or msg.caption or "").strip()
    if txt:
        return txt
    if msg.sticker:
        return f"{msg.sticker.emoji or ''} Sticker".strip()
    if msg.photo:
        return "📷 Photo"
    if msg.video:
        return "🎥 Video"
    if msg.animation:
        return "🎞 GIF"
    if msg.voice or msg.audio:
        return "🎵 Audio"
    if msg.document:
        return "📎 Document"
    return ""


async def _resolve_parent_reply(client: Client, r: Message):
    """Resolve the replied-to message for `/q r` and `/r`."""
    if r.reply_to_message:
        return r.reply_to_message

    if r.reply_to_message_id:
        try:
            parent = await client.get_messages(r.chat.id, r.reply_to_message_id)
            if parent and not getattr(parent, "empty", False):
                return parent
        except Exception:
            pass

    # If the user forwarded a reply chain into DM, the parent message is often r.id - 1
    if _is_forwarded(r) and r.id > 1:
        try:
            prev = await client.get_messages(r.chat.id, r.id - 1)
            if prev and not getattr(prev, "empty", False) and _is_forwarded(prev):
                if r.date and prev.date and abs((r.date - prev.date).total_seconds()) <= 15:
                    return prev
        except Exception:
            pass

    return None


async def _fetch_avatar(client: Client, src) -> bytes | None:
    """Download the user's or chat's profile photo using multiple fallbacks."""
    if not src:
        return None

    # 1. Try photo directly attached on the User/Chat object (works for forwarded users too)
    photo_obj = getattr(src, "photo", None)
    if photo_obj:
        for attr in ("big_file_id", "small_file_id"):
            fid = getattr(photo_obj, attr, None)
            if fid:
                try:
                    bio = await client.download_media(fid, in_memory=True)
                    if bio:
                        return bio.getvalue()
                except Exception:
                    pass

    uid = getattr(src, "id", None)
    if not uid:
        return None

    # 2. Try get_chat_photos
    try:
        async for p in client.get_chat_photos(uid, limit=1):
            bio = await client.download_media(p.file_id, in_memory=True)
            if bio:
                return bio.getvalue()
            break
    except Exception:
        pass

    # 3. Try fetching full chat/user object
    try:
        chat = await client.get_chat(uid)
        c_photo = getattr(chat, "photo", None)
        if c_photo:
            fid = getattr(c_photo, "big_file_id", None) or getattr(c_photo, "small_file_id", None)
            if fid:
                bio = await client.download_media(fid, in_memory=True)
                if bio:
                    return bio.getvalue()
    except Exception:
        pass

    return None


async def _sequence(client, first, command, count):
    messages = [first]
    if first.chat.id != command.chat.id:
        return messages
    stop = min(command.id, first.id + 101)
    for start in range(first.id + 1, stop, 20):
        ids = list(range(start, min(start + 20, stop)))
        batch = await client.get_messages(command.chat.id, ids, replies=0)
        by_id = {m.id: m for m in batch if m and not getattr(m, "empty", False)}
        for mid in ids:
            m = by_id.get(mid)
            if not m or getattr(m, "service", None) or getattr(m, "has_protected_content", False):
                continue
            if getattr(m, "message_thread_id", None) != getattr(first, "message_thread_id", None):
                continue
            if _extract_msg_preview(m):
                messages.append(m)
                if len(messages) == count:
                    return messages
    return messages


async def _reply_info(client, msg, known):
    parent = getattr(msg, "reply_to_message", None)
    mid = getattr(msg, "reply_to_message_id", None)
    if not parent and not mid:
        return None
    if not parent:
        parent = known.get(mid)
    if not parent:
        try:
            parent = await client.get_messages(msg.chat.id, mid, replies=0)
        except (RPCError, ValueError, asyncio.TimeoutError):
            parent = None
    if not parent or getattr(parent, "empty", False):
        return ("Reply", "Message unavailable")
    name, _ = _extract_sender_name(parent)
    if getattr(parent, "has_protected_content", False):
        return name, "Protected message"
    return name, _selected_text(msg) or _extract_msg_preview(parent) or "Message"


async def _row(client, msg, selected, known):
    name, src = _extract_sender_name(msg)
    data = None
    if not selected and (msg.photo or msg.sticker):
        data = await _photo_bytes(client, msg)
    parent = await _reply_info(client, msg, known)
    return name, selected or _extract_msg_preview(msg), await _fetch_avatar(client, src), data, msg.caption, parent


def _conversation(rows):
    gap = 6
    limit = (HMAX - gap*(len(rows)-1)) // len(rows)
    cards = []
    for name, text, avatar, data, caption, parent in rows:
        picture = None
        if data:
            try:
                picture = _picture(data)
                text = caption or ""
            except (OSError, ValueError, Image.DecompressionBombError):
                pass
        media = picture is not None
        # Grow the working canvas for dense conversations, then fit all rows together.
        parent_h = (56 if len(rows) <= 3 and not media else 32) if parent else 0
        top = 39 + parent_h
        line_limit = 1 if media else max(1, (limit-top-12)//29)
        lines = _lines(text, _REPLY_TEXT_F, 378, line_limit) if text else []
        text_h = len(lines)*29
        image_h = max(82,limit-top-text_h-8) if media else 0
        height = top + image_h + text_h + 10
        card = Image.new("RGBA",(W,height))
        _bubble(card,0,height,78,name,avatar,True,right_side=media)
        d = ImageDraw.Draw(card)
        x = 14 if media else 92
        right = x+406
        if not parent and not media:
            _strip(card,x,top,right,lines,True)
            cards.append(card)
            continue
        if parent:
            who, preview = parent
            preview = " ".join(preview.split())
            d.rounded_rectangle((x,37,right,top-5),radius=8,fill="#22394b")
            d.rounded_rectangle((x,37,x+4,top-5),radius=2,fill="#62d8e9")
            title = _truncate_px(who,_REPLY_NAME_F,180 if parent_h==32 else 370)
            d.text((x+12,50),title,font=_REPLY_NAME_F,fill="#72e2ef",anchor="lm")
            tx,ty = (x+12,75) if parent_h==56 else (x+24+int(_REPLY_NAME_F.getlength(title)),50)
            d.text((tx,ty),_truncate_px(preview,_REPLY_TEXT_F,right-tx-8),font=_REPLY_TEXT_F,fill=WHITE,anchor="lm")
        if media:
            frame = ImageOps.fit(picture,(406,image_h)).filter(ImageFilter.GaussianBlur(12))
            thumb = ImageOps.contain(picture,frame.size,Image.Resampling.LANCZOS)
            frame.paste(thumb,((406-thumb.width)//2,(image_h-thumb.height)//2))
            mask = Image.new("L",frame.size)
            ImageDraw.Draw(mask).rounded_rectangle((0,0,405,image_h-1),radius=10,fill=255)
            card.paste(frame,(x,top),mask)
        for index,line in enumerate(lines):
            d.text((x+2,top+image_h+16+29*index),line,font=_REPLY_TEXT_F,fill=WHITE,anchor="lm")
        cards.append(card)
    canvas = Image.new("RGBA",(W,sum(c.height for c in cards)+gap*(len(cards)-1)))
    y = 0
    for card in cards:
        canvas.paste(card,(0,y))
        y += card.height+gap
    canvas.thumbnail((W,HMAX), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    canvas.save(buf,format="WEBP",quality=94)
    buf.seek(0)
    buf.name = "conversation.webp"
    return buf


def register(app, fsub):
    from stick import (
        small_caps,
        reply_or_dm,
        register_user_command,
        CATEGORY_STICKER,
    )

    @app.on_message(filters.command(["q", "quote", "r"]) & (filters.private | filters.group))
    async def quote_cmd(client: Client, message: Message):
        r = message.reply_to_message
        parts = message.text.split(maxsplit=1)
        cmd_name = parts[0].lstrip("/").split("@")[0].lower()
        cmd_arg = parts[1].strip() if len(parts) > 1 else ""

        include_reply = (cmd_name == "r")
        count = 1
        if cmd_arg in ("1", "2", "3", "4", "5") and not include_reply:
            count = int(cmd_arg)
        elif cmd_arg:
            if cmd_arg.lower() == "r" and cmd_name in ("q", "quote"):
                include_reply = True
            else:
                await reply_or_dm(client, message, "Use /q, /q 2 to /q 5, or /q r.")
                return

        if not r:
            await reply_or_dm(
                client,
                message,
                small_caps(
                    "💬 Usage:\n"
                    "• Reply to text or a photo with /q. Select words using Telegram Quote to include only those words.\n"
                    "• Reply with /q r or /r to also include the replied-to message!"
                ),
            )
            return

        selected = _selected_text(message)
        if count > 1:
            try:
                messages = await _sequence(client, r, message, count)
            except RPCError:
                await reply_or_dm(client, message, "I couldn't read the following messages in this chat.")
                return
            if len(messages) < count:
                await reply_or_dm(client, message, f"Only {len(messages)} messages available. Try /q {len(messages)}.")
                return
            known = {m.id: m for m in messages}
            rows = await asyncio.gather(*(_row(client, m, selected if i == 0 else "", known)
                                          for i, m in enumerate(messages)))
            await r.reply_sticker(sticker=await asyncio.to_thread(_conversation, rows))
            return
        name, src = _extract_sender_name(r)
        text = selected or _extract_msg_preview(r)

        if not text:
            await reply_or_dm(client, message, small_caps("❌ Only text or captioned messages can be quoted."))
            return

        reply_name = None
        reply_text = None
        if not include_reply and not selected:
            reply_name, reply_text = await _reply_info(client, r, {}) or (None, None)
        if include_reply and r:
            parent = await _resolve_parent_reply(client, r)
            if parent:
                reply_name, _ = _extract_sender_name(parent)
                reply_text = _selected_text(r) or _extract_msg_preview(parent) or "Message"

        avatar = await _fetch_avatar(client, src)

        sticker_buf = None
        if (r.photo or r.sticker) and not selected:
            data = await _photo_bytes(client, r)
            if data:
                try:
                    sticker_buf = await asyncio.to_thread(
                        _photo_card, name, data, avatar, r.caption or "",
                        (reply_name, reply_text) if reply_name else None,
                    )
                except (ValueError, OSError, Image.DecompressionBombError):
                    pass
        if sticker_buf is None:
            sticker_buf = _quote_sticker(name, text, avatar, reply_name, reply_text)
        reply_target = r if r else message
        await reply_target.reply_sticker(sticker=sticker_buf)

    register_user_command("q", "Quote a message or sticker. Use /q 2 to /q 5 for consecutive messages, /q r for replies.", category=CATEGORY_STICKER)
    register_user_command("r", "Turn a replied message (with its parent reply) into a quote sticker.", category=CATEGORY_STICKER)
