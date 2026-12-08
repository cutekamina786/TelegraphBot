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
    DATABASE_URL = DATABASE_URL.replace("postgres", "postgresql")  # Sqlalchemy dropped support for "postgres" name.
    # https://stackoverflow.com/questions/62688256/sqlalchemy-exc-nosuchmoduleerror-cant-load-plugin-sqlalchemy-dialectspostgre
    MUST_JOIN = os.environ.get('MUST_JOIN', None)
    if MUST_JOIN.startswith("@"):
        MUST_JOIN = MUST_JOIN.replace("@", "")
else:
    # Fill the Values
    API_ID = 22518279
    API_HASH = "61e5cc94bc5e6318643707054e54caf4"
    BOT_TOKEN = "9142444560:AAH-aHNiYq6k9fbUl2QwtGj423EapFGB6wI"
    DATABASE_URL = "postgresql://sobiya_user:gg5TOj5bev6HgphHWvtSGzozTba96bWJ@dpg-dcalea7lk1mc73an0ea0-a/sobiya"
    MUST_JOIN = "teamnawaab"
    OWNER_ID = 8909902924
