from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from bs4 import BeautifulSoup


@dataclass(frozen=True)
class ParsedSingleProduct:
    title: str
    description: str
    price: Decimal


_PRICE_RE = re.compile(r"Стоимость регистрации:\s*(\d[\d\s]*,\d{2})\s*руб", re.IGNORECASE)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _parse_price(text: str) -> Decimal:
    m = _PRICE_RE.search(text or "")
    if not m:
        return Decimal("0.00")
    num = m.group(1).replace(" ", "").replace(",", ".")
    return Decimal(num).quantize(Decimal("0.01"))


def parse_single_product_from_html(html: str) -> ParsedSingleProduct:
    soup = BeautifulSoup(html, "html.parser")

    tables = soup.select("table.iksweb")
    if not tables:
        raise ValueError("No table.iksweb found")

    table = tables[0]
    rows = table.find_all("tr")

    header_text = _clean(rows[0].get_text(" ", strip=True)) if rows else _clean(table.get_text(" ", strip=True))
    price = _parse_price(header_text)

    # title из strong (пакет + роль), при этом убираем "ОЧНО/ОНЛАЙН" в начале
    strongs = []
    if rows:
        strongs = [_clean(x.get_text(" ", strip=True)) for x in rows[0].find_all("strong")]
    strongs = [s for s in strongs if s and "Стоимость" not in s]

    package_name = strongs[0] if len(strongs) >= 1 else ""
    role = strongs[1] if len(strongs) >= 2 else ""

    package_name = re.sub(r"^\s*(ОЧНО|ОНЛАЙН)\s*", "", package_name, flags=re.IGNORECASE).strip()
    package_name = package_name.strip(" -—")

    if package_name and role:
        title = f"{package_name} — {role}"
    elif package_name:
        title = package_name
    else:
        title = "Участие в мероприятии"

    description = ""
    if len(rows) >= 2:
        lis = rows[1].find_all("li")
        if lis:
            description = "\n".join(f"- {_clean(li.get_text(' ', strip=True))}" for li in lis)
        else:
            description = _clean(rows[1].get_text(" ", strip=True))

    return ParsedSingleProduct(title=title, description=description, price=price)
