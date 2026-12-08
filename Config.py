import os


ENVIRONMENT = bool(os.environ.get('ENVIRONMENT', False))

if ENVIRONMENT:
    try:
        API_ID = int(os.environ.get('API_ID', 0))
    except ValueError:
        raise Exception("Your API_ID is not a valid integer.")
    API_HASH = os.environ.get('API_HASH', None)
    BOT_TOKEN = os.environ.get('BOT_TOKEN', None)
    try:
        OWNER_ID = int(os.environ.get('OWNER_ID', 0))
    except ValueError:
        raise Exception("Your OWNER_ID is not a valid integer.")
    DATABASE_URL = os.environ.get('DATABASE_URL', None)
    if not DATABASE_URL:
        raise Exception("DATABASE_URL is missing.")
    MUST_JOIN = os.environ.get('MUST_JOIN', None)  # Optional
else:
    # Fill the Values
    API_ID = 22518279
    API_HASH = "61e5cc94bc5e6318643707054e54caf4"
    BOT_TOKEN = "9142444560:AAH-aHNiYq6k9fbUl2QwtGj423EapFGB6wI"
    DATABASE_URL = "postgresql://sobiya_user:gg5TOj5bev6HgphHWvtSGzozTba96bWJ@dpg-dcalea7lk1mc73an0ea0-a/sobiya"
    MUST_JOIN = "teamnawaab"
    OWNER_ID = 8909902924


# Sqlalchemy dropped support for the "postgres://" name (only the scheme prefix has to change).
# https://stackoverflow.com/questions/62688256/sqlalchemy-exc-nosuchmoduleerror-cant-load-plugin-sqlalchemy-dialectspostgre
# NOTE: a blind .replace("postgres", "postgresql") turns "postgresql://" into "postgresqlql://" and breaks the bot.
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

# MUST_JOIN is optional: None / empty -> disabled. "@username" -> "username". "-100123..." -> int chat id
if MUST_JOIN is not None:
    MUST_JOIN = str(MUST_JOIN).strip().lstrip("@")
    if not MUST_JOIN:
        MUST_JOIN = None
    elif MUST_JOIN.lstrip("-").isdigit():
        MUST_JOIN = int(MUST_JOIN)
