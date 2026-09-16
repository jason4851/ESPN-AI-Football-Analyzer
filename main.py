
"""
Fantasy Football Analyzer — ESPN edition
Run with: python main.py
 
A terminal tool for season-long decisions: lineup optimization,
waiver wire targets, trade evaluation, and matchup previews.
"""
 
from espn_api.football import League
import config
import nfl_schedule
 
BENCH_SLOTS = {"BE", "IR", "TAXI"}
 
 
def get_schedule_state_safe(week):
    """Fetches NFL game lock status; degrades gracefully (no lock awareness) on failure
    rather than crashing the whole tool over a schedule lookup."""
    try:
        return nfl_schedule.get_schedule_state(week, config.YEAR)
    except Exception as e:
        print(f"  [!] Couldn't fetch NFL schedule/lock info: {e} (continuing without lock awareness)")
        return {}
 
 
def connect():
    league = League(
        league_id=config.LEAGUE_ID,
        year=config.YEAR,
        espn_s2=config.ESPN_S2 or None,
        swid=config.SWID or None,
    )
    return league
 
 
def find_my_team(league):
    for team in league.teams:
        if team.team_name.strip().lower() == config.MY_TEAM_NAME.strip().lower():
            return team
    print(f"\n[!] Couldn't find a team named '{config.MY_TEAM_NAME}'. Your teams are:")
    for t in league.teams:
        print(f"    - {t.team_name}")
    raise SystemExit("Fix MY_TEAM_NAME in config.py and re-run.")
 
 
def player_projection(player, week):
    """Best-effort projected points for a given week."""
    stats = getattr(player, "stats", {}) or {}
    wk = stats.get(week, {})
    if isinstance(wk, dict) and wk.get("projected_points") is not None:
        return wk["projected_points"]
    return getattr(player, "projected_points", 0) or 0
 
 
def required_starting_slots(team):
    """Infer starting slots (non-bench) from the team's current roster layout."""
    slots = []
    for p in team.roster:
        slot = getattr(p, "lineupSlot", "BE")
        if slot not in BENCH_SLOTS:
            slots.append(slot)
    return slots
 
 
def optimize_lineup(team, week, schedule_state=None):
    """Returns (assigned, bench) where assigned is a LIST of (slot, player_or_None)
    tuples - not a dict - because leagues commonly have duplicate slot labels
    (e.g. two separate "RB" slots), which a dict would silently collapse.
 
    Respects real NFL game locks: any current starter whose game has already
    started/finished is left exactly where they are (ESPN wouldn't let you move
    them either way), and any bench player whose game has already started is
    excluded from being suggested as a replacement, since that move is no longer
    actually possible."""
    schedule_state = schedule_state or {}
    current = current_actual_lineup(team)
    all_players = sorted(team.roster, key=lambda p: player_projection(p, week), reverse=True)
 
    assigned = []
    used_players = set()
    open_slots = []
 
    # Locked current starters stay exactly where they are - not a "choice", just a fact.
    for slot, p in current:
        if nfl_schedule.is_locked(p.proTeam, schedule_state):
            assigned.append((slot, p))
            used_players.add(p.name)
        else:
            open_slots.append(slot)
 
    # Candidate pool for the still-open slots excludes anyone already locked into
    # their current spot (whether a locked starter above, or a locked bench player
    # who can no longer be moved into a starting slot).
    candidates = [
        p for p in all_players
        if p.name not in used_players and not nfl_schedule.is_locked(p.proTeam, schedule_state)
    ]
 
    # Fill most restrictive open slots first (fewest eligible players)
    slot_candidates = []
    for slot in open_slots:
        eligible = [p for p in candidates if slot in getattr(p, "eligibleSlots", [])]
        slot_candidates.append((slot, eligible))
    slot_candidates.sort(key=lambda x: len(x[1]))
 
    for slot, eligible in slot_candidates:
        pick = next((p for p in eligible if p.name not in used_players), None)
        assigned.append((slot, pick))
        if pick:
            used_players.add(pick.name)
 
    bench = [p for p in all_players if p.name not in used_players]
    return assigned, bench
 
 
