/**
 * Google Places API (New) client
 * Ported from deprecated/places.py
 * Endpoint: POST https://places.googleapis.com/v1/places:searchText
 */

const PLACES_URL = "https://places.googleapis.com/v1/places:searchText";
const PUNE_LAT = 18.5204;
const PUNE_LNG = 73.8567;
const MIN_RATING = 3.8;
const MAX_RESULTS = 15;

const BUDGET_TO_PRICE_LEVELS: Record<string, string[]> = {
  "Under ₹200":  ["PRICE_LEVEL_INEXPENSIVE"],
  "₹200-500":    ["PRICE_LEVEL_INEXPENSIVE", "PRICE_LEVEL_MODERATE"],
  "₹500-1000":   ["PRICE_LEVEL_MODERATE"],
  "₹1000+":      ["PRICE_LEVEL_EXPENSIVE", "PRICE_LEVEL_VERY_EXPENSIVE"],
};

const RADIUS_METERS: Record<string, number> = {
  "Under 3km":  3000,
  "Under 5km":  5000,
  "Under 10km": 10000,
  "Anywhere":   20000,
};

export interface PlaceResult {
  id: string;
  name: string;
  address: string;
  area: string;
  rating: number;
  priceLevel: string;
  isOpen: boolean;
  reviews: string[];
  websiteUri?: string;
  editorialSummary?: string;
}

export async function searchRestaurants(params: {
  query: string;
  budget?: string;
  distance?: string;
  dineIn?: boolean;
  minRating?: number;
}): Promise<PlaceResult[]> {
  const apiKey = process.env.GOOGLE_PLACES_API_KEY;
  if (!apiKey) throw new Error("GOOGLE_PLACES_API_KEY not set");

  const priceLevels = params.budget ? (BUDGET_TO_PRICE_LEVELS[params.budget] ?? []) : [];
  const radius = params.distance ? (RADIUS_METERS[params.distance] ?? 10000) : 10000;

  const body: Record<string, unknown> = {
    textQuery: params.query,
    locationBias: {
      circle: {
        center: { latitude: PUNE_LAT, longitude: PUNE_LNG },
        radius,
      },
    },
    minRating: params.minRating ?? MIN_RATING,
    maxResultCount: MAX_RESULTS,
  };

  if (priceLevels.length > 0) body.priceLevels = priceLevels;

  const res = await fetch(PLACES_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Goog-Api-Key": apiKey,
      "X-Goog-FieldMask": [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.rating",
        "places.priceLevel",
        "places.reviews",
        "places.regularOpeningHours",
        "places.websiteUri",
        "places.editorialSummary",
        "places.photos",
      ].join(","),
    },
    body: JSON.stringify(body),
    cache: "no-store",
  });

  if (!res.ok) {
    const err = await res.text();
    throw new Error(`Google Places API error ${res.status}: ${err}`);
  }

  const data = await res.json();
  const places = data.places ?? [];

  return places.map((p: any): PlaceResult => {
    const address: string = p.formattedAddress ?? "";
    const parts = address.split(",").map((s: string) => s.trim());
    // area = second comma-separated segment (e.g. "Koregaon Park")
    const area = parts[1] ?? parts[0] ?? "Pune";

    return {
      id: p.id ?? "",
      name: p.displayName?.text ?? "Unknown",
      address,
      area,
      rating: p.rating ?? 0,
      priceLevel: p.priceLevel ?? "",
      isOpen: p.regularOpeningHours?.openNow ?? true,
      reviews: (p.reviews ?? [])
        .slice(0, 3)
        .map((r: any) => r.text?.text ?? "")
        .filter(Boolean),
      websiteUri: p.websiteUri,
      editorialSummary: p.editorialSummary?.text,
    };
  });
}
