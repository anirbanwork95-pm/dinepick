interface Dish {
  name: string;
  deliveryPrice: number | null;
  dineInPrice: number | null;
  reason: string;
}

interface Recommendation {
  pick: string;
  area: string;
  rating: string;
  reason: string;
  dishes: Dish[];
  total: string;
}

interface RestaurantCardProps {
  recommendation: Recommendation;
  links: { swiggy: string; maps: string; zomato: string };
  onRetry: () => void;
}

export default function RestaurantCard({ recommendation, links, onRetry }: RestaurantCardProps) {
  const { pick, area, rating, reason, dishes, total } = recommendation;

  return (
    <div className="bg-white rounded-2xl shadow-md overflow-hidden border border-orange-100 max-w-sm w-full">
      {/* Header */}
      <div className="bg-gradient-to-r from-orange-500 to-amber-500 px-4 py-3">
        <p className="text-xs font-semibold text-orange-100 uppercase tracking-widest">Tonight's Pick</p>
        <h2 className="text-white text-lg font-bold mt-0.5">{pick}</h2>
        <p className="text-orange-100 text-sm">{area}</p>
        <div className="flex items-center gap-2 mt-1">
          <span className="text-yellow-300 text-sm">⭐ {rating}</span>
        </div>
      </div>

      {/* Reason */}
      <div className="px-4 py-3 border-b border-gray-100">
        <p className="text-gray-600 text-sm italic">{reason}</p>
      </div>

      {/* Dishes */}
      <div className="px-4 py-3 space-y-3">
        <p className="text-xs font-semibold text-gray-500 uppercase tracking-widest">🥇 What to order</p>
        {dishes.map((dish, i) => (
          <div key={i} className="space-y-0.5">
            <div className="flex items-start justify-between gap-2">
              <p className="text-sm font-semibold text-gray-800">{dish.name}</p>
              <div className="text-right text-xs text-gray-500 shrink-0">
                {dish.deliveryPrice && <p>₹{dish.deliveryPrice} delivery</p>}
                {dish.dineInPrice && <p>~₹{dish.dineInPrice} dine-in</p>}
              </div>
            </div>
            {dish.reason && <p className="text-xs text-gray-500">{dish.reason}</p>}
          </div>
        ))}
      </div>

      {/* Total */}
      {total && (
        <div className="px-4 pb-3">
          <p className="text-sm font-semibold text-orange-600">💰 Est. total: {total}</p>
        </div>
      )}

      {/* Action buttons */}
      <div className="px-4 pb-4 space-y-2">
        <div className="flex gap-2">
          <a
            href={links.swiggy}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-1 text-center py-2 text-sm bg-orange-500 text-white rounded-xl font-medium hover:bg-orange-600 transition-colors"
          >
            Order on Swiggy
          </a>
          <a
            href={links.maps}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-1 text-center py-2 text-sm bg-gray-100 text-gray-700 rounded-xl font-medium hover:bg-gray-200 transition-colors"
          >
            📍 Maps
          </a>
        </div>
        <div className="flex gap-2">
          <a
            href={links.zomato}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-1 text-center py-2 text-sm bg-gray-100 text-gray-700 rounded-xl font-medium hover:bg-gray-200 transition-colors"
          >
            🍴 Zomato
          </a>
          <button
            onClick={onRetry}
            className="flex-1 py-2 text-sm bg-gray-100 text-gray-700 rounded-xl font-medium hover:bg-gray-200 transition-colors"
          >
            🎲 Try another
          </button>
        </div>
      </div>
    </div>
  );
}