def current_actual_lineup(team):
    """The lineup as it's actually set on ESPN right now (not the optimizer's suggestion)."""
    lineup = []
    for p in team.roster:
        slot = getattr(p, "lineupSlot", "BE")
        if slot not in BENCH_SLOTS:
            lineup.append((slot, p))
    return lineup
 
 
def cmd_lineup(league, team, week=None):
    is_preview = week is not None
    week = week or league.current_week
    schedule_state = get_schedule_state_safe(week)
    assigned, bench = optimize_lineup(team, week, schedule_state)
    total = 0
    label = f"Week {week} Preview" if is_preview else f"Suggested Starting Lineup — Week {week}"
    print(f"\n=== {label} ===")
    if is_preview:
        print("  (Nothing is locked yet for a future week - this is a full projection-based optimization.)")
    for slot, player in assigned:
        if player:
            proj = player_projection(player, week)
            total += proj
            flag = f" [{player.injuryStatus}]" if getattr(player, "injuryStatus", "ACTIVE") not in ("ACTIVE", None) else ""
            if nfl_schedule.is_locked(player.proTeam, schedule_state):
                flag += f" [LOCKED - {nfl_schedule.game_detail(player.proTeam, schedule_state)}]"
            elif schedule_state and nfl_schedule.is_bye_week(player.proTeam, schedule_state):
                flag += " [BYE WEEK]"
            print(f"  {slot:8s} {player.name:25s} ({player.proTeam})  proj: {proj:.1f}{flag}")
        else:
            print(f"  {slot:8s} -- EMPTY --")
    print(f"\n  Projected total: {total:.1f} pts")
    if is_preview and total == 0:
        print("  (All-zero projections usually mean ESPN hasn't published projections that far out yet - check back closer to the week.)")
 
    print("\n  Bench:")
    for p in sorted(bench, key=lambda p: player_projection(p, week), reverse=True):
        lock_flag = f" [LOCKED - {nfl_schedule.game_detail(p.proTeam, schedule_state)}]" if nfl_schedule.is_locked(p.proTeam, schedule_state) else ""
        if not lock_flag and schedule_state and nfl_schedule.is_bye_week(p.proTeam, schedule_state):
            lock_flag = " [BYE WEEK]"
        print(f"    {p.name:25s} ({p.position})  proj: {player_projection(p, week):.1f}{lock_flag}")
 
    # Check the waiver wire at each starting position for a meaningful upgrade
    # (only for starters that are still actually changeable - no point suggesting
    # an add for a slot that's already locked in)
    print("\n  Checking waivers for upgrades at each starting spot...")
    starters = [(slot, p) for slot, p in assigned if p and not nfl_schedule.is_locked(p.proTeam, schedule_state)]
    positions_needed = {p.position for _slot, p in starters}
    fa_by_position = {pos: league.free_agents(size=25, position=pos) for pos in positions_needed}
 
    any_upgrade = False
    for slot, p in starters:
        proj = player_projection(p, week)
        candidates = fa_by_position.get(p.position, [])
        better = [fa for fa in candidates if player_projection(fa, week) > proj + 3]
        if better:
            best = max(better, key=lambda fa: player_projection(fa, week))
            any_upgrade = True
            print(f"    {slot:8s} {p.name} ({proj:.1f}) — available: {best.name} projects "
                  f"{player_projection(best, week):.1f}. Consider an add/drop.")
    if not any_upgrade:
        print("    No clear upgrades available at any starting position right now.")
 
 
