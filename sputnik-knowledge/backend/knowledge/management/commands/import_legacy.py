import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from knowledge.models import (
    Manufacturer,
    BearingType,
    PrecisionClass,
    SealType,
    CageType,
    Arrangement,
    PreloadClass,
    RollingElementMaterial,
    StandardDimension,
    Bearing,
    DesignationCode,
)


class Command(BaseCommand):
    help = "Импорт базы знаний из старого MVP"

    def add_arguments(self, parser):
        parser.add_argument("source")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        path = Path(options["source"]).resolve()
        dry_run = options["dry_run"]

        if not path.is_file():
            raise CommandError(f"Файл не найден: {path}")

        self.report = []

        try:
            with closing(
                sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            ) as source:
                source.row_factory = sqlite3.Row

                self.source = source
                source.execute("BEGIN")

                data = self.prepare_data()

                with transaction.atomic():

                    # Импорт разрешается только в пустую
                    # предметную часть новой базы.
                    for model in data:
                        if model.objects.exists():
                            raise CommandError(
                                f"Таблица {model._meta.db_table} "
                                "уже содержит записи"
                            )

                    for model, objects in data.items():
                        model.objects.bulk_create(
                            objects,
                            batch_size=500,
                        )

                        self.stdout.write(
                            f"{model._meta.db_table}: {len(objects)}"
                        )

                    # Проверяем отложенные внешние ключи.
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SET CONSTRAINTS ALL IMMEDIATE"
                        )

                    if dry_run:
                        transaction.set_rollback(True)
                    else:
                        # После импорта с исходными ID
                        # обновляем последовательности PostgreSQL.
                        statements = connection.ops.sequence_reset_sql(
                            no_style(),
                            list(data),
                        )

                        with connection.cursor() as cursor:
                            for statement in statements:
                                cursor.execute(statement)

            if dry_run:
                self.stdout.write(
                    self.style.SUCCESS(
                        "Пробный импорт завершён. "
                        "Записи не сохранены."
                    )
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        "Импорт успешно завершён."
                    )
                )

        finally:
            Path("import_review.log").write_text(
                "\n".join(self.report),
                encoding="utf-8",
            )

            self.stdout.write(
                f"Замечаний: {len(self.report)}"
            )

            self.stdout.write(
                "Отчёт: import_review.log"
            )

    def rows(self, table):
        return self.source.execute(
            f'SELECT * FROM "{table}" ORDER BY id'
        ).fetchall()

    def required(self, row, field):
        value = row[field]

        if value is None or value == "":
            raise CommandError(
                f"Запись {row['id']}: "
                f"не заполнено обязательное поле {field}"
            )

        return value

    def title(self, row):
        if row["name_ru"]:
            return row["name_ru"]

        self.report.append(
            f"Справочник {row['code']}: "
            "отсутствует русское название"
        )

        return row["code"]

    def decimal(self, value, places, label):
        if value is None or value == "":
            return None

        original = Decimal(str(value))
        result = original.quantize(
            Decimal(1).scaleb(-places)
        )

        if original != result:
            self.report.append(
                f"{label}: округление {original} -> {result}"
            )

        return result

    def integer(self, value, label):
        if value is None:
            return None

        number = Decimal(str(value))

        if number != number.to_integral_value():
            self.report.append(
                f"{label}: дробное значение {value}; "
                "оставлено NULL"
            )
            return None

        return int(number)

    def prepare_data(self):

        data = {}

        # ==========================================
        # Производители
        # ==========================================

        data[Manufacturer] = [
            Manufacturer(
                id=r["id"],
                code=r["code"],
                name=r["name"],
                country=r["country"],
            )
            for r in self.rows("knowledge_manufacturer")
        ]

        for obj in data[Manufacturer]:
            if obj.code.upper() in ("GOST", "ГОСТ"):
                self.report.append(
                    "Старая запись производителя ГОСТ "
                    "сохранена для целостности данных; "
                    "требует отдельного решения"
                )

        # ==========================================
        # Типы подшипников
        # ==========================================

        data[BearingType] = [
            BearingType(
                id=r["id"],
                code=r["code"],
                name_ru=self.title(r),
                is_thrust=bool(
                    self.required(r, "is_thrust")
                ),
            )
            for r in self.rows("knowledge_bearingtype")
        ]

        # ==========================================
        # Классы точности
        # ==========================================

        data[PrecisionClass] = [
            PrecisionClass(
                id=r["id"],
                code=r["code"],
                name_ru=None,
                rank=self.required(r, "rank"),
            )
            for r in self.rows("knowledge_precisionclass")
        ]

        # ==========================================
        # Уплотнения
        # ==========================================

        data[SealType] = [
            SealType(
                id=r["id"],
                code=r["code"],
                name_ru=self.title(r),
            )
            for r in self.rows("knowledge_sealtype")
        ]

        # ==========================================
        # Сепараторы
        # ==========================================

        data[CageType] = [
            CageType(
                id=r["id"],
                code=r["code"],
                name_ru=r["material_ru"] or self.title(r),
            )
            for r in self.rows("knowledge_cagetype")
        ]

        # ==========================================
        # Схемы установки
        # ==========================================

        data[Arrangement] = [
            Arrangement(
                id=r["id"],
                code=r["code"],
                name_ru=self.title(r),
                set_size=r["set_size"],
            )
            for r in self.rows("knowledge_arrangement")
        ]

        # ==========================================
        # Преднатяги
        # ==========================================

        data[PreloadClass] = [
            PreloadClass(
                id=r["id"],
                code=r["code"],
                name_ru=self.title(r),
            )
            for r in self.rows("knowledge_preloadclass")
        ]

        # ==========================================
        # Материалы тел качения
        # ==========================================

        bearings = self.rows("knowledge_bearing")

        translations = {
            "steel": "Сталь",
            "ceramic": "Керамика",
        }

        material_codes = set(translations)

        for r in bearings:
            if r["rolling_element"]:
                material_codes.add(
                    r["rolling_element"].strip().lower()
                )

        material_codes.discard("")

        data[RollingElementMaterial] = []

        material_ids = {}

        for index, code in enumerate(
            sorted(material_codes), start=1
        ):
            if len(code) > 20:
                raise CommandError(
                    f"Слишком длинный код материала: {code}"
                )

            if code not in translations:
                self.report.append(
                    f"Материал {code}: "
                    "требуется русское название"
                )

            data[RollingElementMaterial].append(
                RollingElementMaterial(
                    id=index,
                    name_en=code,
                    name_ru=translations.get(code, code),
                )
            )

            material_ids[code] = index

        # ==========================================
        # Типоразмеры
        # ==========================================

        data[StandardDimension] = []

        for r in self.rows("knowledge_standarddimension"):
            label = f"Типоразмер {r['id']}"

            data[StandardDimension].append(
                StandardDimension(
                    id=r["id"],
                    type_id=r["type_id"],
                    base_number=self.required(
                        r, "base_number"
                    ),
                    series=r["series"] or "",
                    inner_d=self.decimal(
                        r["inner_d"], 4, label
                    ),
                    outer_d=self.decimal(
                        r["outer_d"], 4, label
                    ),
                    width=self.decimal(
                        r["width"], 4, label
                    ),
                    height=self.decimal(
                        r["height"], 4, label
                    ),
                )
            )

        # ==========================================
        # Подшипники
        # ==========================================

        data[Bearing] = []

        for r in bearings:
            label = f"Подшипник {r['id']}"

            material = (
                r["rolling_element"] or ""
            ).strip().lower()

            data[Bearing].append(
                Bearing(
                    id=r["id"],
                    manufacturer_id=r["manufacturer_id"],
                    dimension_id=r["dimension_id"],

                    designation=r["designation"],

                    precision_class_id=r["precision_class_id"],
                    seal_id=r["seal_id"],
                    cage_id=r["cage_id"],
                    arrangement_id=r["arrangement_id"],
                    preload_id=r["preload_id"],

                    contact_angle_deg=self.decimal(
                        r["contact_angle_deg"], 2, label
                    ),

                    rolling_element_material_id=(
                        material_ids.get(material)
                    ),

                    Cr_kN=self.decimal(
                        r["Cr_kN"], 4, label
                    ),
                    C0r_kN=self.decimal(
                        r["C0r_kN"], 4, label
                    ),
                    Ca_kN=self.decimal(
                        r["Ca_kN"], 4, label
                    ),
                    C0a_kN=self.decimal(
                        r["C0a_kN"], 4, label
                    ),

                    speed_grease_rpm=self.integer(
                        r["speed_grease_rpm"], label
                    ),
                    speed_oil_rpm=self.integer(
                        r["speed_oil_rpm"], label
                    ),
                    speed_oil_air_rpm=self.integer(
                        r["speed_oil_air_rpm"], label
                    ),

                    mass_kg=None,
                )
            )

        # ==========================================
        # Правила парсинга
        # ==========================================

        data[DesignationCode] = self.prepare_rules(data)

        return data

    def prepare_rules(self, data):

        aliases = {
            "precision_class": "precision_class_id",
            "precision": "precision_class_id",
            "seal": "seal_id",
            "cage": "cage_id",
            "arrangement": "arrangement_id",
            "preload": "preload_id",
            "rolling_element": "rolling_element_material_id",
            "rolling_element_material": (
                "rolling_element_material_id"
            ),
        }

        references = {
            "precision_class_id": {
                x.code: x.name_ru or x.code
                for x in data[PrecisionClass]
            },
            "seal_id": {
                x.code: x.name_ru
                for x in data[SealType]
            },
            "cage_id": {
                x.code: x.name_ru
                for x in data[CageType]
            },
            "arrangement_id": {
                x.code: x.name_ru
                for x in data[Arrangement]
            },
            "preload_id": {
                x.code: x.name_ru
                for x in data[PreloadClass]
            },
            "rolling_element_material_id": {
                x.name_en: x.name_ru
                for x in data[RollingElementMaterial]
            },
        }

        rules = {}
        conflicts = set()

        def add_rule(
            manufacturer_id,
            position,
            code,
            target,
            value,
            meaning,
            active,
            source_label,
        ):

            if target in references:
                if target == "rolling_element_material_id":
                    value = value.lower()

                if value not in references[target]:
                    self.report.append(
                        f"{source_label}: "
                        f"неизвестное значение {target}={value}"
                    )
                    return

                meaning = (
                    meaning or references[target][value]
                )

            elif target == "contact_angle_deg":
                try:
                    angle = Decimal(value)

                    if not angle.is_finite():
                        raise ValueError()

                    if not 0 <= angle <= 90:
                        raise ValueError()

                except (ValueError, ArithmeticError):
                    self.report.append(
                        f"{source_label}: "
                        "некорректный угол контакта"
                    )
                    return

                value = format(angle.normalize(), "f")
                meaning = meaning or f"Угол контакта {value}°"

            else:
                self.report.append(
                    f"{source_label}: "
                    f"характеристика {target} не используется"
                )
                return

            key = (
                manufacturer_id,
                position,
                code,
                target,
            )

            if key in conflicts:
                return

            previous = rules.get(key)

            if previous is not None:
                if (
                    previous.target_value != value
                    or previous.is_active != active
                ):
                    del rules[key]
                    conflicts.add(key)

                    self.report.append(
                        f"{source_label}: "
                        f"конфликт правил {key}; "
                        "требуется проверка"
                    )

                return

            rules[key] = DesignationCode(
                manufacturer_id=manufacturer_id,
                position=position,
                code=code,
                target_column=target,
                target_value=value,
                meaning_ru=meaning,
                is_active=active,
            )

        # Обычные правила парсинга.

        for r in self.rows("knowledge_designationcode"):
            label = f"Правило {r['id']}"

            if (
                not r["manufacturer_id"]
                or r["system_id"]
                or r["bearing_type_id"]
                or r["series"]
            ):
                self.report.append(
                    f"{label}: особая область применения; "
                    "не импортировано"
                )
                continue

            if not (
                r["code"]
                and r["target_column"]
                and r["target_value"]
            ):
                self.report.append(
                    f"{label}: неполное правило"
                )
                continue

            targets = r["target_column"].split(";")
            values = r["target_value"].split(";")

            if len(targets) != len(values):
                self.report.append(
                    f"{label}: некорректное составное правило"
                )
                continue

            position = r["position"]

            if position not in ("prefix", "suffix"):
                position = "any"

            for target, value in zip(targets, values):
                target = target.strip()
                value = value.strip()

                target = aliases.get(target, target)

                if not value:
                    self.report.append(
                        f"{label}: пустое значение"
                    )
                    continue

                add_rule(
                    manufacturer_id=r["manufacturer_id"],
                    position=position,
                    code=r["code"].strip(),
                    target=target,
                    value=value,
                    meaning=(
                        r["meaning_ru"]
                        if len(targets) == 1
                        else None
                    ),
                    active=bool(r["is_active"]),
                    source_label=label,
                )

        # Заводские коды классов точности.

        precision_codes = {
            obj.id: obj.code
            for obj in data[PrecisionClass]
        }

        for r in self.rows("knowledge_precisionmakercode"):
            code = precision_codes.get(
                r["precision_class_id"]
            )

            label = f"Заводской код точности {r['id']}"

            if not code:
                self.report.append(
                    f"{label}: класс точности не найден"
                )
                continue

            add_rule(
                manufacturer_id=r["manufacturer_id"],
                position="any",
                code=r["maker_code"].strip(),
                target="precision_class_id",
                value=code,
                meaning=f"Класс точности {code}",
                active=True,
                source_label=label,
            )

        result = list(rules.values())

        for index, rule in enumerate(result, start=1):
            rule.id = index

        return result
