# 🍽️ DinePick — One Restaurant. One Decision. Done.

**A Telegram bot that kills restaurant decision fatigue.** Ask it where to eat, answer a few smart questions, and it picks exactly ONE restaurant in Pune with specific dish recommendations. No lists, no scrolling, no "you might also like."

> *"Give me one answer, not more options."*

Built as a personal tool — I use it with my wife to decide where to eat. Turns out, the hardest product problem in our house was choosing dinner.

---

## The Problem

Every evening, the same conversation:

**"Where should we eat?"** → Opens Zomato → 400 results → Filters → Still 80 results → Scrolls → Debates → 30 minutes later, orders from the same place anyway.

DinePick replaces that entire loop. It asks 8–10 targeted questions, queries real restaurant data, runs it through an LLM, and commits to **one pick** with specific dishes to order. If you don't like it, hit re-roll. That's it.

---

## How It Works

```
User starts bot
      ↓
Smart question flow (8–10 questions via inline buttons)
      ↓
Google Places API → fetches real restaurants matching criteria
      ↓
Claude API (Call 1) → picks ONE restaurant from results
      ↓
Claude API (Call 2) → extracts best dishes from Google reviews
      ↓
Output card with restaurant + dishes + Maps/Zomato/Swiggy links
      ↓
Optional: Add to Swiggy cart (via Swiggy MCP) or re-roll
```

---

## The Question Flow

The bot asks questions one at a time using inline keyboard buttons — no typing required (except for exclusions).

| # | Question | Why it matters |
|---|----------|---------------|
| 1 | Who's joining you? | Solo vs date vs group changes the vibe |
| 2 | What's the occasion? | Birthday ≠ casual weeknight |
| 3 | What's the vibe? | Comfort food vs adventurous vs healthy |
| 4 | Which cuisine? | Only asked if vibe = "specific cuisine" |
| 5 | Budget per person? | Maps to Google Places price levels |
| 6 | Dine-in or delivery? | Changes output card and actions |
| 7 | Dietary preference? | Pre-filled from past visits |
| 8 | How hungry are you? | Light cafe vs full meal |
| 9 | Specific craving? | Delivery only — free text option |
| 10 | Anything you DON'T want? | Negative constraints (e.g., "no Chinese, no pizza") |

---

## What You Get

### Dine-in Output
```
🍽️ TONIGHT'S PICK

Malaka Spice, Koregaon Park
⭐ 4.4 · 💰💰

Perfect for a cozy date night — the outdoor seating
and dim lighting set the mood right.

🥇 What to order:
• Nasi Goreng — their most raved-about dish across 200+ reviews
• Thai Green Curry — consistently praised for the coconut broth

[📍 Maps] [🍴 Zomato] [🛵 Swiggy]
[🎲 Try another]
```

### Delivery Output
Same card, but with: `[🛒 Add to Swiggy Cart]` via Swiggy MCP integration.

---

## Key Product Decisions

These aren't just technical choices — each one is a deliberate product tradeoff:

| Decision | What I chose | Why |
|----------|-------------|-----|
| **One pick, always** | Never show a list | The whole point is to eliminate choice paralysis |
| **Pune only** | No multi-city at launch | Depth > breadth. Get one city right first |
| **Telegram first** | Not a web app | Fastest path to real usage. No app install, no signup |
| **Unlimited re-rolls** | No limit on retries | Builds trust — user never feels stuck |
| **No auto-checkout** | User confirms manually | Trust boundary — bot should recommend, not transact |
| **Post-filter in Python** | Don't filter via API query | Filtering in the API query returns zero results for negative constraints |
| **Two Claude calls** | Separate pick + dish calls | Single prompt tried to do too much and gave generic dishes |
| **20-hour follow-up** | Nudge next day for rating | Captures feedback at the right moment, feeds back into history |

---

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Telegram    │────▶│   handlers.py    │────▶│   places.py     │
│  User Chat   │     │  Question Flow   │     │  Google Places   │
└─────────────┘     └──────────────────┘     │  API (New)       │
                            │                 └─────────────────┘
                            ▼                          │
                    ┌──────────────────┐               │
                    │  recommender.py  │◀──────────────┘
                    │  Claude API ×2   │
                    │  Pick + Dishes   │
                    └──────────────────┘
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
        ┌──────────┐ ┌──────────┐ ┌──────────────┐
        │ history  │ │ swiggy   │ │ Output Card  │
        │ .py      │ │ _mcp.py  │ │ + Deeplinks  │
        │ Memory   │ │ Cart Add │ │ Maps/Zomato  │
        └──────────┘ └──────────┘ └──────────────┘
