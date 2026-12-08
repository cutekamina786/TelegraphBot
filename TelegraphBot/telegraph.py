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

# telegra.ph disabled new media uploads, so files are uploaded to Catbox first
# (telegra.ph is still tried afterwards, in case it works again).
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


def _upload_catbox(file):
    data = {"reqtype": "fileupload"}
    userhash = os.environ.get("CATBOX_USERHASH")
    if userhash:
        data["userhash"] = userhash
    with open(file, "rb") as f:
        r = requests.post(
            "https://catbox.moe/user/api.php",
            data=data,
            files={"fileToUpload": (os.path.basename(file), f)},
            headers=HEADERS,
            timeout=120,
        )
    text = r.text.strip()
    if r.status_code == 200 and text.startswith("http"):
        return text
    raise UploadError(f"catbox: {text[:150] or r.status_code}")


def _upload_telegraph(file):
    content_type = mimetypes.guess_type(file)[0] or "application/octet-stream"
    with open(file, "rb") as f:
        r = requests.post(
            "https://telegra.ph/upload",
            files={"files": (os.path.basename(file), f, content_type)},
            headers=HEADERS,
            timeout=60,
        )
    try:
        response = r.json()
    except ValueError:
        raise UploadError(f"telegra.ph: {r.status_code}")
    if isinstance(response, list):
        error = response[0].get('error') if response else "empty response"
    else:
        error = response.get('error')
    if error:
        raise UploadError(f"telegra.ph: {error}")
    return "https://telegra.ph" + response[0].get("src")


def _upload_sync(file):
    errors = []
    for service in (_upload_catbox, _upload_telegraph):
        try:
            return service(file)
        except Exception as e:
            errors.append(str(e))
    return "Upload failed : " + " | ".join(errors)


async def upload(file):
    # requests is blocking -> run it in a thread so the bot keeps answering other users
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _upload_sync, file)
