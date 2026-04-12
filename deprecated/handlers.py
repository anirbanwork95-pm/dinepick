import json
import logging
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

from history import (
    add_feedback,
    add_soft_blacklist,
    get_user_history,
    get_past_restaurants,
    save_dietary_pref,
    save_dish_choice,
)
from places import get_restaurants
from recommender import get_recommendation, parse_exclusions
from swiggy_mcp import add_to_cart

logger = logging.getLogger(__name__)

QUESTION_1 = 1
QUESTION_OCCASION = 2
QUESTION_2 = 3
QUESTION_AVOID = 11
QUESTION_3 = 4
QUESTION_DIETARY = 5
QUESTION_HUNGER = 6
QUESTION_4 = 7
QUESTION_CRAVING = 8
QUESTION_CRAVING_TEXT = 9
RESULT = 10

Q1_OPTIONS = [
    "Just the two of us 💑",
    "Friends group 👥",
    "Solo 🧍",
]
Q2_OPTIONS = [
    "Comfort food 🍛",
    "Try something new 🌍",
    "Healthy 🥗",
    "Indulgent 🍔",
    "Quick bite ⚡",
]
Q3_OPTIONS = [
    "Under ₹500 💸",
    "₹500–1500 💳",
    "₹1500+ 💎",
]
Q4_OPTIONS = [
    "Dine-in 🍽️",
    "Delivery 🛵",
]
OCCASION_OPTIONS = [
    "Casual dinner 🍽️",
    "Date night 💕",
    "Celebration 🎊",
    "Quick meal ⚡",
    "Just hungry 😄",
]
DIETARY_OPTIONS = [
    "No preference 🤷",
    "Vegetarian 🥦",
    "Jain 🙏",
    "High protein 💪",
    "Low calorie 🌿",
    "Gluten free 🌾",
]
HUNGER_OPTIONS = [
    "Light — snacks 🍿",
    "Moderate — proper meal 🍱",
    "Starving — go big 🤤",
]
CRAVING_OPTIONS = [
    "Surprise me 🎲",
    "Biryani 🍚",
    "Pizza 🍕",
    "Burger 🍔",
    "Rolls 🌯",
    "Pasta 🍝",
    "Dal Chawal 🍛",
    "Something else ✍️",
]
RETRY_BUTTON = "Try another 🎲"


def build_keyboard(options, row_width=1):
    keyboard = []
    for i in range(0, len(options), row_width):
        row = [InlineKeyboardButton(text, callback_data=text) for text in options[i : i + row_width]]
        keyboard.append(row)
    return InlineKeyboardMarkup(keyboard)


def _get_sender(source):
    return source.message if hasattr(source, "message") else source


def _get_chat_id(source):
    sender = _get_sender(source)
    return sender.chat.id if hasattr(sender.chat, "id") else sender.chat_id


RATINGS_FILE = Path(__file__).parent / "ratings.json"


def _append_rating(user_id, restaurant, rating):
    data = []
    if RATINGS_FILE.exists():
        try:
            with RATINGS_FILE.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            data = []
    data.append(
        {
            "chat_id": int(user_id),
            "restaurant": restaurant,
            "rating": rating,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }
    )
    with RATINGS_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


