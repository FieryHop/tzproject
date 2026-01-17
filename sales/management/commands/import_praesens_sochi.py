from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable

import requests
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand

from sales.models import Product, ProductType


@dataclass(frozen=True)
class ParsedProduct:
    title: str
    description: str
    price: Decimal
    external_id: str


_PRICE_RE = re.compile(r"Стоимость регистрации:\s*(\d[\d\s]*,\d{2})\s*руб", re.IGNORECASE)
_FORMAT_WORD_RE = re.compile(r"\b(ОЧНО|ОНЛАЙН)\b", re.IGNORECASE)


def _parse_price(text: str) -> Decimal:
    m = _PRICE_RE.search(text or "")
    if not m:
        return Decimal("0")
    num = m.group(1).replace(" ", "").replace(",", ".")
    return Decimal(num).quantize(Decimal("0.01"))


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _unique(items: Iterable[ParsedProduct]) -> list[ParsedProduct]:
    seen: set[str] = set()
    out: list[ParsedProduct] = []
    for it in items:
        if it.external_id in seen:
            continue
        seen.add(it.external_id)
        out.append(it)
    return out


class Command(BaseCommand):
    help = "Import exactly ONE product from Praesens Sochi page (stage 1)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--url",
            default="https://praesens.ru/events/all-R/aig/sochi/",
            help="Page URL to scrape",
        )
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        url: str = options["url"]
        dry_run: bool = options["dry_run"]

        resp = requests.get(url, timeout=30)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")

        tables = soup.select("table.iksweb")
        if not tables:
            self.stdout.write(self.style.WARNING("No table.iksweb found."))
            return

        self.stdout.write(self.style.SUCCESS(f"Found table.iksweb: {len(tables)} (will import only the first)."))

        table = tables[0]
        rows = table.find_all("tr")

        header_text = _clean(rows[0].get_text(" ", strip=True)) if rows else _clean(table.get_text(" ", strip=True))
        price = _parse_price(header_text)

        description = ""
        if len(rows) >= 2:
            lis = rows[1].find_all("li")
            if lis:
                description = "\n".join(f"- {_clean(li.get_text(' ', strip=True))}" for li in lis)
            else:
                description = _clean(rows[1].get_text(" ", strip=True))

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

        external_id = f"{url}#single-product-v1"

        if dry_run:
            self.stdout.write(f"[DRY] {title} | price={price} | external_id={external_id}\n{description}\n")
            return

        obj, created = Product.objects.update_or_create(
            external_source="praesens",
            external_id=external_id,
            defaults={
                "title": title,
                "description": description,
                "product_type": ProductType.PRIMARY,
                "base_price": price,
                "active": True,
                "sort_order": 10,
                "url": url,
            },
        )

        self.stdout.write(self.style.SUCCESS(f"Done. created={int(created)}, updated={int(not created)}"))
