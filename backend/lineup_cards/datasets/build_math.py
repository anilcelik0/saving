"""
Builds math_expr.json: the "İşlem sıralama" decks (Bilim > Matematik). Every card is an arithmetic expression whose
result is an exact power of the deck's base (2 or 3); the value is computed here, not typed in (CARDS §5 exception).
Each expression is evaluated a second time from its own parts and checked against the expected power.

    docker compose exec web python lineup_cards/datasets/build_math.py
"""

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent / "math_expr.json"
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
ROOT = {2: "√", 3: "∛", 4: "⁴√"}
EXPONENTS = {2: range(4, 21), 3: range(2, 15)}  # 2⁴..2²⁰, 3²..3¹⁴
MAX_NUMBER = 1_000_000  # plain numbers in a card stay readable
TOPICS = {"pow": "Üslü ifadeler", "root": "Köklü ifadeler", "mixed": "Karışık işlemler"}


def p(base: int, exp: int) -> str:
    return f"{base}{str(exp).translate(SUP)}"


def iroot(value: int, k: int) -> int:
    r = round(value ** (1 / k))
    for c in (r - 1, r, r + 1):
        if c >= 0 and c ** k == value:
            return c
    raise ValueError(f"{value} has no exact {k}th root")


# Each form returns (text, value computed from the parts) or None when it does not fit n.
def pow_forms(b, n, rnd):
    forms = []
    k = rnd.randint(2, 6)
    forms.append((1, f"{p(b, n + k)} ÷ {p(b, k)}", b ** (n + k) // b ** k))
    q = rnd.randint(2, n - 2) if n >= 4 else None
    if q:
        forms.append((2, f"{p(b, n - q)} × {p(b, q)}", b ** (n - q) * b ** q))
    divs = [d for d in range(2, n) if n % d == 0 and n // d >= 2]
    if divs:
        d = rnd.choice(divs)
        forms.append((3, f"({p(b, d)}){str(n // d).translate(SUP)}", (b ** d) ** (n // d)))
    for c in (2, 3, 4):
        if n % c == 0 and n // c >= 2:
            forms.append((4, p(b ** c, n // c), (b ** c) ** (n // c)))
    if n >= 6:
        m = rnd.randint(2, (n - 2) // 2)
        forms.append((5, f"({p(b, 2)}){str(m).translate(SUP)} × {p(b, n - 2 * m)}", (b ** 2) ** m * b ** (n - 2 * m)))
    return forms


def root_forms(b, n, rnd):
    forms = [(6, f"√({p(b, 2 * n)})", iroot(b ** (2 * n), 2))]
    if 3 * n <= 45:
        forms.append((7, f"∛({p(b, 3 * n)})", iroot(b ** (3 * n), 3)))
    if 4 * n <= 48:
        forms.append((8, f"⁴√({p(b, 4 * n)})", iroot(b ** (4 * n), 4)))
    forms.append((9, f"√({p(b * b, n)})", iroot((b * b) ** n, 2)))
    if n >= 4:
        q = rnd.randint(2, n - 2)
        forms.append((10, f"√({p(b, 2 * (n - q))}) × {p(b, q)}", iroot(b ** (2 * (n - q)), 2) * b ** q))
        forms.append((11, f"{p(b, n + q)} ÷ √({p(b, 2 * q)})", b ** (n + q) // iroot(b ** (2 * q), 2)))
    return forms


def mixed_forms(b, n, rnd):
    forms = []
    for q in range(1, n):
        x, y = b ** (n - q), b ** q
        if 8 <= y <= x <= MAX_NUMBER:
            forms.append((12, f"{x:,} × {y:,}".replace(",", "."), x * y))
    for k in range(2, 8):
        x = b ** (n + k)
        if x <= MAX_NUMBER:
            forms.append((13, f"{x:,} ÷ {b ** k:,}".replace(",", "."), x // b ** k))
    for q in range(2, n - 1):
        x = b ** (n - q)
        if 8 <= x <= MAX_NUMBER:
            forms.append((14, f"{x:,} × {p(b, q)}".replace(",", "."), x * b ** q))
    for q in range(1, n):
        sq = b ** (2 * q)
        if 16 <= sq <= MAX_NUMBER and n - q >= 2:
            forms.append((15, f"√{sq:,} × {p(b, n - q)}".replace(",", "."), iroot(sq, 2) * b ** (n - q)))
    return forms


FORMS = {"pow": pow_forms, "root": root_forms, "mixed": mixed_forms}


def build():
    rnd = random.Random(20261208)
    decks, cards, used = [], [], set()
    for topic, topic_name in TOPICS.items():
        for b in (2, 3):
            key = f"math-{topic}-{b}"
            decks.append({"key": key, "name": f"{topic_name} · {b} tabanlı",
                          "category": ["Bilim", "Matematik", "İşlem sıralama", topic_name],
                          "attributes": ["expression_value"], "price": None})
            exps = sorted(rnd.sample(list(EXPONENTS[b]), 12))
            kind_use = {}
            for n in exps:
                options = [f for f in FORMS[topic](b, n, rnd) if f[1] not in used]
                least = min(kind_use.get(f[0], 0) for f in options)  # vary the form within a deck
                kind, text, value = rnd.choice([f for f in options if kind_use.get(f[0], 0) == least])
                kind_use[kind] = kind_use.get(kind, 0) + 1
                assert value == b ** n, (text, value, b, n)
                used.add(text)
                cards.append({"external_key": f"math:{text}", "deck": key, "title": text, "subtitle": "",
                              "title_lang": "tr", "popularity": 50,
                              "tags": [f"Taban: {b}", f"İşlem: {topic_name}"], "expression_value": value})
    return {
        "card_type": "math_expr",
        "definition": {
            "key": "math_expr", "name": "İşlem", "emoji": "🧮",
            "description": "Üslü, köklü ve karışık işlemler; sonuç destenin tabanının (2 ya da 3) tam kuvveti.",
            "attributes": [{"key": "expression_value", "name": "Sonuç", "value_type": "number", "unit": "",
                            "decimal_places": 0, "lower_label": "daha küçük", "higher_label": "daha büyük",
                            "required": True}],
            "fields": []},
        "meta": {"built_by": "build_math.py", "seed": 20261208},
        "decks": decks,
        "cards": cards,
    }


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{OUT.name}: {len(data['decks'])} deste, {len(data['cards'])} kart")
