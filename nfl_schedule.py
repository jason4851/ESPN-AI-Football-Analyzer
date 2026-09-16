"""
Fetches NFL game state (not started / in progress / final) per team, using ESPN's
PUBLIC scoreboard feed. This is a completely separate, unauthenticated endpoint from
the fantasy API - no league credentials involved, just public game data.
 
Used to figure out which players are actually "locked" (their game already started,
so ESPN itself won't let you move them) versus which are still changeable.
"""
import requests
 
# espn_api's Player.proTeam abbreviations occasionally differ from what ESPN's site
# API uses for the same team. Add mappings here if you spot a mismatch.
ABBREV_ALIASES = {
    "WAS": "WSH",
    "JAC": "JAX",
}
 
 
def _normalize(abbr):
    return ABBREV_ALIASES.get(abbr, abbr)
 
 
def get_schedule_state(week, year, seasontype=2, timeout=10):
    """Returns {team_abbr: {"state": "pre"|"in"|"post", "detail": str}} for the given week."""
    url = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
    params = {"week": week, "seasontype": seasontype, "year": year}
    resp = requests.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
 
    result = {}
    for event in data.get("events", []):
        for comp in event.get("competitions", []):
            status = comp.get("status", {}).get("type", {})
            state = status.get("state", "pre")
            detail = status.get("shortDetail", "")
            for competitor in comp.get("competitors", []):
                abbr = _normalize(competitor.get("team", {}).get("abbreviation", ""))
                if abbr:
                    result[abbr] = {"state": state, "detail": detail}
    return result
 
 
def is_locked(team_abbr, schedule_state):
    """True if this team's game has started or finished - player can't be moved anymore."""
    info = schedule_state.get(_normalize(team_abbr))
    if not info:
        return False  # unknown team/bye - don't block a valid swap over missing data
    return info["state"] in ("in", "post")
 
 
def is_bye_week(team_abbr, schedule_state):
    """True if this team has no game at all in the given week's schedule."""
    return _normalize(team_abbr) not in schedule_state
 
 
def game_detail(team_abbr, schedule_state):
    """Human-readable status string, e.g. 'Final' or '9/13 - 1:00 PM EDT'."""
    info = schedule_state.get(_normalize(team_abbr))
    return info["detail"] if info else "unknown"