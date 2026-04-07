import re
from datetime import datetime

from anthropic import Client

from config import ANTHROPIC_API_KEY
from history import get_past_dishes, get_past_restaurants

ANTHROPIC_MODEL = "claude-opus-4-6"
client = Client(api_key=ANTHROPIC_API_KEY)

PRICE_EMOJI = {
    "PRICE_LEVEL_INEXPENSIVE": "💸",
    "PRICE_LEVEL_MODERATE": "💳",
    "PRICE_LEVEL_EXPENSIVE": "💎",
    "PRICE_LEVEL_VERY_EXPENSIVE": "👑",
}


def _format_restaurants(restaurants: list) -> str:
    formatted = ""
    for i, r in enumerate(restaurants):
        name = r.get("displayName", {}).get("text", "Unknown")
        addr = r.get("formattedAddress", "Pune")
        rating = r.get("rating", "N/A")
        price = r.get("priceLevel", "N/A")
        reviews = r.get("reviews", [])
        snippets = " | ".join(
            [rev.get("text", {}).get("text", "")[:150].replace("\n", " ") for rev in reviews[:3]]
        )
        formatted += f"\n{i+1}. {name}\n"
        formatted += f"   Address: {addr}\n"
        formatted += f"   Rating: {rating} | Price: {price}\n"
        formatted += f"   Reviews: {snippets}\n"
    return formatted


def _parse_claude_response(text: str) -> dict:
    result = {"pick": "", "area": "", "rating": "", "reason": "", "dish1": "", "reason1": "", "dish2": "", "reason2": ""}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().upper()
        if key == "PICK":
            result["pick"] = value.strip()
        elif key == "AREA":
            result["area"] = value.strip()
        elif key == "RATING":
            result["rating"] = value.strip()
        elif key == "REASON":
            result["reason"] = value.strip()
        elif key == "DISH1":
            dish_line = value.strip()
            parts = dish_line.split("—", 1)
            result["dish1"] = parts[0].strip()
            result["reason1"] = parts[1].strip() if len(parts) > 1 else ""
        elif key == "DISH2":
            dish_line = value.strip()
            parts = dish_line.split("—", 1)
            result["dish2"] = parts[0].strip()
            result["reason2"] = parts[1].strip() if len(parts) > 1 else ""
    return result


def _extract_text_from_response(response) -> str:
    if hasattr(response, "content"):
        pieces = []
        for item in response.content:
            if hasattr(item, "text") and item.text:
                pieces.append(item.text)
        return "\n".join(pieces).strip()
    return str(response)


def _clean_area(area: str, address: str) -> str:
    if area:
        return area
    parts = [part.strip() for part in address.split(",") if part.strip()]
    return parts[1] if len(parts) > 1 else "Pune"


def _pick_cuisine_name(vibe: str) -> str:
    if "indian" in vibe.lower():
        return "Indian"
    if "burger" in vibe.lower() or "pizza" in vibe.lower() or "bbq" in vibe.lower():
        return "American"
    if "salad" in vibe.lower() or "healthy" in vibe.lower():
        return "Healthy"
    if "fusion" in vibe.lower() or "continental" in vibe.lower():
        return "Continental"
    return "local"


def _clean_dish_name(name: str) -> str:
    return name.strip(" \"' ")


def _parse_dish_recommendation(text: str) -> dict:
    result = {"dish1": "", "reason1": "", "dish2": "", "reason2": ""}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().upper()
        if key in ("DISH1", "DISH2"):
            dish_line = value.strip()
            parts = dish_line.split("—", 1)
            dish_key = key.lower()
            reason_key = f"reason{key[-1]}"
            result[dish_key] = _clean_dish_name(parts[0])
            result[reason_key] = parts[1].strip() if len(parts) > 1 else ""
    return result


