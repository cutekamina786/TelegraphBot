from pyrogram import Client
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from Data import Data
from TelegraphBot.database.chats_sql import Chats
from TelegraphBot.database import SESSION
from pyrogram.errors import UserNotParticipant

tick = "✅"
cross = "❌"


async def _set_usage(bot: Client, callback_query: CallbackQuery, value: str):
    """value: "Everyone" or "Admins Only" (group settings buttons)."""
    user_id = callback_query.from_user.id
    chat_id = callback_query.message.chat.id
    message_id = callback_query.message.message_id
    try:
        chat_user = await bot.get_chat_member(chat_id, user_id)
    except UserNotParticipant:
        await callback_query.answer()
        return
    if chat_user.status not in ["creator", "administrator"]:
        await callback_query.answer("Only admins can change settings.", show_alert=True)
        return

    try:
        q = SESSION.query(Chats).get(chat_id)
        if not q:  # chat was not saved yet
            q = Chats(chat_id, callback_query.message.chat.username, "Everyone")
            SESSION.add(q)
        if q.allow_usage == value:
            already = True
        else:
            already = False
            q.allow_usage = value
        SESSION.commit()
    except Exception as e:
        SESSION.rollback()
        print(f"Could not update settings of {chat_id}: {e}")
        await callback_query.answer("Something went wrong, try again.", show_alert=True)
        return
    finally:
        SESSION.close()

    if already:
        await callback_query.answer(
            "Already set to EVERYONE" if value == "Everyone" else "Already set to ADMINS ONLY",
            show_alert=True,
        )
        return
    everyone = tick if value == "Everyone" else cross
    admins_only = tick if value == "Admins Only" else cross
    await bot.edit_message_reply_markup(
        chat_id=chat_id,
        message_id=message_id,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton(f"Allow Usage : Everyone {everyone}", callback_data="everyone")],
            [InlineKeyboardButton(f"Allow Usage : Admins Only {admins_only}", callback_data="admins_only")]
        ]),
    )
    await callback_query.answer()  # stops the loading spinner on the button


# Callbacks
@Client.on_callback_query()
async def _callbacks(bot: Client, callback_query: CallbackQuery):
    data = (callback_query.data or "").lower()
    if data == "home":
        user = await bot.get_me()
        mention = user["mention"]
        chat_id = callback_query.from_user.id
        message_id = callback_query.message.message_id
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=Data.START.format(callback_query.from_user.mention, mention),
            reply_markup=InlineKeyboardMarkup(Data.buttons),
        )
    elif data == "about":
        chat_id = callback_query.from_user.id
        message_id = callback_query.message.message_id
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=Data.ABOUT,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup(Data.home_buttons),
        )
    elif data == "close":
        chat_id = callback_query.from_user.id
        message_ids = [callback_query.message.message_id]
        if callback_query.message.reply_to_message:  # the user's own command message (if any)
            message_ids.append(callback_query.message.reply_to_message.message_id)
        try:
            await bot.delete_messages(chat_id, message_ids)
        except Exception:
            # the user's message can't always be deleted (e.g. too old) -> at least remove ours
            await bot.delete_messages(chat_id, callback_query.message.message_id)
    elif data == "everyone":
        await _set_usage(bot, callback_query, "Everyone")
    elif data == "admins_only":
        await _set_usage(bot, callback_query, "Admins Only")
