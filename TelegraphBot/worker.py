from pyrogram import Client, filters
from TelegraphBot.telegraph import work_to_do
from pyrogram.types import Message
from pyrogram.errors import UserNotParticipant
from TelegraphBot.database.chats_sql import Chats
from TelegraphBot.database import SESSION


async def _send_result(message: Message, result):
    url, status = result
    if not url:  # nothing uploaded, work_to_do already told the user why
        return
    if status:
        await status.edit(url)
    else:
        await message.reply(url, quote=True)


@Client.on_message(filters.private & ~filters.text & ~filters.service)
async def telegraph(_, message: Message):
    await _send_result(message, await work_to_do(message))


async def _usage_is_admins_only(message: Message) -> bool:
    try:
        q = SESSION.query(Chats).get(message.chat.id)
        if not q:  # bot was added before the chat got saved
            q = Chats(message.chat.id, message.chat.username, "Everyone")
            SESSION.add(q)
            SESSION.commit()
        return q.allow_usage == "Admins Only"
    except Exception as e:
        SESSION.rollback()
        print(f"Could not read chat settings of {message.chat.id}: {e}")
        return False
    finally:
        SESSION.close()


@Client.on_message(filters.group & filters.command(["t", "telegraph", "tg"], prefixes=["/", "!"]))
async def telegraph_group(_, message: Message):
    allowed = True
    if await _usage_is_admins_only(message):
        allowed = False
        if message.from_user:
            try:
                chat_user = await message.chat.get_member(message.from_user.id)
                allowed = chat_user.status in ["creator", "administrator"]
            except UserNotParticipant:
                allowed = False
            except Exception as e:
                print(f"Could not check admin status : {e}")
                allowed = False
        elif message.sender_chat:  # Anonymous admins
            allowed = True
    if allowed:
        if not message.reply_to_message:
            await message.reply("Please Reply to a Media Message.")
            return
        elif message.reply_to_message.empty:
            await message.reply("Huh? Message has been Deleted I guess...")
            return
        elif message.reply_to_message.text:
            await message.reply("Can't upload text messages to telegraph")
            return
        await _send_result(message, await work_to_do(message.reply_to_message))
