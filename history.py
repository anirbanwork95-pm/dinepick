import json
from datetime import datetime, timedelta
from pathlib import Path

HISTORY_FILE = Path(__file__).parent / "user_history.json"
LOCKFILE = None


def _load_history() -> dict:
    if not HISTORY_FILE.exists():
        return {}
    try:
        with HISTORY_FILE.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_history(data: dict) -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with HISTORY_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _user_key(user_id) -> str:
    return str(user_id)


def get_user_history(user_id) -> dict:
    history = _load_history()
    return history.get(_user_key(user_id), {})


def _ensure_user(user_data: dict, user_id: str) -> dict:
    if user_id not in user_data:
        user_data[user_id] = {
            "dishes": [],
            "restaurants": [],
            "dietary_pref": None,
            "feedback": [],
            "blacklist": [],
        }
    return user_data[user_id]


def _append_recent(items: list, value: str, max_items: int = 5) -> list:
    if not value:
        return items
    value = str(value)
    if items and items[-1] == value:
        return items
    items.append(value)
    return items[-max_items:]


def save_dish_choice(user_id, dish, restaurant) -> None:
    user_id = _user_key(user_id)
    history = _load_history()
    user_data = _ensure_user(history, user_id)
    user_data["dishes"] = _append_recent(user_data.get("dishes", []), dish)
    user_data["restaurants"] = _append_recent(user_data.get("restaurants", []), restaurant)
    _save_history(history)


def save_dietary_pref(user_id, dietary) -> None:
    user_id = _user_key(user_id)
    history = _load_history()
    user_data = _ensure_user(history, user_id)
    user_data["dietary_pref"] = dietary
    _save_history(history)


def get_past_dishes(user_id) -> list:
    user_data = get_user_history(user_id)
    return user_data.get("dishes", [])[-5:]


def get_past_restaurants(user_id) -> list:
    user_data = get_user_history(user_id)
    return user_data.get("restaurants", [])[-5:]


def add_feedback(user_id, restaurant, rating) -> None:
    user_id = _user_key(user_id)
    history = _load_history()
    user_data = _ensure_user(history, user_id)
    user_data["feedback"].append({
        "restaurant": restaurant,
        "rating": rating,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    })
    _save_history(history)


def add_soft_blacklist(user_id, restaurant, days: int = 30) -> None:
    user_id = _user_key(user_id)
    history = _load_history()
    user_data = _ensure_user(history, user_id)
    blocked_until = (datetime.utcnow() + timedelta(days=days)).isoformat() + "Z"
    user_data["blacklist"] = [
        item for item in user_data.get("blacklist", []) if item.get("restaurant") != restaurant
    ]
    user_data["blacklist"].append({"restaurant": restaurant, "blocked_until": blocked_until})
    _save_history(history)


def is_blacklisted(user_id, restaurant) -> bool:
    user_id = _user_key(user_id)
    history = get_user_history(user_id)
    now = datetime.utcnow()
    blacklist = history.get("blacklist", [])
    filtered = []
    for item in blacklist:
        blocked_until = item.get("blocked_until")
        if not blocked_until:
            continue
        try:
            expires = datetime.fromisoformat(blocked_until.replace("Z", ""))
        except ValueError:
            continue
        if expires > now and item.get("restaurant") == restaurant:
            return True
    return False
