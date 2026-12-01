"""Поиск города и справочная карточка для Telegram-бота."""

import requests


def find_city(name):
    """Выбирает первый населённый пункт в поисковой выдаче Open-Meteo."""
    response = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": name, "language": "ru", "count": 10},
        timeout=10,
    )
    response.raise_for_status()
    for place in response.json().get("results", []):
        if place.get("feature_code", "").startswith("PPL"):
            return place
    return None


def wikidata_facts(geonames_id):
    """Ищет последнюю датированную запись о населении именно этого города."""
    # P1566 — ID GeoNames, P1082 — население, P585 — дата оценки.
    # Исключаем устаревшие утверждения и данные только по части населения.
    query = """
        SELECT ?population ?date ?description WHERE {
          ?city wdt:P1566 "%d"; p:P1082 ?record.
          ?record ps:P1082 ?population; pq:P585 ?date; wikibase:rank ?rank.
          FILTER(?rank != wikibase:DeprecatedRank && ?date <= NOW())
          FILTER NOT EXISTS { ?record pq:P518 ?part }
          OPTIONAL {
            ?city schema:description ?description.
            FILTER(LANG(?description) = "ru")
          }
        }
        ORDER BY DESC(?date) DESC(?rank = wikibase:PreferredRank)
        LIMIT 1
    """ % geonames_id

    try:
        response = requests.get(
            "https://query.wikidata.org/sparql",
            params={"query": query, "format": "json"},
            headers={"User-Agent": "CitiesLab/1.0 (https://github.com/xeroll)"},
            timeout=10,
        )
        response.raise_for_status()
        rows = response.json()["results"]["bindings"]
        if rows:
            row = rows[0]
            return (int(row["population"]["value"]), row["date"]["value"][:4],
                    row.get("description", {}).get("value", ""))
    except (requests.RequestException, KeyError, ValueError):
        # Если второй источник недоступен, карточку соберём из первого.
        pass
    return None


def city_card(city, mode):
    """Формирует краткую или подробную карточку одного города."""
    name = city["name"]
    lines = [f"{name}, {city.get('country', 'страна не указана')}"]
    region = city.get("admin1")
    if region and region != name:
        lines.append(f"Регион: {region}")

    facts = wikidata_facts(city["id"])
    if facts:
        population, year, description = facts
        source = f"Викиданные, {year} г."
        if mode == "full" and description:
            lines.append(f"О городе: {description}")
    else:
        population = city.get("population")
        source = "GeoNames, год не указан"

    if population is None:
        lines.append("Население: нет данных")
    else:
        number = f"{population:,}".replace(",", " ")
        lines.append(f"Население: {number} чел. ({source})")

    if mode == "full":
        if city.get("elevation") is not None:
            lines.append(f"Высота над уровнем моря: {city['elevation']:g} м")
        if "latitude" in city and "longitude" in city:
            lines.append(f"Координаты: {city['latitude']:.4f}, "
                         f"{city['longitude']:.4f}")
        if city.get("timezone"):
            lines.append(f"Часовой пояс: {city['timezone']}")
    lines.append("Геоданные: Open-Meteo / GeoNames.")
    return "\n".join(lines)
