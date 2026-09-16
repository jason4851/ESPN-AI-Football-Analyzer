"""
League configuration.

Fill these in with your own values. See README.md for how to find each one.
"""

LEAGUE_ID = 1636796393         # int - found in your ESPN league URL
YEAR = 2026                 # int - current season

# Only needed for PRIVATE leagues. Leave as empty strings "" if your league is public.
ESPN_S2 = "AEB4RMUVMA5oVJ5P8WrndyxSqSSI6YDSilGpgZkylYdpIjc2%2FIL7k2xyQR1YjRCUwrSC8MJUDPsljXgMzck1q9obi2Fn7Qnx6eutcfGICEs4QWNbeA9Es5cJSbeGJdpjeRsiHnpOKbqfcZ9RnY8UZXYwq70Q2qmRke8UbFuciPImURwESP2fYUac%2FJ7EkXW0WEMvTzWqkHGFLk8kQVt3E%2BM4imML8wM3pGj0pc%2Bx47TQw34kuDcwHe75oLzc1fXW9vEYKiTbVsrD50LxVN7hU60fUagLD6QA%2FOa%2FNB9%2FauCdxbS9IDLAGZeWPbF2PkAc0bODQZCmsFpvJP67jpV9Uwg1"                # long string cookie value
SWID = "{403A155C-42ED-401D-9764-AD1AAFFE7EFD}"                   # cookie value, looks like {XXXXXXXX-XXXX-...}

# Your team name (exactly as it appears in ESPN), used to find "your" roster automatically.
MY_TEAM_NAME = "Jason's Big TDs"


OTHER_TEAM_NAMES = [
    "Koenigsek",
    "Blind Tism Bandits",
    "GuJew",
    "Keyshawn's Johnson",
    "Shortstack",
]

GEMINI_API_KEY = "AQ.Ab8RN6IcGETXtsE28dXVsdoJgtKrprcPMsh2bVSFmY7CGQ0b_w"
GEMINI_MODEL = "gemini-3.6-flash"

GROQ_API_KEY = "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"
GROQ_MODEL = "openai/gpt-oss-120b"
