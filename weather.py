"""The weather for the city in city.txt, from open-meteo.com. It is free and needs no key.
Only the city goes out. Nothing about you or the laptop does."""
import json
import os
import time
import urllib.parse
import urllib.request

CITY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "city.txt")
SKY = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
       51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 56: "Icy drizzle", 57: "Icy drizzle",
       61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Icy rain", 67: "Icy rain",
       71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow", 80: "Showers", 81: "Showers",
       82: "Heavy showers", 85: "Snow showers", 86: "Snow showers", 95: "Thunderstorm",
       96: "Hailstorm", 99: "Hailstorm"}


def get(host, path, **query):
    url = "https://%s/v1/%s?%s" % (host, path, urllib.parse.urlencode(query))
    with urllib.request.urlopen(url, timeout=12) as answer:
        return json.load(answer)


def city():
    try:
        with open(CITY, encoding="utf-8-sig") as f:
            return f.read().strip() or "New Delhi"
    except OSError:
        return "New Delhi"


def read(answer, name):
    now, day = answer["current"], answer["daily"]
    rain = day["precipitation_probability_max"][0]
    return {"city": name, "now": round(now["temperature_2m"]), "feels": round(now["apparent_temperature"]),
            "sky": SKY.get(now["weather_code"], ""), "high": round(day["temperature_2m_max"][0]),
            "low": round(day["temperature_2m_min"][0]), "rain": None if rain is None else round(rain)}


def look(places={}):
    name = city()
    if name not in places:
        found = get("geocoding-api.open-meteo.com", "search", name=name, count=1).get("results")
        if not found:
            raise ValueError("no such city: " + name)
        places[name] = found[0]
    p = places[name]
    return read(get("api.open-meteo.com", "forecast", latitude=p["latitude"], longitude=p["longitude"],
                    current="temperature_2m,apparent_temperature,weather_code",
                    daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    timezone="auto", forecast_days=1), p["name"])


def watch(show, log):
    """Looks every 15 minutes, or each minute while there is no internet."""
    good, told = 0.0, None
    while True:
        try:
            now = look()
            show(now)
            good = time.time()
            if told != "ok":
                log("weather: on")
            told, wait = "ok", 900
        except Exception as e:
            if time.time() - good > 7200:
                show(None)      # old weather is worse than none
            if told != "failed":
                log("weather: " + repr(e))
            told, wait = "failed", 60
        time.sleep(wait)
