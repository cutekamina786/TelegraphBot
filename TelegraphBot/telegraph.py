import asyncio
import mimetypes
import os
import requests
from PIL import Image
from pyrogram.types import Message

extensions = ["jpg", "jpeg", "png", "gif", "mp4"]
mime_extensions = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "video/mp4": "mp4",
}

# Files are uploaded through the Telegraph upload API and the links are given on graph.org / te.legra.ph.
# Optional env vars:
#   MAX_FILE_SIZE_MB  - max accepted file size (default 20)
#   LINK_DOMAINS      - comma separated domains used for the returned links
#                       (default "graph.org,te.legra.ph")
try:
    size_limit = int(float(os.environ.get("MAX_FILE_SIZE_MB", 20)) * 1024 * 1024)
except ValueError:
    size_limit = 20 * 1024 * 1024
size_error = f"𝙵𝙸𝙻𝙴𝚂 𝚆𝙸𝚃𝙷 𝚂𝙸𝚉𝙴 𝙼𝙾𝚁𝙴 𝚃𝙷𝙰𝙽 {size_limit // (1024 * 1024)} 𝙼𝙱 𝙰𝚁𝙴 𝙽𝙾𝚃 𝙰𝙲𝙲𝙴𝙿𝚃𝙴𝙳."
status_text = "𝙲𝙾𝙽𝚅𝙴𝚁𝚃𝙸𝙽𝙶 𝙰𝙽𝙳 𝚄𝙿𝙸𝙾𝙰𝙳𝙸𝙽𝙶—͟͟͞͞𖣘"

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; TelegraphBot/1.0)"}


async def work_to_do(message: Message):
    """Returns (url, status_message). Returns (None, None) when nothing was uploaded."""
    user_id = message.from_user.id if message.from_user else message.chat.id
    message_id = message.message_id
    name_format = f"StarkBots_{user_id}_{message_id}"
    file = None
    status = None
    try:
        if message.document:
            extension = os.path.splitext(message.document.file_name or "")[1].lstrip(".").lower()
            if not extension:
                extension = mime_extensions.get(message.document.mime_type or "", "")
            if extension not in extensions:
                await message.reply("This format is not supported by telegraph", quote=True)
                return None, None
            elif (message.document.file_size or 0) > size_limit:
                await message.reply(size_error, quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            file = await message.download(file_name=f"{name_format}.{extension}")
        elif message.sticker:
            if message.sticker.is_animated or getattr(message.sticker, "is_video", False):
                await message.reply("Animated Stickers are not supported yet.", quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            sticker = await message.download(file_name=f"{name_format}.webp")
            if sticker:
                file = os.path.splitext(sticker)[0] + ".jpg"
                try:
                    with Image.open(sticker) as img:
                        img.convert('RGB').save(file, 'jpeg')
                finally:
                    os.remove(sticker)
        elif message.photo:
            if (message.photo.file_size or 0) > size_limit:
                await message.reply(size_error, quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            file = await message.download(file_name=f"{name_format}.jpg")
        elif message.video:
            if (message.video.file_size or 0) > size_limit:
                await message.reply(size_error, quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            file = await message.download(file_name=f"{name_format}.mp4")
        elif message.video_note:
            if (message.video_note.file_size or 0) > size_limit:
                await message.reply(size_error, quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            file = await message.download(file_name=f"{name_format}.mp4")
        elif message.animation:
            if (message.animation.file_size or 0) > size_limit:
                await message.reply(size_error, quote=True)
                return None, None
            status = await message.reply(status_text, quote=True)
            file = await message.download(file_name=f"{name_format}.gif")
        else:
            await message.reply("This is not one of the supported types.", quote=True)
            return None, None

        if not file:
            await status.edit("Download failed, please try again.")
            return None, None
        url = await upload(file)
        return url, status
    except Exception as e:
        # download / conversion problems: tell the user instead of failing silently
        if status:
            try:
                await status.edit(f"Something went wrong : {e}")
            except Exception:
                pass
        else:
            print(f"work_to_do failed : {e}")
        return None, None
    finally:
        if file and os.path.exists(file):
            os.remove(file)


class UploadError(Exception):
    pass


# Upload endpoints are tried in this order; the returned "/file/<id>.<ext>" path is the same on every
# Telegraph mirror, so the links are built with LINK_DOMAINS (graph.org / te.legra.ph).
UPLOAD_ENDPOINTS = (
    "https://graph.org/upload",
    "https://te.legra.ph/upload",
    "https://telegra.ph/upload",
)
# the multipart field name differs between Telegraph versions ("No files passed" = wrong name)
FIELD_NAMES = ("file", "files")


def _link_domains():
    raw = os.environ.get("LINK_DOMAINS", "graph.org,te.legra.ph")
    domains = [d.strip().replace("https://", "").strip("/") for d in raw.split(",") if d.strip()]
    return domains or ["graph.org", "te.legra.ph"]


def _post_to_telegraph(endpoint, field, file):
    content_type = mimetypes.guess_type(file)[0] or "application/octet-stream"
    with open(file, "rb") as f:
        r = requests.post(
            endpoint,
            files={field: (os.path.basename(file), f, content_type)},
            headers=HEADERS,
            timeout=60,
        )
    try:
        response = r.json()
    except ValueError:
        raise UploadError(f"{endpoint} : HTTP {r.status_code}")
    # Telegraph answers with a list, a dict, or (when something is wrong) a plain JSON string
    item = response[0] if isinstance(response, list) and response else response
    if not isinstance(item, dict):
        raise UploadError(f"{str(item)[:150]}")
    if item.get("error") or not item.get("src"):
        raise UploadError(str(item.get("error") or "no file returned")[:150])
    return item["src"]


def _upload_sync(file):
    errors = []
    for endpoint in UPLOAD_ENDPOINTS:
        for field in FIELD_NAMES:
            try:
                src = _post_to_telegraph(endpoint, field, file)
            except Exception as e:
                host = endpoint.split("/")[2]
                message = f"{host} ({field}): {e}"
                print(f"Upload failed - {message}")
                errors.append(message)
                continue
            return "\n".join(f"https://{domain}{src}" for domain in _link_domains())
    return "Upload failed : " + " | ".join(errors)


async def upload(file):
    # requests is blocking -> run it in a thread so the bot keeps answering other users
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _upload_sync, file)