def cmd_improve(league, team):
    """Compares your ACTUAL current lineup to the optimal one and flags
    specific things to fix: bye/injury issues, better bench options,
    and waiver-wire upgrades at your weakest starting spots."""
    from collections import defaultdict
 
    week = league.current_week
    schedule_state = get_schedule_state_safe(week)
    current = current_actual_lineup(team)
    optimal, _bench = optimize_lineup(team, week, schedule_state)
 
    print(f"\n=== Lineup Improvement Suggestions — Week {week} ===")
    found_anything = False
 
    # 1. Flag byes / injuries among CURRENT starters
    for slot, p in current:
        proj = player_projection(p, week)
        status = getattr(p, "injuryStatus", "ACTIVE")
        locked = nfl_schedule.is_locked(p.proTeam, schedule_state)
        if status in ("OUT", "DOUBTFUL", "IR"):
            found_anything = True
            if locked:
                print(f"  ⚠  {p.name} ({slot}) is listed {status}, but their game already "
                      f"started/finished ({nfl_schedule.game_detail(p.proTeam, schedule_state)}) — "
                      f"they're locked, nothing to do here.")
            else:
                print(f"  ⚠  {p.name} ({slot}) is listed {status} — consider benching them.")
        elif proj == 0 and not locked:
            found_anything = True
            print(f"  ⚠  {p.name} ({slot}) has a 0 projection this week — check for a bye or no game.")
 
    # 2. Compare current starters vs. best available on your own roster, slot by slot
    current_by_slot = defaultdict(list)
    for slot, p in current:
        current_by_slot[slot].append(p)
    optimal_by_slot = defaultdict(list)
    for slot, p in optimal:
        if p:
            optimal_by_slot[slot].append(p)
 
    swaps = []
    for slot in set(current_by_slot) | set(optimal_by_slot):
        cur_players = sorted(current_by_slot.get(slot, []), key=lambda p: player_projection(p, week), reverse=True)
        opt_players = sorted(optimal_by_slot.get(slot, []), key=lambda p: player_projection(p, week), reverse=True)
        for cur_p, opt_p in zip(cur_players, opt_players):
            if cur_p.name != opt_p.name:
                delta = player_projection(opt_p, week) - player_projection(cur_p, week)
                if delta > 0.5:
                    swaps.append((slot, cur_p, opt_p, delta))
 
    if swaps:
        found_anything = True
        print("\n  Bench players projected higher than your current starters:")
        for slot, cur_p, opt_p, delta in sorted(swaps, key=lambda x: -x[3]):
            print(f"    {slot:8s} start {opt_p.name} ({player_projection(opt_p, week):.1f}) over "
                  f"{cur_p.name} ({player_projection(cur_p, week):.1f})  [+{delta:.1f} pts]")
 
    # 3. Check the waiver wire for upgrades at your weakest starting spots
    print("\n  Checking waivers for upgrades at your weakest starting spots...")
    changeable_current = [(slot, p) for slot, p in current if not nfl_schedule.is_locked(p.proTeam, schedule_state)]
    weakest = sorted(changeable_current, key=lambda x: player_projection(x[1], week))[:3]
    upgrade_found = False
    for slot, p in weakest:
        pos = p.position
        candidates = league.free_agents(size=50, position=pos)
        better = [fa for fa in candidates
                  if player_projection(fa, week) > player_projection(p, week) + 3
                  and not nfl_schedule.is_locked(fa.proTeam, schedule_state)]
        if better:
            best = max(better, key=lambda fa: player_projection(fa, week))
            upgrade_found = True
            found_anything = True
            print(f"    {p.name} ({slot}, proj {player_projection(p, week):.1f}) — "
                  f"{best.name} is available and projects {player_projection(best, week):.1f}. Consider an add/drop.")
    if not upgrade_found:
        print("    No clear waiver upgrades found at your weakest spots.")
 
    if not found_anything:
        print("\n  Nothing to flag — your current lineup looks solid for this week.")
 
 
def cmd_waivers(league):
    pos = input("Position filter (QB/RB/WR/TE/D/ST/K, blank for all): ").strip().upper() or None
    size = 15
    free_agents = league.free_agents(size=50, position=pos)
    week = league.current_week
    ranked = sorted(free_agents, key=lambda p: player_projection(p, week), reverse=True)[:size]
 
    print(f"\n=== Top Waiver Targets{' (' + pos + ')' if pos else ''} — Week {week} ===")
    for p in ranked:
        owned = getattr(p, "percent_owned", 0)
        print(f"  {p.name:25s} {p.position:4s} ({p.proTeam})  proj: {player_projection(p, week):5.1f}  owned: {owned:5.1f}%")
 
 
