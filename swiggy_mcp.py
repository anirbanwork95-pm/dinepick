import logging
from urllib.parse import quote_plus

import httpx

logger = logging.getLogger(__name__)
SWIGGY_SEARCH_URL = "https://www.swiggy.com/search"


async def add_to_cart(restaurant: str, dish: str) -> str:
    """Build a Swiggy search/cart URL for the selected restaurant and dish."""
    query = quote_plus(f"{restaurant} {dish}")
    cart_url = f"{SWIGGY_SEARCH_URL}?query={query}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(cart_url)
            response.raise_for_status()
    except Exception as exc:
        logger.warning("Could not verify Swiggy cart URL: %s", exc)

    return cart_url
