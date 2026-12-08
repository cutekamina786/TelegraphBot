from TelegraphBot.database.users_sql import Users
from TelegraphBot.database import SESSION
from pyrogram import Client, filters
from pyrogram.types import Message

_known_users = set()  # skip the DB round-trip for users we already saved


@Client.on_message(~filters.edited & ~filters.service, group=1)
async def users_sql(_, msg: Message):
    if not msg.from_user:
        return
    user_id = int(msg.from_user.id)
    if user_id in _known_users:
        return
    try:
        q = SESSION.query(Users).get(user_id)
        if not q:
            SESSION.add(Users(user_id))
            SESSION.commit()
        _known_users.add(user_id)
    except Exception as e:
        SESSION.rollback()  # never leave the shared session in a failed state
        print(f"Could not save user {user_id}: {e}")
    finally:
        SESSION.close()
