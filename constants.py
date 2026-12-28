import re

SCHEMA = "autos"

USERID = "currentUserId"
TOKEN = "currentToken"
PENDING_INVITE = "pendingInvite"

USERNAME_PATTERN = r"^[a-zA-Z0-9_.-]{3,30}$"
USERNAME_REGEX = re.compile(USERNAME_PATTERN)
COLOR_REGEX = re.compile(r"^#[0-9a-fA-F]{6}$")

DISPLAY_NAME_MAX = 40
HOUSEHOLD_NAME_MAX = 40
CAR_NAME_MAX = 30
NOTE_MAX = 120
INVITE_DAYS = 7
RESERVATION_KEEP_DAYS = 365  # danach gelöscht; steht so in der Datenschutzerklärung
