import { NextRequest, NextResponse } from "next/server";
import { getMenu } from "@/lib/swiggy";

export async function GET(req: NextRequest) {
  const restaurantId = req.nextUrl.searchParams.get("restaurantId");

  if (!restaurantId) {
    return NextResponse.json(
      { error: "Missing restaurantId query parameter" },
      { status: 400 }
    );
  }

  try {
    const menu = await getMenu(restaurantId);
    return NextResponse.json(menu);
  } catch (err: any) {
    const isWaf = err.message?.includes("WAF");
    return NextResponse.json(
      {
        error: isWaf
          ? "Swiggy is blocking server-side requests (AWS WAF JS challenge). Set SWIGGY_SESSION_COOKIE in .env.local."
          : err.message,
        hint: isWaf
          ? "Visit swiggy.com in your browser, copy the Cookie header from DevTools Network tab, and add it as SWIGGY_SESSION_COOKIE=<value> in .env.local"
          : undefined,
      },
      { status: isWaf ? 503 : 500 }
    );
  }
}
