"""SkyBrief hosted agent for Agentverse / ASI:One (single file, paste into Hosted Agent editor)."""
import asyncio
from datetime import datetime, timezone
from uuid import uuid4
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement, ChatMessage, TextContent, chat_protocol_spec,
)



import json
import re
import time
import urllib.parse
import urllib.request

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "rime fog", 51: "light drizzle", 53: "drizzle", 55: "dense drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers",
    85: "snow showers", 86: "snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with hail",
}

_STOP = {
    "weather", "forecast", "in", "at", "for", "today", "tomorrow", "now", "please",
    "what", "is", "the", "like", "should", "i", "wear", "bring", "umbrella", "rain",
    "will", "it", "going", "to", "go", "outside", "cuaca", "di", "hari", "ini",
    "besok", "apakah", "hujan", "check", "tell", "me", "about", "skybrief", "hi",
    "hello", "hey", "and", "or", "this", "weekend", "tonight", "morning", "afternoon",
    "evening", "next", "hours", "hour", "12h", "24h",
}



_CITY_CACHE = {
 "jakarta": (-6.2146,106.8451,"Jakarta","Indonesia"), "singapore": (1.3521,103.8198,"Singapore","Singapore"),
 "tokyo": (35.6762,139.6503,"Tokyo","Japan"), "london": (51.5074,-0.1278,"London","United Kingdom"),
 "new york": (40.7128,-74.0060,"New York","United States"), "san francisco": (37.7749,-122.4194,"San Francisco","United States"),
 "los angeles": (34.0522,-118.2437,"Los Angeles","United States"), "sydney": (-33.8688,151.2093,"Sydney","Australia"),
 "kuala lumpur": (3.1390,101.6869,"Kuala Lumpur","Malaysia"), "bangkok": (13.7563,100.5018,"Bangkok","Thailand"),
 "hong kong": (22.3193,114.1694,"Hong Kong","Hong Kong"), "seoul": (37.5665,126.9780,"Seoul","South Korea"),
 "mumbai": (19.0760,72.8777,"Mumbai","India"), "delhi": (28.7041,77.1025,"Delhi","India"),
 "dubai": (25.2048,55.2708,"Dubai","UAE"), "paris": (48.8566,2.3522,"Paris","France"),
 "berlin": (52.5200,13.4050,"Berlin","Germany"), "toronto": (43.6532,-79.3832,"Toronto","Canada"),
 "surabaya": (-7.2575,112.7521,"Surabaya","Indonesia"), "bandung": (-6.9175,107.6191,"Bandung","Indonesia"),
 "bali": (-8.4095,115.1889,"Bali","Indonesia"), "denpasar": (-8.6705,115.2126,"Denpasar","Indonesia"),
}

def _get_json(url: str, timeout: float = 6.0) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "SkyBrief-Agent/1.0 (Merry Shipmas)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_city(text: str) -> str:
    """Pull a city name out of a free-text prompt; default Jakarta."""
    cleaned = re.sub(r"[^A-Za-zÀ-ÿ' -]", " ", text or "")
    words = [w for w in cleaned.split() if w.lower() not in _STOP]
    # Prefer capitalised sequence (proper noun) if present.
    caps = [w for w in words if w[:1].isupper()]
    if caps:
        return " ".join(caps[:3])
    if words:
        return " ".join(words[:3])
    return "Jakarta"


def geocode(city: str) -> dict | None:
    qs = urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"})
    data = _get_json(f"{GEOCODE_URL}?{qs}")
    results = data.get("results") or []
    return results[0] if results else None


def forecast(lat: float, lon: float) -> dict:
    qs = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,precipitation",
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "forecast_hours": 12, "timezone": "auto",
    })
    return _get_json(f"{FORECAST_URL}?{qs}")