def cmd_trade(league):
    print("\n--- Trade Analyzer ---")
    print("Enter player names, comma-separated. Season-to-date total points is used as value.")
    side_a = [n.strip() for n in input("Players YOU give up: ").split(",") if n.strip()]
    side_b = [n.strip() for n in input("Players YOU receive: ").split(",") if n.strip()]
 
    all_players = {}
    for team in league.teams:
        for p in team.roster:
            all_players[p.name.lower()] = p
 
    def total_points(names):
        total = 0
        for n in names:
            p = all_players.get(n.lower())
            if p is None:
                print(f"  [!] Couldn't find player '{n}' on any roster — skipping.")
                continue
            total += getattr(p, "total_points", 0) or 0
        return total
 
    a_val = total_points(side_a)
    b_val = total_points(side_b)
 
    print(f"\n  You give up: {a_val:.1f} season pts")
    print(f"  You receive: {b_val:.1f} season pts")
    diff = b_val - a_val
    verdict = "roughly even" if abs(diff) < 10 else ("favors YOU" if diff > 0 else "favors THEM")
    print(f"  Net: {diff:+.1f} pts — trade {verdict}")
    print("  (Note: this is season-total production, not rest-of-season projection or positional need.)")
 
 
def cmd_matchup(league, team):
    week = league.current_week
    box_scores = league.box_scores(week)
    for box in box_scores:
        if box.home_team.team_name == team.team_name or box.away_team.team_name == team.team_name:
            is_home = box.home_team.team_name == team.team_name
            opp = box.away_team if is_home else box.home_team
            opp_proj = box.away_projected if is_home else box.home_projected
 
            current_total = sum(player_projection(p, week) for _slot, p in current_actual_lineup(team))
            schedule_state = get_schedule_state_safe(week)
            optimal, _bench = optimize_lineup(team, week, schedule_state)
            optimal_total = sum(player_projection(p, week) for _slot, p in optimal if p)
 
            print(f"\n=== Week {week} Matchup: {team.team_name} vs {opp.team_name} ===")
            print(f"  Opponent projected:              {opp_proj:.1f}")
            print(f"  You (current lineup) projected:  {current_total:.1f}")
            print(f"  You (optimal lineup) projected:  {optimal_total:.1f}")
 
            cur_diff = current_total - opp_proj
            opt_diff = optimal_total - opp_proj
            print(f"\n  With your CURRENT lineup: {'WIN' if cur_diff > 0 else 'LOSE'} by {abs(cur_diff):.1f}")
            print(f"  With the OPTIMAL lineup:  {'WIN' if opt_diff > 0 else 'LOSE'} by {abs(opt_diff):.1f}")
 
            gap = optimal_total - current_total
            if gap > 0.5:
                print(f"\n  Setting the optimal lineup would gain you {gap:.1f} points this week.")
                if cur_diff <= 0 < opt_diff:
                    print("  That swing could flip this matchup from a loss to a win — check option 2 for the specific swaps.")
            else:
                print("\n  Your current lineup is already close to optimal for this matchup.")
            return
    print("Couldn't find your matchup for this week (bye week?).")
 
 
def cmd_league_lineups(league):
    """Shows any team's (or every team's) current lineup and projected total for the week."""
    week = league.current_week
 
    print("\n  0. ALL teams")
    print(f"  1. {config.MY_TEAM_NAME} (you)")
    for i, name in enumerate(config.OTHER_TEAM_NAMES, start=2):
        print(f"  {i}. {name}")
 
    raw = input("\nPick team number(s), comma-separated (blank = ALL): ").strip()
 
    all_names = [config.MY_TEAM_NAME] + config.OTHER_TEAM_NAMES
 
    if not raw or raw == "0":
        teams = league.teams
    else:
        picked_names = []
        for tok in raw.split(","):
            tok = tok.strip()
            if not tok.isdigit():
                print(f"  [!] Skipping invalid entry '{tok}'.")
                continue
            idx = int(tok) - 1  # menu is 1-indexed (1 = you, 2+ = others)
            if 0 <= idx < len(all_names):
                picked_names.append(all_names[idx].strip().lower())
            else:
                print(f"  [!] No team at number {tok}.")
        teams = [t for t in league.teams if t.team_name.strip().lower() in picked_names]
        found_names = {t.team_name.strip().lower() for t in teams}
        for n in picked_names:
            if n not in found_names:
                print(f"  [!] '{n}' doesn't match any ESPN team name exactly — check config.py for typos.")
 
    if not teams:
        print("No matching teams found.")
        return
 
    schedule_state = get_schedule_state_safe(week)
    results = []
    for t in teams:
        total = 0
        issues = []
        for slot, p in current_actual_lineup(t):
            proj = player_projection(p, week)
            total += proj
            status = getattr(p, "injuryStatus", "ACTIVE")
            locked = nfl_schedule.is_locked(p.proTeam, schedule_state)
            if status in ("OUT", "DOUBTFUL", "IR"):
                lock_note = " [LOCKED, can't change]" if locked else ""
                issues.append(f"{p.name} ({slot}) — {status}{lock_note}")
            elif proj == 0 and not locked:
                issues.append(f"{p.name} ({slot}) — 0 proj, check for bye")
        results.append((t, total, issues))
 
    results.sort(key=lambda x: -x[1])
 
    print(f"\n=== Week {week} Lineup Check ===")
    for t, total, issues in results:
        tag = "  <- you" if t.team_name.strip().lower() == config.MY_TEAM_NAME.strip().lower() else ""
        print(f"\n  {t.team_name}: projected {total:.1f}{tag}")
        for issue in issues:
            print(f"    ⚠  {issue}")
        if not issues:
            print("    No injury/bye flags.")
 
 
