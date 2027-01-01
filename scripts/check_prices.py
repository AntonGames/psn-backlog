#!/usr/bin/env python3
"""Цена DLC The Division 2 в российском PS Store.

Берёт цены там же, где приложение и сайт PS Store: открытый GraphQL Sony с языком ru-RU.
Вход в аккаунт и токен не нужны. Пишет data/prices.json и печатает строку для отчёта.

Запуск:  python3 scripts/check_prices.py            — проверить и записать
         python3 scripts/check_prices.py --notify   — и отправить письмо, если условие выполнилось впервые
"""
import datetime, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.environ.get("PRICES_FILE") or os.path.join(ROOT, "data", "prices.json")
LIMIT = float(os.environ.get("PRICE_LIMIT") or 492)
API = "https://web.np.playstation.com/api/graphql/v1/op"
OP = "productRetrieveForCtasWithPrice"
# Хэш запроса задаёт Sony. Если сервер ответит PersistedQueryNotFound, нужен новый.
SHA = "8532da7eda369efdad054ca8f885394a2d0c22d03c5259a422ae2bb3b98c5c99"
STORE = "https://store.playstation.com/ru-ru/product/"

BROOKLYN = "EP0001-CUSA12630_00-BRKLYN0000000000"
PARK = "EP0001-CUSA12630_00-TD2ECP0000000000"
# Каждый вариант даёт оба нужных DLC; цены внутри варианта складываются.
OPTIONS = [
    ("Битва за Бруклин + Эхо Центрального парка", [BROOKLYN, PARK]),
    ("Коллекция «Нью-Йорк»", ["EP0001-CUSA12630_00-TCTD2NYC00000000"]),
    ("Legendary Edition", ["EP0001-CUSA12631_00-TCTD2LED00000000"]),
    ("Elite Edition", ["EP0001-CUSA12631_00-TCTD2EE000000000"]),
]


def fetch(product_id, tries=3):
    query = urllib.parse.urlencode({
        "operationName": OP,
        "variables": json.dumps({"productId": product_id}),
        "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": SHA}}),
    })
    req = urllib.request.Request(f"{API}?{query}", headers={
        "content-type": "application/json", "accept": "application/json",
        "x-psn-store-locale-override": "ru-RU", "user-agent": "Mozilla/5.0",
    })
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
            break
        except (urllib.error.URLError, TimeoutError, ValueError):
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    if data.get("errors"):
        raise RuntimeError(data["errors"][0].get("message", "ошибка API"))
    product = (data.get("data") or {}).get("productRetrieve")
    if not product:
        raise RuntimeError(f"товар {product_id} не найден")
    prices = [c["price"] for c in product.get("webctas") or []
              if (c.get("price") or {}).get("currencyCode") == "RUB"
              and isinstance(c["price"].get("discountedValue"), int)
              and not c["price"].get("isTiedToSubscription")]
    if not prices:
        raise RuntimeError(f"нет цены в рублях у {product_id}")
    p = min(prices, key=lambda x: x["discountedValue"])
    until = None
    if p.get("endTime"):
        until = datetime.datetime.fromtimestamp(int(p["endTime"]) / 1000, datetime.timezone.utc).date().isoformat()
    return {"id": product_id, "price": p["discountedValue"] / 100, "base": p["basePriceValue"] / 100,
            "discount": p.get("discountText"), "until": until}


def rub(v):
    return f"{v:,.0f}".replace(",", " ") + " ₽"


def main():
    try:
        options = []
        for name, ids in OPTIONS:
            items = [fetch(i) for i in ids]
            options.append({"name": name, "price": sum(i["price"] for i in items),
                            "base": sum(i["base"] for i in items), "items": items})
    except Exception as e:  # цена не должна ронять синк трофеев
        print(f"Цена DLC The Division 2: проверить не удалось ({e}).")
        return
    try:
        prev = json.load(open(OUT, encoding="utf-8"))
    except (OSError, ValueError):
        prev = {}
    today = datetime.date.today().isoformat()
    best = min(options, key=lambda o: o["price"])
    met = best["price"] <= LIMIT
    low = prev.get("lowest")
    if not low or best["price"] < low["price"]:
        low = {"price": best["price"], "name": best["name"], "date": today}
    new = {"checked": today, "limit": LIMIT, "met": met, "best": {"name": best["name"], "price": best["price"]},
           "lowest": low, "options": options}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(json.dumps(new, ensure_ascii=False, indent=1) + "\n")

    def line(o):
        sale = [i for i in o["items"] if i["discount"]]
        note = f" ({sale[0]['discount']}" + (f" до {sale[0]['until']}" if sale[0]["until"] else "") + ")" if sale else ""
        return f"{o['name']} — {rub(o['price'])}{note}"

    print(f"Цена DLC The Division 2 (нужно ≤ {rub(LIMIT)}): " + "; ".join(map(line, options)) + ". "
          + ("УСЛОВИЕ ВЫПОЛНЕНО." if met else f"Рано: дешевле всего {rub(best['price'])}."))
    if met and not prev.get("met") and "--notify" in sys.argv:
        good = [o for o in options if o["price"] <= LIMIT]
        body = (f"# The Division 2: можно покупать\n\nОба DLC стоят не больше {rub(LIMIT)}.\n\n"
                + "\n".join(f"- **{line(o)}** — " + ", ".join(f"[открыть]({STORE}{i['id']})" for i in o["items"]) for o in good)
                + "\n\nПокупать на основном аккаунте Anton_games337.\n")
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "send_mail.py"),
                        "✅ PSN: DLC The Division 2 подешевели до нужной цены", "-"], input=body, text=True, check=True)


if __name__ == "__main__":
    main()