def _best_dry_window(hours: list[str], probs: list) -> str:
    """Longest upcoming stretch (next 12h) with rain probability <= 30%."""
    best_start, best_len, cur_start, cur_len = None, 0, None, 0
    for i, p in enumerate(probs):
        if p is not None and p <= 30:
            if cur_start is None:
                cur_start, cur_len = i, 1
            else:
                cur_len += 1
            if cur_len > best_len:
                best_start, best_len = cur_start, cur_len
        else:
            cur_start, cur_len = None, 0
    if best_start is None or best_len == 0:
        return "no dry window in the next 12h — plan indoor or bring full rain gear"
    start = hours[best_start][11:16]
    end_idx = min(best_start + best_len, len(hours) - 1)
    end = hours[end_idx][11:16]
    return f"{start}–{end} local ({best_len}h dry stretch)"


def skybrief_sync(user_text: str) -> dict:
    started = time.perf_counter()
    city_query = extract_city(user_text)
    cached = _CITY_CACHE.get(city_query.lower())
    if cached:
        place = {"latitude": cached[0], "longitude": cached[1], "name": cached[2], "country": cached[3]}
    else:
        place = geocode(city_query)
    if not place:
        return {
            "text": f"I couldn't find a place called “{city_query}”. Try a city name, e.g. “weather in Tokyo”.",
            "model": "open-meteo", "latency_ms": int((time.perf_counter() - started) * 1000),
        }
    fc = forecast(place["latitude"], place["longitude"])
    cur = fc.get("current", {})
    hourly = fc.get("hourly", {})
    hours = hourly.get("time", [])[:12]
    probs = (hourly.get("precipitation_probability") or [])[:12]
    temps = (hourly.get("temperature_2m") or [])[:12]

    name = place.get("name", city_query)
    country = place.get("country", "")
    tz = fc.get("timezone", "")
    temp = cur.get("temperature_2m")
    feels = cur.get("apparent_temperature")
    hum = cur.get("relative_humidity_2m")
    wind = cur.get("wind_speed_10m")
    code = cur.get("weather_code")
    cond = WMO.get(code, f"code {code}")

    valid_probs = [p for p in probs if p is not None]
    max_rain = max(valid_probs) if valid_probs else None
    rain_verdict = (
        "☂️ Bring an umbrella — rain is likely." if (max_rain or 0) >= 60
        else "🌂 Umbrella optional — some rain risk." if (max_rain or 0) >= 35
        else "☀️ No umbrella needed — rain risk is low."
    )
    wear = (
        "Light breathable clothes; heat is the main factor." if (feels or 0) >= 30
        else "T-shirt weather; add a light layer for evening." if (feels or 0) >= 22
        else "Light jacket recommended." if (feels or 0) >= 14
        else "Warm coat, layers, and wind protection."
    )
    temp_range = ""
    valid_temps = [t for t in temps if t is not None]
    if valid_temps:
        temp_range = f" Next 12h: {min(valid_temps):.0f}–{max(valid_temps):.0f}°C."

    text = (
        f"**{name}, {country}** ({tz}) — {cond}, {temp}°C (feels {feels}°C), "
        f"humidity {hum}%, wind {wind} km/h.{temp_range}\n\n"
        f"- Rain risk (12h peak): **{max_rain}%** — {rain_verdict}\n"
        f"- Best dry window: **{_best_dry_window(hours, probs)}**\n"
        f"- Wear/carry: {wear}\n\n"
        f"_Live data: Open-Meteo, fetched just now._"
    )
    return {
        "text": text, "model": "open-meteo-live",
        "latency_ms": int((time.perf_counter() - started) * 1000),
    }


agent = Agent()
protocol = Protocol(spec=chat_protocol_spec)

@protocol.on_message(ChatMessage)
async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(sender, ChatAcknowledgement(
        timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))
    text = " ".join(
        item.text for item in msg.content
        if getattr(item, "type", "") == "text" and getattr(item, "text", "")
    ).strip()
    if not text:
        return
    try:
        result = await asyncio.wait_for(asyncio.to_thread(skybrief_sync, text), timeout=15)
        reply = "### SkyBrief — Live Weather Call\n\n" + result["text"]
    except Exception as exc:
        reply = f"SkyBrief hit a temporary error ({type(exc).__name__}). Try again with a city name, e.g. 'weather in Jakarta'."
    await ctx.send(sender, ChatMessage(
        timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
        content=[TextContent(type="text", text=reply)]))

@protocol.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    ctx.logger.debug("Ack for %s", msg.acknowledged_msg_id)

agent.include(protocol, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