def top_free_agents_by_position(league, week, schedule_state=None, positions=("QB", "RB", "WR", "TE", "D/ST", "K"), per_position=6):
    """Grabs a manageable slice of the waiver wire, grouped by position, for AI context.
    Excludes free agents whose game already started - they can't actually be added and
    started this week regardless of projection."""
    schedule_state = schedule_state or {}
    lines = []
    for pos in positions:
        agents = league.free_agents(size=25, position=pos)
        agents = [a for a in agents if not nfl_schedule.is_locked(a.proTeam, schedule_state)]
        ranked = sorted(agents, key=lambda p: player_projection(p, week), reverse=True)[:per_position]
        for p in ranked:
            owned = getattr(p, "percent_owned", 0)
            lines.append(f"  {pos}: {p.name} ({p.proTeam}) - projected {player_projection(p, week):.1f} pts, owned {owned:.0f}%")
    return lines
 
 
def build_lineup_summary(league, team, week):
    """Plain-text summary of the lineup situation, used as context for the AI review.
    Explicitly calls out where the optimizer's suggestion differs from the current
    lineup, since that's the specific thing we want a second opinion on."""
    from collections import defaultdict
 
    lines = []
    lines.append(f"Week {week} lineup for team '{team.team_name}'.\n")
 
    schedule_state = get_schedule_state_safe(week)
    current = current_actual_lineup(team)
    optimal, bench = optimize_lineup(team, week, schedule_state)
 
    lines.append("YOUR CURRENT (ACTUALLY SET) STARTERS:")
    for slot, p in current:
        status = getattr(p, "injuryStatus", "ACTIVE")
        proj = player_projection(p, week)
        lock_note = ""
        if nfl_schedule.is_locked(p.proTeam, schedule_state):
            lock_note = f" [LOCKED - game {nfl_schedule.game_detail(p.proTeam, schedule_state)}, cannot be moved]"
        lines.append(f"  {slot}: {p.name} ({p.position}, {p.proTeam}) - projected {proj:.1f} pts, status: {status}{lock_note}")
 
    # Match up current vs optimal by slot label (same logic as cmd_improve) to find swaps
    current_by_slot = defaultdict(list)
    for slot, p in current:
        current_by_slot[slot].append(p)
    optimal_by_slot = defaultdict(list)
    for slot, p in optimal:
        if p:
            optimal_by_slot[slot].append(p)
 
    swaps = []
    for slot in set(current_by_slot) | set(optimal_by_slot):
        cur_players = sorted(current_by_slot.get(slot, []), key=lambda p: player_projection(p, week), reverse=True)
        opt_players = sorted(optimal_by_slot.get(slot, []), key=lambda p: player_projection(p, week), reverse=True)
        for cur_p, opt_p in zip(cur_players, opt_players):
            if cur_p.name != opt_p.name:
                delta = player_projection(opt_p, week) - player_projection(cur_p, week)
                swaps.append((slot, cur_p, opt_p, delta))
 
    lines.append("\nOPTIMIZER'S PROPOSED CHANGES (this is what we want your opinion on):")
    if swaps:
        for slot, cur_p, opt_p, delta in sorted(swaps, key=lambda x: -x[3]):
            cur_status = getattr(cur_p, "injuryStatus", "ACTIVE")
            opt_status = getattr(opt_p, "injuryStatus", "ACTIVE")
            lines.append(
                f"  {slot}: bench {cur_p.name} ({player_projection(cur_p, week):.1f} pts, {cur_status}) "
                f"-> start {opt_p.name} ({player_projection(opt_p, week):.1f} pts, {opt_status})  [{delta:+.1f} pts]"
            )
    else:
        lines.append("  None — the optimizer agrees with your current starters.")
 
    lines.append("\nREST OF BENCH (not proposed as changes):")
    swapped_names = {cur_p.name for _s, cur_p, _o, _d in swaps} | {opt_p.name for _s, _c, opt_p, _d in swaps}
    for p in sorted(bench, key=lambda p: player_projection(p, week), reverse=True):
        if p.name not in swapped_names:
            status = getattr(p, "injuryStatus", "ACTIVE")
            proj = player_projection(p, week)
            lines.append(f"  {p.name} ({p.position}, {p.proTeam}) - projected {proj:.1f} pts, status: {status}")
 
    box_scores = league.box_scores(week)
    for box in box_scores:
        if box.home_team.team_name == team.team_name or box.away_team.team_name == team.team_name:
            is_home = box.home_team.team_name == team.team_name
            opp = box.away_team if is_home else box.home_team
            opp_proj = box.away_projected if is_home else box.home_projected
            lines.append(f"\nOPPONENT THIS WEEK: {opp.team_name}, projected {opp_proj:.1f} pts")
            break
 
    lines.append("\nTOP AVAILABLE FREE AGENTS (not on your roster, could be added):")
    lines.extend(top_free_agents_by_position(league, week, schedule_state))
 
    return "\n".join(lines)
 
 
