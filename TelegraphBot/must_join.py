from pyrogram import Client, filters, StopPropagation
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message
from pyrogram.errors import ChatAdminRequired, UserNotParticipant
from Config import MUST_JOIN


async def _is_member(bot: Client, user_id: int) -> bool:
    """True if the user may continue. Fails open (True) when the check itself is impossible,
    so a wrong MUST_JOIN / missing admin rights never locks everybody out."""
    try:
        await bot.get_chat_member(MUST_JOIN, user_id)
        return True
    except UserNotParticipant:
        return False
    except ChatAdminRequired:
        print(f"I'm not admin in the MUST_JOIN chat : {MUST_JOIN} !")
        return True
    except Exception as e:
        print(f"MUST_JOIN check failed for {MUST_JOIN} : {e}")
        return True


async def _join_link(bot: Client):
    if isinstance(MUST_JOIN, str):  # username
        return "https://t.me/" + MUST_JOIN
    try:  # numeric chat id
        chat_info = await bot.get_chat(MUST_JOIN)
        return chat_info.invite_link or await bot.export_chat_invite_link(MUST_JOIN)
    except Exception:
        return None


@Client.on_message(~filters.edited & filters.incoming & filters.private, group=-1)
async def must_join_channel(bot: Client, msg: Message):
    if MUST_JOIN is None:  # Not Compulsory
        return
    if not msg.from_user:
        return
    if await _is_member(bot, msg.from_user.id):
        return
    link = await _join_link(bot)
    if link:
        await msg.reply(
            f"You must join [this channel]({link})",
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🍀💕", url=link)]
            ])
        )
    else:
        await msg.reply("You must join the channel first.")
    raise StopPropagation