```

---

## Tech Stack

| Layer | Choice | Why this |
|-------|--------|----------|
| Bot framework | python-telegram-bot 20.7 | Async, well-documented, inline keyboards |
| AI | Claude API (Sonnet) | Better at opinionated single picks than GPT |
| Restaurant data | Google Places API (New) | Real-time ratings, reviews, open hours |
| Delivery | Swiggy MCP | Direct cart addition via public MCP endpoint |
| History | JSON file (per user) | Good enough for MVP, no DB overhead |
| Hosting | Railway | Free tier, long polling, no webhook config |
| Dev tools | VS Code + Claude Code | Built the entire bot using AI-assisted coding |

---

## Smart Features

**🧠 Memory System** — Bot remembers your dietary preferences, past dishes (avoids repeating last 5), and blacklists restaurants you rated poorly for 30 days.

**🚫 Negative Constraints** — "No South Indian, no Chinese, no pizza" → parsed, split on commas, applied as both Python post-filter AND Claude prompt exclusions. Dual-layer filtering catches edge cases.

**📊 Follow-up Nudge** — 20 hours after a recommendation, the bot asks how dinner was. Ratings feed back into the history system. "Not great" = 30-day blacklist.

**🔄 Unlimited Re-rolls** — Don't like the pick? Hit "Try another." No limit. The bot picks from remaining results, never repeating.

---

## What I Learned Building This

**On APIs:**
- Zomato's public API is effectively dead for new developers (2025 onwards)
- Google Places API (New) uses POST + header auth, not GET + query param — docs are misleading
- Swiggy MCP is real, public, and works — launched January 2026

**On Product:**
- Filtering negative constraints via API query returns zero results — always post-filter in code
- Single Claude prompts that try to pick AND recommend dishes give generic results — split into two calls
- Telegram inline buttons can't change state after tap — use confirmation messages instead

**On Building:**
- Building for yourself first is the right approach — real usage drives real product decisions
- The hardest part wasn't the code, it was the product decisions (what to exclude matters more than what to include)

---

## Project Structure

```
dinepick-bot/
├── bot.py              # Entry point, initializes bot + job queue
├── handlers.py         # Full conversation flow (Q1→Q10 + output)
├── places.py           # Google Places API integration
├── recommender.py      # Claude API — restaurant pick + dish extraction
├── swiggy_mcp.py       # Swiggy MCP cart addition + deeplink fallback
├── history.py          # User preference memory system
├── config.py           # Environment variable loader + validation
├── .env.example        # Template for required API keys
├── requirements.txt    # Python dependencies
├── Procfile            # Railway deployment config
└── runtime.txt         # Python 3.11 runtime spec
```

---

## Run It Yourself

```bash
# Clone
git clone https://github.com/anirbanwork95-pm/dinepick.git
cd dinepick

# Set up environment
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

# Add your keys
cp .env.example .env
# Edit .env with your Telegram, Google Places, and Anthropic API keys

# Run
python bot.py
```

You'll need: a Telegram Bot Token (from @BotFather), a Google Places API key (Cloud Console), and an Anthropic API key.

---

## Cost at MVP Scale

| Service | Monthly Cost |
|---------|-------------|
| Google Places API | ~$0 (5,000 free calls/month) |
| Claude API | ~$0.002/session ($5 credit = 2,500+ sessions) |
| Railway hosting | Free tier |
| Telegram | Free |
| **Total** | **Effectively ₹0/month** |

---

## What's Next

- [ ] Web frontend (Next.js, mobile-first)
- [ ] WhatsApp share card for group decisions
- [ ] Expand to Mumbai after Pune validation
- [ ] Cuisine-specific prompt tuning (South Indian, Japanese, etc.)

---

## About

Built by **Anirban Banerjee** — Product Manager at Bajaj Finserv Health.
This is a personal project born out of genuine dinner-time frustration.

[LinkedIn](https://linkedin.com/in/anirban-banerjee95) · [Portfolio](https://anirban-banerjee-portfolio.vercel.app) · [Email](mailto:anirban.work95@gmail.com)