async def start(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["current_state"] = QUESTION_1
    keyboard = build_keyboard(Q1_OPTIONS)
    await update.message.reply_text(
        """Hey! 👋 I'm *DinePick*.

I'll tell you exactly where to eat in Pune tonight.
No scrolling. No debating. One great pick. 🍽️

Ready? Let's go 👇""",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard,
    )
    return QUESTION_1


async def ask_vibe(update_or_query, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["vibe"] = None
    context.user_data["budget"] = None
    context.user_data["dine_in"] = None
    context.user_data["current_state"] = QUESTION_2

    sender = _get_sender(update_or_query)
    await sender.reply_text(
        "Hmm, nothing's open matching that right now in Pune 😕\nWant to try a different vibe or budget?",
        reply_markup=build_keyboard(Q2_OPTIONS),
    )
    return QUESTION_2


async def free_text(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    current_state = context.user_data.get("current_state", QUESTION_1)
    if current_state == QUESTION_CRAVING_TEXT and update.message:
        context.user_data["craving"] = update.message.text.strip()
        context.user_data["current_state"] = QUESTION_AVOID
        await update.message.reply_text(
            "Anything you DON'T want tonight? 🚫\n(e.g. South Indian, spicy, Chinese, pizza)\nType it below or tap Skip",
            reply_markup=build_keyboard(["Skip — no restrictions 👍"]),
        )
        return QUESTION_AVOID

    if current_state == QUESTION_AVOID and update.message:
        return await _handle_exclusion_text(update.message.text.strip(), update.message, context)

    await update.message.reply_text("Just tap one of the options above 👆")
    return current_state


async def q1(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["party"] = query.data
    context.user_data["current_state"] = QUESTION_OCCASION
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text("What's the occasion? 🎉", reply_markup=build_keyboard(OCCASION_OPTIONS))
    return QUESTION_OCCASION


async def q_occasion(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["occasion"] = query.data
    context.user_data["current_state"] = QUESTION_2
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text("What's the vibe?", reply_markup=build_keyboard(Q2_OPTIONS))
    return QUESTION_2


async def q2(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["vibe"] = query.data
    context.user_data["current_state"] = QUESTION_3
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text("What's your budget? (per person)", reply_markup=build_keyboard(Q3_OPTIONS))
    return QUESTION_3


async def q3(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["budget"] = query.data
    context.user_data["current_state"] = QUESTION_DIETARY
    await query.message.reply_text(f"Got it! ✅ {query.data}")

    user_id = query.from_user.id
    saved_dietary = get_user_history(user_id).get("dietary_pref")
    if saved_dietary:
        await query.message.reply_text(
            f"Last time you chose: {saved_dietary} — same today?",
            reply_markup=build_keyboard(["Yes, same ✅", "Let me pick 🔄"]),
        )
        return QUESTION_DIETARY

    await query.message.reply_text("Any dietary preference? 🥗", reply_markup=build_keyboard(DIETARY_OPTIONS))
    return QUESTION_DIETARY


async def q_dietary(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if query.data == "Yes, same ✅":
        dietary = get_user_history(user_id).get("dietary_pref")
        context.user_data["dietary"] = dietary
        if dietary:
            save_dietary_pref(user_id, dietary)
        context.user_data["current_state"] = QUESTION_HUNGER
        await query.message.reply_text(f"Got it! ✅ {dietary}")
        await query.message.reply_text("How hungry are you? 🍽️", reply_markup=build_keyboard(HUNGER_OPTIONS))
        return QUESTION_HUNGER
    if query.data == "Let me pick 🔄":
        await query.message.reply_text("Any dietary preference? 🥗", reply_markup=build_keyboard(DIETARY_OPTIONS))
        return QUESTION_DIETARY

    context.user_data["dietary"] = query.data
    save_dietary_pref(user_id, query.data)
    context.user_data["current_state"] = QUESTION_HUNGER
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text("How hungry are you? 🍽️", reply_markup=build_keyboard(HUNGER_OPTIONS))
    return QUESTION_HUNGER


async def q_hunger(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["hunger"] = query.data
    context.user_data["current_state"] = QUESTION_4
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text("Dine-in or delivery?", reply_markup=build_keyboard(Q4_OPTIONS))
    return QUESTION_4


async def q4(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["dine_in"] = query.data == "Dine-in 🍽️"
    await query.message.reply_text(f"Got it! ✅ {query.data}")

    if not context.user_data["dine_in"]:
        context.user_data["current_state"] = QUESTION_CRAVING
        await query.message.reply_text("Any specific craving? 🤤", reply_markup=build_keyboard(CRAVING_OPTIONS))
        return QUESTION_CRAVING

    context.user_data["current_state"] = QUESTION_AVOID
    await query.message.reply_text(
        "Anything you DON'T want tonight? 🚫\n(e.g. South Indian, spicy, Chinese, pizza)\nType it below or tap Skip",
        reply_markup=build_keyboard(["Skip — no restrictions 👍"]),
    )
    return QUESTION_AVOID


async def q_craving(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "Something else ✍️":
        context.user_data["current_state"] = QUESTION_CRAVING_TEXT
        await query.message.reply_text("Tell me what you're craving:")
        return QUESTION_CRAVING_TEXT

    context.user_data["craving"] = query.data
    context.user_data["current_state"] = QUESTION_AVOID
    await query.message.reply_text(f"Got it! ✅ {query.data}")
    await query.message.reply_text(
        "Anything you DON'T want tonight? 🚫\n(e.g. South Indian, spicy, Chinese, pizza)\nType it below or tap Skip",
        reply_markup=build_keyboard(["Skip — no restrictions 👍"]),
    )
    return QUESTION_AVOID


async def q_avoid(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles the Skip button on the exclusion question."""
    query = update.callback_query
    await query.answer()
    context.user_data["exclusions"] = []
    context.user_data["current_state"] = RESULT
    await context.bot.send_chat_action(chat_id=query.message.chat_id, action="typing")
    context.user_data["candidate_index"] = 0
    return await _send_recommendation(query, context)


async def _handle_exclusion_text(text: str, sender, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Parse free-text exclusion via Claude, store, then proceed to recommendation."""
    await sender.reply_text("Got it — filtering that out... 🚫")
    parsed = parse_exclusions(text)
    context.user_data["exclusions"] = parsed
    context.user_data["current_state"] = RESULT
    context.user_data["candidate_index"] = 0
    return await _send_recommendation(sender, context)


async def skip_exclusion(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """/skip command — advances past the exclusion free-text question."""
    current_state = context.user_data.get("current_state")
    if current_state == QUESTION_AVOID:
        context.user_data["exclusions"] = []
        context.user_data["current_state"] = RESULT
        context.user_data["candidate_index"] = 0
        return await _send_recommendation(update, context)
    await update.message.reply_text("Nothing to skip right now.")
    return current_state or RESULT


async def reroll(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data["candidate_index"] = context.user_data.get("candidate_index", 0) + 1
    await context.bot.send_chat_action(chat_id=query.message.chat_id, action="typing")
    return await _send_recommendation(query, context)


async def _send_recommendation(query, context: ContextTypes.DEFAULT_TYPE) -> int:
    exclusions = context.user_data.get("exclusions") or []
    user_prefs = {
        "party": context.user_data.get("party"),
        "occasion": context.user_data.get("occasion"),
        "vibe": context.user_data.get("vibe"),
        "budget": context.user_data.get("budget"),
        "dietary": context.user_data.get("dietary"),
        "hunger": context.user_data.get("hunger"),
        "mode": "Dine-in" if context.user_data.get("dine_in") else "Delivery",
        "craving": context.user_data.get("craving"),
        "exclusions": exclusions,
    }

    candidates = context.user_data.get("candidates")
    index = context.user_data.get("candidate_index", 0)

    sender = _get_sender(query)

    def _apply_exclusions(places: list) -> list:
        if not exclusions:
            return places
        excl_lower = [e.lower() for e in exclusions]
        return [
            r for r in places
            if not any(
                excl in r.get("displayName", {}).get("text", "").lower() or
                excl in r.get("formattedAddress", "").lower()
                for excl in excl_lower
            )
        ]

    if not candidates or index >= len(candidates):
        try:
            raw = await get_restaurants(
                vibe=user_prefs["vibe"],
                budget=user_prefs["budget"],
                party=user_prefs["party"],
                dine_in=context.user_data.get("dine_in", True),
                dietary=context.user_data.get("dietary"),
                craving=user_prefs.get("craving"),
            )
        except Exception as exc:
            logger.exception("Places API error")
            await sender.reply_text("Something went wrong on my end. Try again!")
            return RESULT

        if not raw:
            await sender.reply_text(
                "You've seen everything open right now in Pune! Try changing the vibe or budget 😄",
                reply_markup=build_keyboard(Q2_OPTIONS),
            )
            return QUESTION_2

        candidates = _apply_exclusions(raw)
        if not candidates and exclusions:
            context.user_data["candidates_raw"] = raw
            excl_str = ", ".join(exclusions)
            await sender.reply_text(
                f"Nothing left after removing {excl_str} 😅\nWant to relax the restriction?",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Yes, show me anyway 🔄", callback_data="ignore_exclusions")],
                    [InlineKeyboardButton("Change answer ✏️", callback_data="redo_exclusions")],
                ]),
            )
            return RESULT

        context.user_data["candidates"] = candidates
        context.user_data["candidate_index"] = 0
        index = 0

    user_id = query.from_user.id if hasattr(query, "from_user") else query.effective_user.id
    past_restaurants = [name.lower() for name in get_past_restaurants(user_id)]
    filtered = [c for c in candidates if c.get("displayName", {}).get("text", "").lower() not in past_restaurants]
    if filtered:
        candidates = filtered
        context.user_data["candidates"] = candidates
        index = min(index, len(candidates) - 1)
    else:
        try:
            raw = await get_restaurants(
                vibe=user_prefs["vibe"],
                budget=user_prefs["budget"],
                party=user_prefs["party"],
                dine_in=context.user_data.get("dine_in", True),
                dietary=context.user_data.get("dietary"),
                craving=user_prefs.get("craving"),
            )
        except Exception as exc:
            logger.exception("Places API error")
            await sender.reply_text("Something went wrong on my end. Try again!")
            return RESULT
        if not raw:
            await sender.reply_text(
                "You've seen everything open right now in Pune! Try changing the vibe or budget 😄",
                reply_markup=build_keyboard(Q2_OPTIONS),
            )
            return QUESTION_2
        candidates = _apply_exclusions(raw)
        if not candidates and exclusions:
            context.user_data["candidates_raw"] = raw
            excl_str = ", ".join(exclusions)
            await sender.reply_text(
                f"Nothing left after removing {excl_str} 😅\nWant to relax the restriction?",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Yes, show me anyway 🔄", callback_data="ignore_exclusions")],
                    [InlineKeyboardButton("Change answer ✏️", callback_data="redo_exclusions")],
                ]),
            )
            return RESULT
        context.user_data["candidates"] = candidates
        context.user_data["candidate_index"] = 0
        index = 0

    context.user_data["candidates"] = candidates
    current = candidates[index]

    try:
        user_id = query.from_user.id if hasattr(query, "from_user") else query.effective_user.id
        recommendation = await get_recommendation([current], user_prefs, user_id=user_id)
    except Exception as exc:
        logger.exception("Claude recommendation error")
        await sender.reply_text("I'm having a moment 😅 Try again shortly.")
        return RESULT

    if recommendation.get("pick", "").upper() == "NONE":
        await sender.reply_text(
            "Hmm, everything nearby matches what you want to avoid 😅\nWant to relax the restriction?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Yes, show me anyway 🔄", callback_data="ignore_exclusions")],
                [InlineKeyboardButton("Change my answer ✏️", callback_data="redo_exclusions")],
            ]),
        )
        return RESULT

    name = recommendation.get("pick") or current.get("displayName", {}).get("text", "Unknown")
    address = current.get("formattedAddress", "Pune")
    area = recommendation.get("area") or (address.split(",")[1].strip() if "," in address else "Pune")
    rating = recommendation.get("rating") or str(current.get("rating", "N/A"))
    price_level = current.get("priceLevel", "N/A")
    price_emoji = {
        "PRICE_LEVEL_INEXPENSIVE": "💸",
        "PRICE_LEVEL_MODERATE": "💳",
        "PRICE_LEVEL_EXPENSIVE": "💎",
        "PRICE_LEVEL_VERY_EXPENSIVE": "👑",
    }.get(price_level, "💳")
    dish1 = recommendation.get("dish1") or "Chef's choice"
    reason1 = recommendation.get("reason1", "A strong recommendation.")
    dish2 = recommendation.get("dish2") or "Try the house special"
    reason2 = recommendation.get("reason2", "A great second option.")

    name_encoded = quote(f"{name} {area} Pune")
    maps_url = f"https://www.google.com/maps/search/{name_encoded}"
    swiggy_url = f"https://www.swiggy.com/search?query={quote(name)}"
    zomato_url = f"https://www.zomato.com/pune/restaurants?q={quote(name)}"

    if context.user_data.get("dine_in"):
        buttons = [
            [
                InlineKeyboardButton("📍 Maps", url=maps_url),
                InlineKeyboardButton("🛵 Swiggy", url=swiggy_url),
                InlineKeyboardButton("🍴 Zomato", url=zomato_url),
            ],
            [InlineKeyboardButton(RETRY_BUTTON, callback_data="try_another")],
        ]
    else:
        buttons = [
            [InlineKeyboardButton("🛒 Add to Swiggy Cart", callback_data="add_to_swiggy")],
            [InlineKeyboardButton(RETRY_BUTTON, callback_data="try_another")],
        ]

    reply_markup = InlineKeyboardMarkup(buttons)
    card = (
        f"🍽️ *TONIGHT'S PICK*\n\n"
        f"*{name}*, {area}\n"
        f"⭐ {rating} · {price_emoji}\n\n"
        f"_{recommendation.get('reason', 'A strong Pune pick for your mood.')}_\n\n"
        f"🥇 *What to order:*\n"
        f"- *{dish1}* — {reason1}\n"
        f"- *{dish2}* — {reason2}"
    )

    await sender.reply_text(card, parse_mode=ParseMode.MARKDOWN, reply_markup=reply_markup)

    save_dish_choice(user_id, dish1, name)
    context.user_data["last_recommendation"] = {"restaurant": name, "dish1": dish1}
    chat_id = _get_chat_id(query)
    context.job_queue.run_once(
        send_followup,
        when=72000,
        chat_id=chat_id,
        data={"restaurant": name, "user_id": user_id},
    )
    return RESULT


async def handle_add_to_swiggy(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    recommendation = context.user_data.get("last_recommendation", {})
    restaurant = recommendation.get("restaurant")
    dish = recommendation.get("dish1")

    if not restaurant or not dish:
        await query.message.reply_text(
            "I couldn't find the last recommendation. Try another pick and then add it to the Swiggy cart.",
        )
        return RESULT

    cart_url = await add_to_cart(restaurant, dish)
    await query.message.reply_text(
        f"✅ Added *{dish}* from *{restaurant}* to your Swiggy cart. Open it here:\n{cart_url}",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("Open Swiggy cart", url=cart_url)]],
        ),
    )
    return RESULT


async def handle_followup_response(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    last_recommendation = context.user_data.get("last_recommendation", {})
    restaurant = last_recommendation.get("restaurant", "this place")

    if query.data == "followup_yes":
        add_feedback(user_id, restaurant, "positive")
        await query.message.reply_text(
            "Awesome! Glad it worked out. I’ll keep your taste in mind for next time.",
        )
        return RESULT

    if query.data == "followup_no":
        add_feedback(user_id, restaurant, "negative")
        add_soft_blacklist(user_id, restaurant)
        await query.message.reply_text(
            "Got it. I won't recommend that place again for a while. Want another suggestion?",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(RETRY_BUTTON, callback_data="try_another")]]),
        )
        return RESULT

    return RESULT


async def send_followup(context: ContextTypes.DEFAULT_TYPE) -> None:
    job = context.job
    data = job.data or {}
    restaurant = data.get("restaurant", "your last pick")

    buttons = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("Loved it! ❤️", callback_data="followup_yes")],
            [InlineKeyboardButton("Not this time ❌", callback_data="followup_no")],
            [InlineKeyboardButton(RETRY_BUTTON, callback_data="try_another")],
        ]
    )

    await context.bot.send_message(
        chat_id=job.chat_id,
        text=(
            f"How did *{restaurant}* turn out?\n"
            "If you want, I can send another recommendation now."
        ),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=buttons,
    )


