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

# telegra.ph disabled new media uploads, so files go to Catbox first, then (if a host refuses the
# upload, e.g. "Invalid uploader") Litterbox / Uguu (temporary links) and finally telegra.ph.
# Optional env vars:
#   MAX_FILE_SIZE_MB  - max accepted file size (default 20)
#   CATBOX_USERHASH   - your catbox.moe account hash (optional, links the uploads to your account)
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


CATBOX_URL = "https://catbox.moe/user/api.php"
LITTERBOX_URL = "https://litterbox.catbox.moe/resources/internals/api.php"
UGUU_URL = "https://uguu.se/upload"
TELEGRAPH_URL = "https://telegra.ph/upload"


def _post_file(url, file, field, data=None, headers=None, timeout=120):
    with open(file, "rb") as f:
        return requests.post(
            url,
            data=data or {},
            files={field: (os.path.basename(file), f)},
            headers=headers,
            timeout=timeout,
        )


def _upload_catbox(file):
    userhash = os.environ.get("CATBOX_USERHASH", "")
    # Catbox answers "Invalid uploader" to some requests -> try two request styles before giving up
    attempts = (
        ({"reqtype": "fileupload", "userhash": userhash}, None),  # default requests User-Agent
        ({"reqtype": "fileupload", **({"userhash": userhash} if userhash else {})}, HEADERS),
    )
    last = ""
    for data, headers in attempts:
        r = _post_file(CATBOX_URL, file, "fileToUpload", data, headers)
        text = r.text.strip()
        if r.status_code == 200 and text.startswith("http"):
            return text
        last = text[:150] or str(r.status_code)
    raise UploadError(f"catbox: {last}")


def _upload_litterbox(file):
    r = _post_file(LITTERBOX_URL, file, "fileToUpload", {"reqtype": "fileupload", "time": "72h"}, HEADERS)
    text = r.text.strip()
    if r.status_code == 200 and text.startswith("http"):
        return text + "\n\n⏳ Link valid for 72 hours."
    raise UploadError(f"litterbox: {text[:150] or r.status_code}")


def _upload_uguu(file):
    r = _post_file(UGUU_URL, file, "files[]", {"output": "json"}, HEADERS)
    try:
        response = r.json()
        url = response["files"][0]["url"]
    except (ValueError, KeyError, IndexError, TypeError):
        text = r.text.strip()
        if r.status_code == 200 and text.startswith("http"):
            url = text.splitlines()[0]
        else:
            raise UploadError(f"uguu: {text[:150] or r.status_code}")
    return url + "\n\n⏳ Link valid for 3 hours."


def _upload_telegraph(file):
    content_type = mimetypes.guess_type(file)[0] or "application/octet-stream"
    with open(file, "rb") as f:
        r = requests.post(
            TELEGRAPH_URL,
            files={"files": (os.path.basename(file), f, content_type)},
            headers=HEADERS,
            timeout=60,
        )
    try:
        response = r.json()
    except ValueError:
        raise UploadError(f"telegra.ph: {r.status_code}")
    # telegra.ph answers with a list, a dict, or (when uploads are disabled) a plain JSON string
    item = response[0] if isinstance(response, list) and response else response
    if not isinstance(item, dict):
        raise UploadError(f"telegra.ph: {str(item)[:150]}")
    if item.get("error") or not item.get("src"):
        raise UploadError(f"telegra.ph: {item.get('error') or 'no file returned'}")
    return "https://telegra.ph" + item["src"]


UPLOAD_HOSTS = (_upload_catbox, _upload_litterbox, _upload_uguu, _upload_telegraph)


def _upload_sync(file):
    errors = []
    for service in UPLOAD_HOSTS:
        try:
            return service(file)
        except Exception as e:
            print(f"Upload via {service.__name__} failed : {e}")
            errors.append(str(e))
    return "Upload failed : " + " | ".join(errors)


async def upload(file):
    # requests is blocking -> run it in a thread so the bot keeps answering other users
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _upload_sync, file)
