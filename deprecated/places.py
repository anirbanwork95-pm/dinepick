import httpx

from config import GOOGLE_PLACES_API_KEY, PUNE_LAT, PUNE_LNG, SEARCH_RADIUS_METERS, MIN_RATING, MAX_RESULTS

VIBE_TO_QUERY = {
    "Comfort food 🍛": "indian restaurant pune",
    "Try something new 🌍": "fusion continental restaurant pune",
    "Healthy 🥗": "healthy salad cafe pune",
    "Indulgent 🍔": "burger pizza bbq restaurant pune",
    "Quick bite ⚡": "cafe quick bites pune",
}

DIETARY_TO_QUERY = {
    "Vegetarian 🥦": "vegetarian",
    "Jain 🙏": "jain vegetarian",
    "High protein 💪": "high protein meal",
    "Low calorie 🌿": "low calorie",
    "Gluten free 🌾": "gluten free",
}

BUDGET_TO_PRICE_LEVELS = {
    "Under ₹500 💸": ["PRICE_LEVEL_INEXPENSIVE"],
    "₹500–1500 💳": ["PRICE_LEVEL_MODERATE"],
    "₹1500+ 💎": ["PRICE_LEVEL_EXPENSIVE", "PRICE_LEVEL_VERY_EXPENSIVE"],
}

URL = "https://places.googleapis.com/v1/places:searchText"


async def get_restaurants(vibe: str, budget: str, party: str, dine_in: bool, dietary: str | None = None, craving: str | None = None) -> list:
    query = VIBE_TO_QUERY.get(vibe, "restaurant pune")
    if dietary and dietary != "No preference 🤷":
        query += f" {DIETARY_TO_QUERY.get(dietary, dietary.lower())}"
    if craving:
        query += f" {craving}"
    if not dine_in:
        query = f"{query} delivery"

    price_levels = BUDGET_TO_PRICE_LEVELS.get(budget, [])

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": GOOGLE_PLACES_API_KEY,
        "X-Goog-FieldMask": (
            "places.id,"
            "places.displayName,"
            "places.formattedAddress,"
            "places.rating,"
            "places.priceLevel,"
            "places.reviews,"
            "places.regularOpeningHours,"
            "places.websiteUri"
        )
    }

    body = {
        "textQuery": query,
        "locationBias": {
            "circle": {
                "center": {
                    "latitude": PUNE_LAT,
                    "longitude": PUNE_LNG,
                },
                "radius": SEARCH_RADIUS_METERS,
            }
        },
        "openNow": True,
        "minRating": MIN_RATING,
        "maxResultCount": MAX_RESULTS,
        "priceLevels": price_levels,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(URL, json=body, headers=headers)
        response.raise_for_status()
        data = response.json()
        places = data.get("places", [])

    return places


if __name__ == "__main__":
    import asyncio

    async def main():
        restaurants = await get_restaurants(
            vibe="indian restaurant pune",
            budget="Under ₹500 💸",
            party="Just the two of us 💑",
            dine_in=True,
        )
        print(f"Found {len(restaurants)} places")
        for place in restaurants:
            print(place)

    asyncio.run(main())
