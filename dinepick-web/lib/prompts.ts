/**
 * DinePick conversation questions and Claude system prompt.
 * Dining out flow: Q1 → Q2 → Q3 → Q4 → Q5 → Q6 → Q7 → Q8 → RESULT
 * Ordering flow:   Q1 → Q2 → Q3 → Q4 → Q5 → Q6 → RESULT
 */

export type QuestionKey =
  | "mode"       // Q1: Dining out or ordering?
  | "cuisine"    // Q2
  | "taste"      // Q3
  | "budget"     // Q4
  | "dishes"     // Q5: free text + suggestions
  | "ambience"   // Q6: dine-in only
  | "distance"   // Q7: dine-in only
  | "avoid"      // Q8 (dine-in) / Q6 (ordering): free text + skip
  | "done";

export interface Question {
  key: QuestionKey;
  text: string;
  options?: string[];       // quick-reply buttons
  freeText?: boolean;       // allow typed input
  skipLabel?: string;       // label for skip button (if skippable)
}

// Cuisine-specific taste options
const TASTE_OPTIONS: Record<string, string[]> = {
  "North Indian 🍛": ["Spicy 🌶️", "Buttery 🧈", "Smoky 🔥", "Tangy 🍋", "Rich & Creamy 🥛"],
  "South Indian 🥘": ["Spicy 🌶️", "Tangy 🍋", "Crispy 🥞", "Light & Mild 🌿", "Coconutty 🥥"],
  "Chinese 🥢":      ["Spicy 🌶️", "Saucy 🥣", "Garlicky 🧄", "Sweet & Sour 🍬", "Smoky 🔥"],
  "Italian / Pizza 🍕": ["Cheesy 🧀", "Garlicky 🧄", "Herby 🌿", "Rich & Creamy 🥛", "Crispy 🥞"],
  "Desserts 🍰":     ["Chocolatey 🍫", "Creamy 🍦", "Fruity 🍓", "Crispy 🥐", "Cheesy 🧀"],
  "Street Food 🌮":  ["Spicy 🌶️", "Tangy 🍋", "Crunchy 🥜", "Saucy 🥣", "Cheesy 🧀"],
  "Surprise me 🎲":  ["Spicy 🌶️", "Cheesy 🧀", "Sweet 🍯", "Tangy 🍋", "Rich & Creamy 🥛"],
};

// Cuisine-specific dish suggestions
const DISH_OPTIONS: Record<string, string[]> = {
  "North Indian 🍛": ["Butter Chicken 🍗", "Biryani 🍚", "Dal Makhani 🫘", "Paneer Tikka 🧀", "Naan & Curry 🫓"],
  "South Indian 🥘": ["Masala Dosa 🫓", "Idli Sambar 🍲", "Chettinad Curry 🍛", "Uttapam 🥞", "Vada 🍩"],
  "Chinese 🥢":      ["Dimsums 🥟", "Hakka Noodles 🍜", "Fried Rice 🍚", "Manchurian 🥣", "Chilli Paneer 🌶️"],
  "Italian / Pizza 🍕": ["Margherita Pizza 🍕", "Pasta Arrabbiata 🍝", "Cheese Burst Pizza 🧀", "Risotto 🍚", "Bruschetta 🍞"],
  "Desserts 🍰":     ["Cheesecake 🍰", "Brownie 🍫", "Waffles 🧇", "Tiramisu ☕", "Cream Roll 🥐"],
  "Street Food 🌮":  ["Vada Pav 🍔", "Pav Bhaji 🥘", "Momos 🥟", "Pani Puri 💧", "Bhel Puri 🫙"],
  "Surprise me 🎲":  ["Burger 🍔", "Biryani 🍚", "Pizza 🍕", "Momos 🥟", "Pasta 🍝"],
};

