/**
 * Swiggy dapi client
 *
 * NOTE: Swiggy's API is protected by AWS WAF with a JS challenge.
 * Direct server-side requests are blocked (HTTP 202, empty body).
 * A valid session cookie (_session_tid / tid) obtained from a real
 * browser visit is required. Pass it via SWIGGY_SESSION_COOKIE in .env.local
 *
 * Price rule: Swiggy prices include ~30% platform markup.
 * adjustPrice(p) returns the estimated dine-in price.
 */

const SWIGGY_MENU_URL =
  "https://www.swiggy.com/dapi/menu/pl?page-type=REGULAR_MENU&complete-menu=true";
const SWIGGY_SEARCH_URL =
  "https://www.swiggy.com/dapi/restaurants/search/v3";

const BASE_HEADERS: Record<string, string> = {
  "User-Agent":
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
  Accept: "application/json, text/plain, */*",
  "Accept-Language": "en-US,en;q=0.9",
  Referer: "https://www.swiggy.com/",
  Origin: "https://www.swiggy.com",
};

export interface MenuItem {
  id: string;
  name: string;
  description: string;
  price: number;        // original Swiggy delivery price (paise → rupees)
  dineInPrice: number;  // estimated dine-in price after removing markup
  isVeg: boolean;
  category: string;
  imageUrl?: string;
}

export interface SwiggyRestaurant {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  deliveryTime?: number;
  menu: MenuItem[];
}

export interface SearchResult {
  restaurantId: string;
  name: string;
  rating: number;
  cuisine: string;
  area: string;
}

/** Remove ~30% Swiggy delivery markup for dine-in price estimate */
export function adjustPrice(swiggyPricePaise: number): number {
  const rupees = swiggyPricePaise / 100;
  return Math.round(rupees * 0.70);
}

function buildHeaders(): Record<string, string> {
  const headers: Record<string, string> = { ...BASE_HEADERS };
  const cookie = process.env.SWIGGY_SESSION_COOKIE;
  if (cookie) headers["Cookie"] = cookie;
  return headers;
}

/** Parse menu items from deeply nested Swiggy response */
function parseMenuItems(cards: any[]): MenuItem[] {
  const items: MenuItem[] = [];

  for (const card of cards) {
    // Navigate: card → card → card → itemCards  (structure varies by restaurant)
    const inner =
      card?.groupedCard?.cardGroupMap?.REGULAR?.cards ||
      card?.card?.card?.itemCards ||
      [];

    // GroupedCard path (most common)
    if (card?.groupedCard?.cardGroupMap?.REGULAR?.cards) {
      const regularCards = card.groupedCard.cardGroupMap.REGULAR.cards;
      for (const rc of regularCards) {
        const categoryTitle =
          rc?.card?.card?.title || rc?.card?.card?.name || "Menu";
        const itemCards =
          rc?.card?.card?.itemCards ||
          rc?.card?.card?.carousel ||
          [];
        for (const ic of itemCards) {
          const info = ic?.card?.info || ic?.item;
          if (!info) continue;
          const pricePaise = info.price || info.defaultPrice || 0;
          items.push({
            id: String(info.id),
            name: info.name || "",
            description: info.description || "",
            price: Math.round(pricePaise / 100),
            dineInPrice: adjustPrice(pricePaise),
            isVeg: info.itemAttribute?.vegClassifier === "VEG" || info.isVeg === 1,
            category: categoryTitle,
            imageUrl: info.imageId
              ? `https://media-assets.swiggy.com/swiggy/image/upload/fl_lossy,f_auto,q_auto,h_208,w_300/${info.imageId}`
              : undefined,
          });
        }
      }
    }
  }

  return items;
}

export async function getMenu(
  restaurantId: string,
  lat = 18.5204,
  lng = 73.8567
): Promise<SwiggyRestaurant | null> {
  const url = `${SWIGGY_MENU_URL}&lat=${lat}&lng=${lng}&restaurantId=${restaurantId}`;

  const res = await fetch(url, { headers: buildHeaders(), cache: "no-store" });

  if (!res.ok || res.status === 202) {
    const text = await res.text();
    throw new Error(
      `Swiggy WAF blocked request (${res.status}). ` +
      `Set SWIGGY_SESSION_COOKIE in .env.local to bypass. Body: ${text.slice(0, 100)}`
    );
  }

  const data = await res.json();
  const cards: any[] = data?.data?.cards || [];

  // Restaurant info can be in any of the first several cards — scan for it
  let restaurantInfo: any = null;
  for (const c of cards.slice(0, 6)) {
    const info = c?.card?.card?.info;
    if (info?.name) { restaurantInfo = info; break; }
    const direct = c?.card?.card;
    if (direct?.name) { restaurantInfo = direct; break; }
  }

  const name = restaurantInfo?.name || "Unknown";
  const cuisine =
    (restaurantInfo?.cuisines as string[] | undefined)?.join(", ") || "";
  const rating = restaurantInfo?.avgRating || restaurantInfo?.avgRatingString || 0;
  const deliveryTime = restaurantInfo?.sla?.deliveryTime;

  const menu = parseMenuItems(cards);

  return {
    id: restaurantId,
    name,
    cuisine,
    rating: parseFloat(String(rating)),
    deliveryTime,
    menu,
  };
}

export async function searchRestaurant(
  name: string,
  lat = 18.5204,
  lng = 73.8567
): Promise<SearchResult[]> {
  const url = `${SWIGGY_SEARCH_URL}?lat=${lat}&lng=${lng}&str=${encodeURIComponent(name)}&submitAction=ENTER`;

  const res = await fetch(url, { headers: buildHeaders(), cache: "no-store" });

  if (!res.ok || res.status === 202) {
    throw new Error(`Swiggy WAF blocked search request (${res.status})`);
  }

  const data = await res.json();
  const restaurants =
    data?.data?.suggestions?.filter((s: any) => s.type === "RESTAURANT") || [];

  return restaurants.map((r: any) => ({
    restaurantId: String(r.data?.id || r.id),
    name: r.data?.name || r.name || "",
    rating: parseFloat(r.data?.avgRating || r.avgRating || "0"),
    cuisine: (r.data?.cuisines as string[] | undefined)?.join(", ") || "",
    area: r.data?.area || r.area || "",
  }));
}