async def handle_exclusion_override(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "ignore_exclusions":
        context.user_data["exclusions"] = []
        raw = context.user_data.pop("candidates_raw", None)
        if raw:
            context.user_data["candidates"] = raw
        context.user_data["candidate_index"] = 0
        await context.bot.send_chat_action(chat_id=query.message.chat_id, action="typing")
        return await _send_recommendation(query, context)
    # redo_exclusions — ask the question again
    context.user_data["current_state"] = QUESTION_AVOID
    await query.message.reply_text(
        "What would you like to avoid? 🚫\n(e.g. South Indian, spicy, Chinese, pizza)\nType it below or tap Skip",
        reply_markup=build_keyboard(["Skip — no restrictions 👍"]),
    )
    return QUESTION_AVOID


async def cancel(update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("No worries! Come back when you're hungry 🍽️")
    return ConversationHandler.END


def get_conversation_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            QUESTION_1: [
                CallbackQueryHandler(q1, pattern="^(Just the two of us 💑|Friends group 👥|Solo 🧍)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_OCCASION: [
                CallbackQueryHandler(q_occasion, pattern="^(Casual dinner 🍽️|Date night 💕|Celebration 🎊|Quick meal ⚡|Just hungry 😄)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_2: [
                CallbackQueryHandler(q2, pattern="^(Comfort food 🍛|Try something new 🌍|Healthy 🥗|Indulgent 🍔|Quick bite ⚡)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_3: [
                CallbackQueryHandler(q3, pattern=r"^(Under ₹500 💸|₹500–1500 💳|₹1500\+ 💎)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_DIETARY: [
                CallbackQueryHandler(
                    q_dietary,
                    pattern=r"^(No preference 🤷|Vegetarian 🥦|Jain 🙏|High protein 💪|Low calorie 🌿|Gluten free 🌾|Yes, same ✅|Let me pick 🔄)$",
                ),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_HUNGER: [
                CallbackQueryHandler(q_hunger, pattern=r"^(Light — snacks 🍿|Moderate — proper meal 🍱|Starving — go big 🤤)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_4: [
                CallbackQueryHandler(q4, pattern="^(Dine-in 🍽️|Delivery 🛵)$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_CRAVING: [
                CallbackQueryHandler(
                    q_craving,
                    pattern=r"^(Surprise me 🎲|Biryani 🍚|Pizza 🍕|Burger 🍔|Rolls 🌯|Pasta 🍝|Dal Chawal 🍛|Something else ✍️)$",
                ),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            QUESTION_CRAVING_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, free_text)],
            QUESTION_AVOID: [
                CallbackQueryHandler(q_avoid, pattern=r"^Skip — no restrictions 👍$"),
                CommandHandler("skip", skip_exclusion),
                MessageHandler(filters.TEXT & ~filters.COMMAND, free_text),
            ],
            RESULT: [
                CallbackQueryHandler(reroll, pattern="^try_another$"),
                CallbackQueryHandler(handle_add_to_swiggy, pattern="^add_to_swiggy$"),
                CallbackQueryHandler(handle_followup_response, pattern="^(followup_yes|followup_no)$"),
                CallbackQueryHandler(handle_exclusion_override, pattern="^(ignore_exclusions|redo_exclusions)$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )
