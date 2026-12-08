from sqlalchemy import Column, BigInteger, inspect, text
from TelegraphBot.database import BASE, SESSION


class Users(BASE):
    __tablename__ = "users"
    __table_args__ = {'extend_existing': True}
    # Telegram user ids are bigger than 2^31 now (e.g. 8909902924), a 32 bit Integer overflows
    # ("integer out of range") and poisons the DB session -> must be BigInteger.
    user_id = Column(BigInteger, primary_key=True)

    def __init__(self, user_id):
        self.user_id = user_id

    def __repr__(self):
        return "<User ({})>".format(self.user_id)


Users.__table__.create(checkfirst=True)


def _upgrade_user_id_column():
    """Old databases already have users.user_id as INTEGER -> widen it to BIGINT (one time, safe to re-run)."""
    try:
        engine = BASE.metadata.bind
        if engine is None or engine.dialect.name != "postgresql":
            return
        for column in inspect(engine).get_columns("users"):
            if column["name"] == "user_id" and not isinstance(column["type"], BigInteger):
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE users ALTER COLUMN user_id TYPE BIGINT"))
                print("users.user_id upgraded to BIGINT")
                break
    except Exception as e:
        print(f"Could not upgrade users.user_id to BIGINT: {e}")


_upgrade_user_id_column()


def num_users():
    try:
        return SESSION.query(Users).count()
    finally:
        SESSION.close()
