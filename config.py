"""
League configuration.

Fill these in with your own values. See README.md for how to find each one.
"""

LEAGUE_ID = 1636796393         # int - found in your ESPN league URL
YEAR = 2026                 # int - current season

# Only needed for PRIVATE leagues. Leave as empty strings "" if your league is public.
ESPN_S2 = ""                # long string cookie value
SWID = "{}"                   # cookie value, looks like {XXXXXXXX-XXXX-...}

# Your team name (exactly as it appears in ESPN), used to find "your" roster automatically.
MY_TEAM_NAME = "Jason's Big TDs"


OTHER_TEAM_NAMES = [
    "Koenigsek",
    "Blind Tism Bandits",
    "GuJew",
    "Keyshawn's Johnson",
    "Shortstack",
]

GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-3.6-flash"

GROQ_API_KEY = ""
GROQ_MODEL = "openai/gpt-oss-120b"