def call_ollama(prompt):
    import ollama
    response = ollama.chat(
        model=config.OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return response["message"]["content"]
 
 
def call_groq(prompt):
    if not config.GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is empty in config.py — get a free key at console.groq.com")
    from groq import Groq
    client = Groq(api_key=config.GROQ_API_KEY)
    response = client.chat.completions.create(
        model=config.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content
 
 
def call_gemini(prompt):
    if not config.GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is empty in config.py — get a free key at aistudio.google.com")
    from google import genai
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    # Google recommends a Chat session (rather than direct Models.generate_content)
    # for automatic function-calling handling, even when no tools are passed.
    chat = client.chats.create(model=config.GEMINI_MODEL)
    response = chat.send_message(prompt)
    return response.text
 
 
def call_with_retries(call_fn, prompt, attempts=3):
    """Retries on transient server-side errors (5xx / connection issues), which are
    common blips on free-tier cloud APIs and not something the user can fix directly.
    Doesn't retry on things like missing/invalid API keys, since retrying won't help."""
    import time
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return call_fn(prompt)
        except Exception as e:
            last_error = e
            msg = str(e)
            transient = any(code in msg for code in ["500", "502", "503", "504", "INTERNAL", "UNAVAILABLE", "timeout", "Timeout"])
            if not transient or attempt == attempts:
                raise
            wait = 2 * attempt
            print(f"  [retry] Transient error (attempt {attempt}/{attempts}), retrying in {wait}s...")
            time.sleep(wait)
    raise last_error
 
 
def cmd_ai_review(league, team):
    """Sends the optimizer's proposed lineup changes to an AI model for a plain-language
    second opinion on each specific swap, plus any waiver-wire add/drop it thinks is worth
    considering that isn't already on your roster. This is a reasoning layer on top of the
    data your other options already computed — NOT a numeric optimizer, and not a source of
    new stats or injury news beyond what's already in your league data."""
    print("\nWhich AI provider?")
    print("  1. Groq (free cloud API, fast, Llama 3.3 70B — requires GROQ_API_KEY)")
    print("  2. Gemini (free cloud API, strongest reasoning — requires GEMINI_API_KEY)")
    choice = input("Pick 1-2: ").strip()
 
    provider_map = {
        "1": ("Groq", call_groq, config.GROQ_MODEL),
        "2": ("Gemini", call_gemini, config.GEMINI_MODEL),
    }
    if choice not in provider_map:
        print("Not a valid choice.")
        return
    provider_name, call_fn, model_name = provider_map[choice]
 
    week = league.current_week
    print(f"\nGathering Week {week} lineup data for review...")
    summary = build_lineup_summary(league, team, week)
 
    prompt = f"""You are a fantasy football assistant giving a second opinion on lineup CHANGES
proposed by a projection-based optimizer. You are NOT the source of truth on projections or
injury status - trust the data given below, don't invent stats or news you don't have.
 
Any player marked [LOCKED] has a game that has already started or finished - they CANNOT be
moved, benched, or replaced anymore regardless of projection or injury. Never suggest a swap
involving a locked player; if a starter is locked, just note there's nothing actionable there.
 
{summary}
 
For EACH proposed change listed above, give a one-line verdict: AGREE, DISAGREE, or CAUTION,
plus a short reason (matchup context, injury risk, recent role change, boom/bust profile, etc.
if you have a reasonable basis for it from the data given - otherwise just note it's a
straightforward projection-based call).
 
Then add:
- Any additional swap you'd consider that the optimizer didn't propose, using EITHER the
  "rest of bench" list OR the "top available free agents" list. Only suggest a free agent
  add if it's a clear upgrade over one of the current starters or bench players at that
  position - name the specific player you'd drop for the specific free agent you'd add.
- One sentence on how the matchup looks overall.
 
Keep it tight - bullet points, no long paragraphs."""
 
    print(f"Asking {provider_name} ({model_name}) for a second opinion...\n")
    try:
        result = call_with_retries(call_fn, prompt)
        print(f"=== AI Second Opinion ({provider_name}) ===")
        print(result)
    except Exception as e:
        msg = str(e)
        print(f"\n[!] {provider_name} request failed: {e}")
        if provider_name == "Ollama":
            print("    Make sure Ollama is running (`ollama serve`) and you've pulled the model")
            print(f"    (`ollama pull {config.OLLAMA_MODEL}`).")
        elif "API_KEY" in msg or "401" in msg or "403" in msg or "PERMISSION" in msg:
            print("    This looks like an API key problem — check config.py.")
        elif any(code in msg for code in ["500", "502", "503", "504", "INTERNAL", "UNAVAILABLE"]):
            print(f"    This is a server-side issue on {provider_name}'s end, not your setup.")
            print("    It's usually transient (this happens sometimes on free tiers) — try again in a minute.")
        elif "429" in msg or "RESOURCE_EXHAUSTED" in msg or "rate" in msg.lower():
            print(f"    Looks like you've hit {provider_name}'s free-tier rate limit — wait a bit and try again.")
        else:
            print("    Check your internet connection and config.py.")
 
 
def main():
    print("Connecting to your ESPN league...")
    league = connect()
    team = find_my_team(league)
    print(f"Connected. You are: {team.team_name}  |  Current week: {league.current_week}")
 
    menu = """
1. Suggested starting lineup (this week)
2. Improve my current lineup (fixes for THIS week specifically)
3. Waiver wire targets
4. Trade analyzer
5. This week's matchup preview (win/loss margin, current vs. optimal lineup)
6. Check other teams' lineups (projected totals, injury/bye flags)
7. AI second opinion + waiver suggestions (Ollama / Groq / Gemini)
8. Preview NEXT week's optimal lineup
9. Exit
"""
    while True:
        print(menu)
        choice = input("Choose an option: ").strip()
        if choice == "1":
            cmd_lineup(league, team)
        elif choice == "2":
            cmd_improve(league, team)
        elif choice == "3":
            cmd_waivers(league)
        elif choice == "4":
            cmd_trade(league)
        elif choice == "5":
            cmd_matchup(league, team)
        elif choice == "6":
            cmd_league_lineups(league)
        elif choice == "7":
            cmd_ai_review(league, team)
        elif choice == "8":
            cmd_lineup(league, team, week=league.current_week + 1)
        elif choice == "9":
            print("Good luck this week.")
            break
        else:
            print("Not a valid choice.")
 
 
if __name__ == "__main__":
    main()