# ESPN AI Football Analyzer

A terminal-based fantasy football assistant for ESPN leagues. It connects to your league, optimizes your lineup around real NFL game locks, scouts the waiver wire, evaluates trades, previews matchups, and can ask an LLM (Groq or Gemini) for a second opinion on the optimizer's suggestions.

## Features

- **Lineup optimizer**: Builds the highest-projected starting lineup from your roster, filling the most restrictive slots first. Handles leagues with duplicate slot labels (for example, two RB slots).
- **Game-lock awareness**: Players whose NFL games have already started or finished are treated as locked. They are never suggested as swaps, and locked starters stay where they are. If the NFL schedule lookup fails, the tool keeps running without lock awareness.
- **Lineup improvement checks**: Compares your actual ESPN lineup to the optimal one. It flags OUT, DOUBTFUL, and IR starters, zero-projection players (likely byes), and bench players projected above your starters.
- **Waiver wire targets**: Ranks free agents by projected points and ownership percentage, with an optional position filter.
- **Trade analyzer**: Compares the season-to-date points of the players you give up against the players you receive.
- **Matchup preview**: Shows your projected score against your opponent's, using both your current lineup and the optimal one. It also tells you whether setting the optimal lineup would flip a loss into a win.
- **League-wide lineup check**: Shows projected totals and injury or bye flags for your team, any other teams you pick, or the whole league.
- **Next-week preview**: Runs the optimizer on the upcoming week.
- **AI second opinion**: Sends the optimizer's proposed changes, your bench, top free agents, and your opponent's projection to an LLM. The LLM gives an AGREE, DISAGREE, or CAUTION verdict on each swap and suggests extra add/drop moves. Requests retry automatically on transient server errors.

## How It Works

```
ESPN Fantasy API ──► roster, projections, free agents, box scores ─┐
NFL schedule data ──► game lock / bye week state ──────────────────┤
                                                                   ▼
                                       Lineup optimizer + analysis commands
                                                                   │
                                           (optional) LLM second opinion
                                                                   ▼
                                                        Terminal output
```

The AI step is a reasoning layer on top of data the other commands already computed. It is not a numeric optimizer, and it does not supply new stats or injury news.

## Project Structure

```
ESPN-AI-Football-Analyzer/
├── main.py            # Interactive menu, optimizer, analysis commands, AI integration
├── config.py          # League credentials, team names, and API keys
├── nfl_schedule.py    # NFL schedule lookups: game locks, bye weeks, game details
└── requirements.txt   # Python dependencies
```

## Requirements

- Python 3.9+
- An ESPN Fantasy Football league
- Optional, for the AI second opinion: a free [Groq](https://console.groq.com) or [Google Gemini](https://aistudio.google.com) API key

## Installation

```bash
git clone https://github.com/jason4851/ESPN-AI-Football-Analyzer.git
cd ESPN-AI-Football-Analyzer
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Configuration

Edit `config.py` and fill in the following values:

| Setting | Description |
|---|---|
| `LEAGUE_ID` | Your ESPN league ID (the number in your league's URL) |
| `YEAR` | Season year |
| `ESPN_S2`, `SWID` | ESPN cookies, required for private leagues (leave empty for public leagues) |
| `MY_TEAM_NAME` | Your team name, matched exactly (case-insensitive) |
| `OTHER_TEAM_NAMES` | List of other team names, used by the league lineup check |
| `GROQ_API_KEY`, `GROQ_MODEL` | Groq key and model (for example, Llama 3.3 70B) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini key and model |

### Finding your ESPN cookies (private leagues)

1. Log in to ESPN Fantasy in your browser.
2. Open developer tools, then Application (Chrome) or Storage (Firefox), then Cookies.
3. Copy the values of `espn_s2` and `SWID` into `config.py`.

> **Keep your secrets private.** Do not commit real API keys or ESPN cookies to a public repository. Consider loading them from environment variables or adding `config.py` to `.gitignore`.

## Usage

```bash
python main.py
```

You'll see this menu:

```
1. Suggested starting lineup (this week)
2. Improve my current lineup (fixes for THIS week specifically)
3. Waiver wire targets
4. Trade analyzer
5. This week's matchup preview (win/loss margin, current vs. optimal lineup)
6. Check other teams' lineups (projected totals, injury/bye flags)
7. AI second opinion + waiver suggestions
8. Preview NEXT week's optimal lineup
9. Exit
```

### Example: lineup output

```
=== Suggested Starting Lineup — Week 12 ===
  QB       Player Name               (TEAM) proj: 21.4
  RB       Player Name               (TEAM) proj: 15.2 [LOCKED - game in progress]
  ...
  Projected total: 118.6 pts
```

### Tips

- **Trade analyzer**: Enter player names comma-separated. Value is based on season-total points, not rest-of-season projections or positional need.
- **Future weeks**: ESPN often hasn't published projections far ahead. All-zero projections in the preview usually mean you should check back closer to the week.
- **AI review**: Pick a provider (Groq or Gemini) when prompted. If you hit a rate limit or server error, wait a minute and retry.

## Limitations

- Projections come from ESPN. The tool trusts them and does not model matchups, weather, or injuries beyond the status ESPN reports.
- The trade analyzer uses historical production, not future value.
- The waiver upgrade check flags free agents projected more than 3 points above a starter.

## Built With

- [espn-api](https://github.com/cwendt94/espn-api) for ESPN Fantasy data
- [Groq](https://groq.com) and [Google Gemini](https://ai.google.dev) for AI analysis
- Python standard library for the CLI

## Disclaimer

This project is not affiliated with or endorsed by ESPN. It uses ESPN's unofficial fantasy API, which may change without notice.
