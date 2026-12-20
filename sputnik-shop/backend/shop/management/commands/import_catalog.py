import json
import sqlite3

from collections import defaultdict
from contextlib import closing
from pathlib import Path
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from shop.models import Manufacturer, BearingType, Product


def normalize(value):
    return str(value or "").strip().upper()


def optional(value):
    return value if value not in ("", None) else None


def integer(value):
    if value in ("", None):
        return None

    number = Decimal(str(value))

    if number < 0 or number != int(number):
        return None

    return int(number)


class Command(BaseCommand):
    help = "Импорт каталога товаров из старого MVP"

    def add_arguments(self, parser):
        parser.add_argument("legacy_db")
        parser.add_argument("knowledge_json")

    @transaction.atomic
    def handle(self, *args, **options):
        legacy_path = Path(options["legacy_db"]).resolve()
        knowledge_path = Path(options["knowledge_json"]).resolve()

        if not legacy_path.is_file():
            raise CommandError("Старая база данных не найдена")

        if not knowledge_path.is_file():
            raise CommandError("Файл базы знаний не найден")

        with knowledge_path.open(encoding="utf-8-sig") as file:
            raw_data = json.load(file)

        knowledge = defaultdict(dict)

        for item in raw_data:
            model = item["model"].split(".")[-1]
            knowledge[model][item["pk"]] = item["fields"]

        # Производители

        manufacturers = {}

        for pk, fields in knowledge["manufacturer"].items():
            manufacturer, _ = Manufacturer.objects.update_or_create(
                code=fields["code"],
                defaults={
                    "name": fields["name"]
                }
            )

            manufacturers[pk] = manufacturer

        manufacturers_by_name = {}

        for manufacturer in manufacturers.values():
            manufacturers_by_name[normalize(manufacturer.code)] = manufacturer

            if manufacturer.name:
                manufacturers_by_name[
                    normalize(manufacturer.name)
                ] = manufacturer

        # Типы подшипников

        bearing_types = {}
        types_by_name = {}

        for pk, fields in knowledge["bearingtype"].items():
            bearing_type, _ = BearingType.objects.update_or_create(
                code=fields["code"],
                defaults={
                    "name_ru": fields["name_ru"]
                }
            )

            bearing_types[pk] = bearing_type

            types_by_name[normalize(bearing_type.code)] = bearing_type
            types_by_name[normalize(bearing_type.name_ru)] = bearing_type

        # Индекс подшипников базы знаний

        bearing_index = defaultdict(list)

        for pk, fields in knowledge["bearing"].items():
            key = (
                fields["manufacturer"],
                normalize(fields["designation"])
            )

            bearing_index[key].append((pk, fields))

        manufacturer_ids = {
            manufacturer.pk: pk
            for pk, manufacturer in manufacturers.items()
        }

        def reference(model, pk, field="code"):
            if pk is None:
                return None

            return knowledge[model].get(pk, {}).get(field)

        # Чтение старого каталога

        with closing(
            sqlite3.connect(
                legacy_path.as_uri() + "?mode=ro",
                uri=True
            )
        ) as connection:

            connection.row_factory = sqlite3.Row

            rows = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM shop_product ORDER BY id"
                )
            ]

        products = []
        seen = set()

        linked = 0
        unlinked = 0
        skipped = 0

        unmatched_articles = []

        for row in rows:
            article = row["article"].strip()
            manufacturer_name = normalize(row["manufacturer"])

            if not article or not manufacturer_name:
                skipped += 1
                continue

            manufacturer = manufacturers_by_name.get(manufacturer_name)

            if manufacturer is None:
                if len(manufacturer_name) > 20:
                    skipped += 1
                    continue

                manufacturer, _ = Manufacturer.objects.get_or_create(
                    code=manufacturer_name,
                    defaults={
                        "name": row["manufacturer"]
                    }
                )

                manufacturers_by_name[manufacturer_name] = manufacturer

            key = (manufacturer.pk, normalize(article))

            if key in seen:
                skipped += 1
                continue

            seen.add(key)

            # Поиск подшипника в новой базе знаний

            manufacturer_id = manufacturer_ids.get(manufacturer.pk)

            matches = bearing_index.get(
                (manufacturer_id, normalize(article)),
                []
            )

            if not matches and row["knowledge_designation"]:
                matches = bearing_index.get(
                    (
                        manufacturer_id,
                        normalize(row["knowledge_designation"])
                    ),
                    []
                )

            knowledge_id = None

            # Если соответствие найдено однозначно

            if len(matches) == 1:
                knowledge_id, bearing = matches[0]

                dimension = knowledge["standarddimension"][
                    bearing["dimension"]
                ]

                characteristics = {
                    "bearing_type": bearing_types.get(dimension["type"]),

                    "inner_d": dimension["inner_d"],
                    "outer_d": dimension["outer_d"],
                    "width": dimension["width"],
                    "height": dimension["height"],

                    "precision_class": reference(
                        "precisionclass", bearing["precision_class"]
                    ),

                    "seal": reference(
                        "sealtype", bearing["seal"]
                    ),

                    "cage": reference(
                        "cagetype", bearing["cage"]
                    ),

                    "arrangement": reference(
                        "arrangement", bearing["arrangement"]
                    ),

                    "preload": reference(
                        "preloadclass", bearing["preload"]
                    ),

                    "rolling_element": reference(
                        "rollingelementmaterial",
                        bearing["rolling_element_material"],
                        "name_en"
                    ),

                    "contact_angle_deg": bearing["contact_angle_deg"],

                    "Cr_kN": bearing["Cr_kN"],
                    "C0r_kN": bearing["C0r_kN"],
                    "Ca_kN": bearing["Ca_kN"],
                    "C0a_kN": bearing["C0a_kN"],

                    "speed_grease_rpm": bearing["speed_grease_rpm"],
                    "speed_oil_rpm": bearing["speed_oil_rpm"],
                    "speed_oil_air_rpm": bearing["speed_oil_air_rpm"],

                    "mass_kg": bearing["mass_kg"]
                }

                linked += 1

            else:
                # Если подшипник отсутствует в новой базе знаний,
                # сохраняем характеристики старой карточки товара

                characteristics = {
                    "bearing_type": types_by_name.get(
                        normalize(row["bearing_type"])
                    ),

                    "inner_d": row["inner_d"],
                    "outer_d": row["outer_d"],
                    "width": row["width"],
                    "height": row["height"],

                    "precision_class": optional(row["precision_class"]),
                    "seal": optional(row["seal"]),
                    "cage": optional(row["cage"]),
                    "arrangement": optional(row["arrangement"]),
                    "preload": optional(row["preload"]),
                    "rolling_element": optional(row["rolling_element"]),

                    "contact_angle_deg": row["contact_angle_deg"],

                    "Cr_kN": row["Cr_kN"],
                    "C0r_kN": row["C0r_kN"],
                    "Ca_kN": row["Ca_kN"],
                    "C0a_kN": row["C0a_kN"],

                    "speed_grease_rpm": integer(row["speed_grease_rpm"]),
                    "speed_oil_rpm": integer(row["speed_oil_rpm"]),
                    "speed_oil_air_rpm": integer(row["speed_oil_air_rpm"]),

                    "mass_kg": None
                }

                unlinked += 1

                unmatched_articles.append(
                    f"{manufacturer.code}: {article}"
                )

            products.append(
                Product(
                    manufacturer=manufacturer,
                    knowledge_bearing_id=knowledge_id,

                    article=article,
                    name=row["name"] or f"Подшипник {article}",
                    description=row["description"],

                    price=row["price"],
                    stock=max(0, row["stock"] or 0),

                    is_active=True,

                    **characteristics
                )
            )

        # Массовое сохранение товаров

        Product.objects.bulk_create(
            products,
            batch_size=500,
            update_conflicts=True,
            unique_fields=[
                "manufacturer",
                "article"
            ],
            update_fields=[
                "knowledge_bearing_id",
                "bearing_type",
                "name",
                "description",
                "price",
                "stock",
                "inner_d",
                "outer_d",
                "width",
                "height",
                "precision_class",
                "seal",
                "cage",
                "arrangement",
                "preload",
                "rolling_element",
                "contact_angle_deg",
                "Cr_kN",
                "C0r_kN",
                "Ca_kN",
                "C0a_kN",
                "speed_grease_rpm",
                "speed_oil_rpm",
                "speed_oil_air_rpm",
                "mass_kg",
                "updated_at"
            ]
        )

        self.stdout.write("")
        self.stdout.write(f"Производителей: {Manufacturer.objects.count()}")
        self.stdout.write(f"Типов подшипников: {BearingType.objects.count()}")
        self.stdout.write(f"Импортировано товаров: {len(products)}")
        self.stdout.write(f"Связано с базой знаний: {linked}")
        self.stdout.write(f"Не связано с базой знаний: {unlinked}")
        self.stdout.write(f"Пропущено записей: {skipped}")

        if unmatched_articles:
            self.stdout.write("\nАртикулы без связи (первые 20):")

            for article in unmatched_articles[:20]:
                self.stdout.write(article)

        self.stdout.write(
            self.style.SUCCESS("\nИмпорт каталога завершён")
        )