async def _get_dish_recommendation(restaurant: dict, user_prefs: dict, past_dishes: list) -> dict:
    name = restaurant.get("displayName", {}).get("text", "Unknown")
    cuisine = _pick_cuisine_name(user_prefs.get("vibe", ""))
    reviews = restaurant.get("reviews", [])
    review_text = "\n\n".join([rev.get("text", {}).get("text", "") for rev in reviews[:5]])
    past_text = ", ".join(past_dishes) if past_dishes else "None"
    exclusions = user_prefs.get("exclusions") or []
    exclusion_note = (
        f"\nSTRICT EXCLUSIONS — do not recommend any dish matching: {', '.join(exclusions)}."
        if exclusions else ""
    )
    prompt = (
        "You are DinePick's dish expert. Given a Pune restaurant, the user's preferences, and restaurant reviews, recommend exactly two dishes. "
        "Avoid repeating any of these previously ordered dishes: " + past_text + "." + exclusion_note + "\n"
        f"Restaurant: {name}\n"
        f"Cuisine type: {cuisine}\n"
        f"Dietary preference: {user_prefs.get('dietary', 'No preference')}\n"
        f"Hunger level: {user_prefs.get('hunger', 'Moderate')}\n"
        f"Occasion: {user_prefs.get('occasion', 'Casual dinner')}\n"
        f"Craving: {user_prefs.get('craving', 'No specific craving')}\n"
        f"Time of day: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"Reviews: {review_text}\n\n"
        "Return exactly two lines in this format:\n"
        "DISH1: [name] — [one sentence reason]\n"
        "DISH2: [name] — [one sentence reason]"
    )

    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        system="You are a decisive restaurant dish recommender for Pune. Pick two dishes and explain each in one sentence.",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=180,
        temperature=0.6,
    )
    text = _extract_text_from_response(response)
    dish_result = _parse_dish_recommendation(text)
    if not dish_result["dish1"]:
        dish_result["dish1"] = "Chef's choice"
        dish_result["reason1"] = "A great recommendation based on the restaurant reviews."
    if not dish_result["dish2"]:
        dish_result["dish2"] = "Try the house special"
        dish_result["reason2"] = "This is a strong second option for your order."
    return dish_result


def parse_exclusions(exclusion_text: str) -> list[str]:
    """Split free-text exclusions on commas and 'and', return lowercase list."""
    import re
    if not exclusion_text or exclusion_text.strip().lower() in ("none", ""):
        return []
    parts = re.split(r",|\band\b", exclusion_text, flags=re.IGNORECASE)
    return [p.strip().lower() for p in parts if p.strip()]


async def get_recommendation(restaurants: list, user_prefs: dict, user_id=None) -> dict:
    if not restaurants:
        raise ValueError("No restaurants provided to recommender.")

    past_restaurants = get_past_restaurants(user_id) if user_id is not None else []
    past_dishes = get_past_dishes(user_id) if user_id is not None else []
    exclusions = user_prefs.get("exclusions") or []
    exclusion_str = ", ".join(exclusions) if exclusions else "None"

    formatted = _format_restaurants(restaurants)
    user_prompt = (
        "Someone wants to go out. Their preferences:\n"
        f"- Party: {user_prefs.get('party')}\n"
        f"- Occasion: {user_prefs.get('occasion')}\n"
        f"- Vibe: {user_prefs.get('vibe')}\n"
        f"- Budget: {user_prefs.get('budget')}\n"
        f"- Dietary: {user_prefs.get('dietary')}\n"
        f"- Hunger: {user_prefs.get('hunger')}\n"
        f"- Mode: {user_prefs.get('mode')}\n"
        f"- Craving: {user_prefs.get('craving')}\n"
        f"- Time of day: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"- Past restaurants: {', '.join(past_restaurants) if past_restaurants else 'None'}\n\n"
        "Available restaurants in Pune right now:" + formatted
    )

    exclusion_block = (
        f"\n\nSTRICT EXCLUSIONS — never recommend these regardless of anything else: {exclusion_str}\n"
        "If all available restaurants match the exclusion, respond with:\n"
        "PICK: NONE\nREASON: All options match user's exclusions. Suggest retrying."
    ) if exclusions else ""

    system_prompt = (
        "You are DinePick, a decisive restaurant recommender for Pune. "
        "You are warm, confident, and never wishy-washy. "
        "You ALWAYS pick exactly ONE restaurant. Never give a list. Never say 'it depends'. Be decisive."
        + exclusion_block
    )

    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
        max_tokens=300,
        temperature=0.6,
    )

    text = _extract_text_from_response(response)
    result = _parse_claude_response(text)

    if not result.get("pick"):
        first = restaurants[0]
        result["pick"] = first.get("displayName", {}).get("text", "Unknown")
        result["area"] = _clean_area(result.get("area", ""), first.get("formattedAddress", "Pune"))
        result["rating"] = str(first.get("rating", "N/A"))
        result["reason"] = "This is the best available match for your preferences."

    dish_recommendation = await _get_dish_recommendation(restaurants[0], user_prefs, past_dishes)
    result.update(dish_recommendation)

    if not result.get("dish1") and not result.get("dish2"):
        reviews = restaurants[0].get("reviews", [])
        cuisine = _pick_cuisine_name(user_prefs.get("vibe", ""))
        fallback_dish = await _extract_must_order_dish(reviews, cuisine)
        result["dish1"] = fallback_dish
        result["reason1"] = "A strong recommendation from the reviews."
        result["dish2"] = "Chef's choice"
        result["reason2"] = "A great second option for your order."

    return result