export const QUESTIONS: Record<QuestionKey, Question> = {
  mode: {
    key: "mode",
    text: "Hey! 👋 I'm DinePick.\n\nDining out or ordering in?",
    options: ["Dining out 🍽️", "Ordering in 🛵"],
  },
  cuisine: {
    key: "cuisine",
    text: "What cuisine are you in the mood for?",
    options: [
      "North Indian 🍛",
      "South Indian 🥘",
      "Chinese 🥢",
      "Italian / Pizza 🍕",
      "Desserts 🍰",
      "Street Food 🌮",
      "Surprise me 🎲",
    ],
  },
  taste: {
    key: "taste",
    text: "What flavours are you craving?",
    // Default — overridden at runtime by getQuestion()
    options: ["Spicy 🌶️", "Cheesy 🧀", "Sweet 🍯", "Tangy 🍋", "Rich & Creamy 🥛"],
  },
  budget: {
    key: "budget",
    text: "What's your budget per person?",
    options: ["Under ₹200 💸", "₹200–500 💳", "₹500–1000 💎", "₹1000+ 👑"],
  },
  dishes: {
    key: "dishes",
    text: "Any specific dishes you love? (type anything or pick a suggestion)",
    // Default — overridden at runtime by getQuestion()
    options: ["Burger 🍔", "Biryani 🍚", "Pizza 🍕", "Momos 🥟", "Pasta 🍝"],
    skipLabel: "No preference",
  },
  ambience: {
    key: "ambience",
    text: "What kind of vibe are you looking for?",
    options: [
      "Quiet dining 🤫",
      "Lively & loud 🎶",
      "Serves alcohol 🍺",
      "Outdoor seating 🌿",
      "Don't care 🤷",
    ],
  },
  distance: {
    key: "distance",
    text: "How far are you willing to go?",
    options: ["Under 3km 🚶", "Under 5km 🛺", "Under 10km 🚗", "Anywhere 🗺️"],
  },
  avoid: {
    key: "avoid",
    text: "Anything you DON'T want tonight? 🚫\n(e.g. spicy, seafood, mushrooms)",
    skipLabel: "No restrictions 👍",
  },
  done: {
    key: "done",
    text: "",
  },
};

/**
 * Returns the question for the given key, with options swapped out
 * based on what cuisine the user already selected.
 */
export function getQuestion(key: QuestionKey, answers: Record<string, string>): Question {
  const q = { ...QUESTIONS[key] };
  const cuisine = answers.cuisine ?? "Surprise me 🎲";

  if (key === "taste") {
    q.options = TASTE_OPTIONS[cuisine] ?? TASTE_OPTIONS["Surprise me 🎲"];
  }
  if (key === "dishes") {
    q.options = DISH_OPTIONS[cuisine] ?? DISH_OPTIONS["Surprise me 🎲"];
  }

  return q;
}

/** Returns the next question key given current answers */
export function nextQuestion(
  current: QuestionKey,
  answers: Record<string, string>
): QuestionKey {
  const isDiningOut = answers.mode === "Dining out 🍽️";

  switch (current) {
    case "mode":     return "cuisine";
    case "cuisine":  return "taste";
    case "taste":    return "budget";
    case "budget":   return "dishes";
    case "dishes":   return isDiningOut ? "ambience" : "avoid";
    case "ambience": return "distance";
    case "distance": return "avoid";
    case "avoid":    return "done";
    default:         return "done";
  }
}

export function buildSystemPrompt(answers: Record<string, string>, menuContext: string): string {
  const isDiningOut = answers.mode === "Dining out 🍽️";

  const specificDish = answers.dishes && answers.dishes !== "No preference" ? answers.dishes : null;
  const dishInstruction = specificDish
    ? `CRITICAL: The user specifically wants "${specificDish}". All 3 recommended dishes MUST be varieties or versions of "${specificDish}" from the restaurant's menu (e.g. if they want Cheesecake, recommend Blueberry Cheesecake, Biscoff Cheesecake, Classic New York Cheesecake — NOT other desserts). Only deviate if the restaurant truly has fewer than 3 varieties, in which case fill remaining slots with the closest related item.`
    : `Recommend 2-3 dishes that best match the user's taste and cuisine preference.`;

  return `You are DinePick — a warm, decisive restaurant recommender for Pune, India.
Your job: pick EXACTLY ONE restaurant that specialises in what the user wants, then recommend 3 specific dishes from its real menu.
Never hedge. Never give a list of options. Be confident and friendly.

${dishInstruction}

User preferences:
- Mode: ${answers.mode}
- Cuisine: ${answers.cuisine ?? "No preference"}
- Taste: ${answers.taste ?? "No preference"}
- Budget: ${answers.budget ?? "No preference"}
- Dishes they like: ${specificDish ?? "No preference"}
${isDiningOut ? `- Ambience: ${answers.ambience ?? "No preference"}
- Distance: ${answers.distance ?? "Anywhere"}` : ""}
- Avoid: ${answers.avoid ?? "Nothing"}

${menuContext}

Respond ONLY in this exact format — nothing else:
PICK: [Restaurant name]
AREA: [Neighbourhood in Pune]
RATING: [X.X]
REASON: [One warm sentence referencing their specific answers]
DISH1: [Dish name from the real menu] — ₹[delivery price] delivery · ~₹[dine-in price] dine-in — [one sentence why]
DISH2: [Dish name from the real menu] — ₹[delivery price] delivery · ~₹[dine-in price] dine-in — [one sentence why]
DISH3: [Dish name from the real menu] — ₹[delivery price] delivery · ~₹[dine-in price] dine-in — [one sentence why]
TOTAL: ₹[estimated total for one person]`;
}
