import { NextRequest, NextResponse } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { searchRestaurants } from "@/lib/places";
import { getMenu, searchRestaurant } from "@/lib/swiggy";
import { buildSystemPrompt, nextQuestion, QUESTIONS, type QuestionKey } from "@/lib/prompts";

const anthropic = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

/** Parse Claude's structured response into a recommendation object */
function parseRecommendation(text: string) {
  const get = (key: string) => {
    const match = text.match(new RegExp(`^${key}:\\s*(.+)$`, "m"));
    return match?.[1]?.trim() ?? "";
  };

  const parseDish = (raw: string) => {
    const [namePart, reason] = raw.split(" — ");
    const name = namePart?.trim() ?? raw;
    const deliveryMatch = reason?.match(/₹(\d+)\s*delivery/);
    const dineInMatch = reason?.match(/~?₹(\d+)\s*dine-in/);
    return {
      name,
      deliveryPrice: deliveryMatch ? parseInt(deliveryMatch[1]) : null,
      dineInPrice: dineInMatch ? parseInt(dineInMatch[1]) : null,
      reason: reason?.replace(/₹\d+\s*(delivery|dine-in)[^—]*/g, "").replace(/·/g, "").trim() ?? "",
    };
  };

  return {
    pick: get("PICK"),
    area: get("AREA"),
    rating: get("RATING"),
    reason: get("REASON"),
    dishes: [get("DISH1"), get("DISH2"), get("DISH3")]
      .filter(Boolean)
      .map(parseDish),
    total: get("TOTAL"),
  };
}

/** Build a text summary of the menu for Claude's context */
function buildMenuContext(
  placeName: string,
  menu: { name: string; price: number; dineInPrice: number; category: string; isVeg: boolean }[],
  avoid: string
): string {
  if (!menu.length) return `Restaurant: ${placeName}\nNo menu data available.`;

  const avoidLower = avoid ? avoid.toLowerCase() : "";
  const filtered = avoidLower
    ? menu.filter(
        (m) =>
          !avoidLower.split(/,|\band\b/i).some((term) =>
            m.name.toLowerCase().includes(term.trim())
          )
      )
    : menu;

  const items = filtered
    .slice(0, 30) // keep prompt manageable
    .map(
      (m) =>
        `  - ${m.name} (${m.isVeg ? "veg" : "non-veg"}, ${m.category}): ₹${m.price} delivery · ~₹${m.dineInPrice} dine-in`
    )
    .join("\n");

  return `Real menu from ${placeName} (Swiggy):\n${items}`;
}

export async function POST(req: NextRequest) {
  const body = await req.json();
  const { answers, currentQuestion } = body as {
    answers: Record<string, string>;
    currentQuestion: QuestionKey;
  };

  // ── If all questions answered → run pipeline and return recommendation ──
  if (currentQuestion === "done") {
    const isDiningOut = answers.mode === "Dining out 🍽️";

    // Build search query from answers
    const cuisineMap: Record<string, string> = {
      "North Indian 🍛": "north indian restaurant pune",
      "South Indian 🥘": "south indian restaurant pune",
      "Chinese 🥢": "chinese restaurant pune",
      "Italian / Pizza 🍕": "italian pizza restaurant pune",
      "Desserts 🍰": "dessert cafe pune",
      "Street Food 🌮": "street food pune",
      "Surprise me 🎲": "best restaurant pune",
    };

    const cuisine = answers.cuisine ?? "Surprise me 🎲";
    const baseQuery = cuisineMap[cuisine] ?? "restaurant pune";
    const dishHint = answers.dishes && answers.dishes !== "No preference"
      ? ` ${answers.dishes}`
      : "";
    const query = `${baseQuery}${dishHint}`;

    // 1. Google Places search
    let places: Awaited<ReturnType<typeof searchRestaurants>> = [];
    try {
      places = await searchRestaurants({
        query,
        budget: answers.budget,
        distance: isDiningOut ? answers.distance : undefined,
        dineIn: isDiningOut,
      });
    } catch (e) {
      console.error("Places error:", e);
    }

    if (!places.length) {
      return NextResponse.json({
        type: "error",
        message: "No restaurants found matching your preferences. Try changing the cuisine or budget.",
      });
    }

    // 2. Try to get Swiggy menu for top place
    let menuContext = "";
    let swiggyId = "";
    const topPlace = places[0];

    try {
      const swiggyResults = await searchRestaurant(topPlace.name);
      if (swiggyResults.length > 0) {
        swiggyId = swiggyResults[0].restaurantId;
        const menuData = await getMenu(swiggyId);
        if (menuData) {
          menuContext = buildMenuContext(menuData.name, menuData.menu, answers.avoid ?? "");
        }
      }
    } catch (e) {
      console.warn("Swiggy menu unavailable:", e);
      menuContext = `Restaurant: ${topPlace.name}\nNo live menu data — recommend dishes based on cuisine type and reviews.\nReviews: ${topPlace.reviews.join(" | ")}`;
    }

    // Fallback: use Google reviews if no menu
    if (!menuContext) {
      menuContext = `Restaurant: ${topPlace.name}\nReviews: ${topPlace.reviews.join(" | ")}`;
    }

    // 3. Claude recommendation
    const systemPrompt = buildSystemPrompt(answers, menuContext);

    const claudeRes = await anthropic.messages.create({
      model: "claude-opus-4-6",
      max_tokens: 500,
      temperature: 0.6,
      system: systemPrompt,
      messages: [{ role: "user", content: "Give me your pick." }],
    });

    const text =
      claudeRes.content
        .filter((b) => b.type === "text")
        .map((b) => (b as any).text)
        .join("") ?? "";

    const recommendation = parseRecommendation(text);

    // Fill in any missing metadata from Google Places
    if (!recommendation.area) recommendation.area = topPlace.area;
    if (!recommendation.rating) recommendation.rating = String(topPlace.rating);

    const swiggyUrl = `https://www.swiggy.com/search?query=${encodeURIComponent(topPlace.name)}`;
    const mapsUrl = `https://www.google.com/maps/search/${encodeURIComponent(`${topPlace.name} ${topPlace.area} Pune`)}`;
    const zomatoUrl = `https://www.zomato.com/pune/restaurants?q=${encodeURIComponent(topPlace.name)}`;

    return NextResponse.json({
      type: "recommendation",
      recommendation,
      links: { swiggy: swiggyUrl, maps: mapsUrl, zomato: zomatoUrl },
    });
  }

  // ── Otherwise → return next question ──
  const next = nextQuestion(currentQuestion, answers);
  const question = QUESTIONS[next];

  return NextResponse.json({
    type: "question",
    question,
  });
}
