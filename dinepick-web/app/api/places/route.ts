import { NextRequest, NextResponse } from "next/server";
import { searchRestaurants } from "@/lib/places";

export async function GET(req: NextRequest) {
  const { searchParams } = req.nextUrl;
  const query = searchParams.get("query");

  if (!query) {
    return NextResponse.json({ error: "Missing query parameter" }, { status: 400 });
  }

  try {
    const results = await searchRestaurants({
      query,
      budget: searchParams.get("budget") ?? undefined,
      distance: searchParams.get("distance") ?? undefined,
      dineIn: searchParams.get("dineIn") !== "false",
    });
    return NextResponse.json({ places: results });
  } catch (err: any) {
    return NextResponse.json({ error: err.message }, { status: 500 });
  }
}
