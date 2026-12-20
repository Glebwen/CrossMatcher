from decimal import Decimal

from django.test import TestCase

from .models import (
    Manufacturer,
    BearingType,
    StandardDimension,
    Bearing,
    PrecisionClass,
    SealType,
    CageType,
    Arrangement,
    PreloadClass,
    RollingElementMaterial,
    DesignationCode,
    MissingArticle,
)

from .parser import parse_article, bearing_values
from .matcher import find_analogs, process_article


class KnowledgeTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        # Производители

        cls.fag = Manufacturer.objects.create(
            code="FAG",
            name="FAG"
        )

        cls.hbb = Manufacturer.objects.create(
            code="HBB",
            name="HBB"
        )

        cls.nsk = Manufacturer.objects.create(
            code="NSK",
            name="NSK"
        )

        # Типы подшипников

        cls.radial_type = BearingType.objects.create(
            code="ACBB",
            name_ru="Шариковый радиально-упорный",
            is_thrust=False
        )

        cls.thrust_type = BearingType.objects.create(
            code="TBB",
            name_ru="Шариковый упорный",
            is_thrust=True
        )

        # Классы точности

        cls.p5 = PrecisionClass.objects.create(
            code="P5",
            name_ru="Класс точности 5",
            rank=3
        )

        cls.p4 = PrecisionClass.objects.create(
            code="P4",
            name_ru="Класс точности 4",
            rank=4
        )

        cls.p2 = PrecisionClass.objects.create(
            code="P2",
            name_ru="Класс точности 2",
            rank=5
        )

        # Справочники характеристик

        cls.open_seal = SealType.objects.create(
            code="OPEN",
            name_ru="Открытый"
        )

        cls.closed_seal = SealType.objects.create(
            code="2RS",
            name_ru="Двустороннее резиновое уплотнение"
        )

        cls.cage = CageType.objects.create(
            code="PHENOLIC",
            name_ru="Текстолитовый"
        )

        cls.arrangement = Arrangement.objects.create(
            code="SU",
            name_ru="Одиночный универсальный",
            set_size=1
        )

        cls.preload = PreloadClass.objects.create(
            code="L",
            name_ru="Лёгкий преднатяг"
        )

        cls.steel = RollingElementMaterial.objects.create(
            name_en="steel",
            name_ru="Сталь"
        )

        # Типоразмеры

        cls.dimension = StandardDimension.objects.create(
            type=cls.radial_type,
            base_number="7014",
            series="70",
            inner_d=70,
            outer_d=110,
            width=20
        )

        cls.thrust_dimension = StandardDimension.objects.create(
            type=cls.thrust_type,
            base_number="51114",
            series="511",
            inner_d=70,
            outer_d=100,
            height=21
        )

        # Исходный подшипник

        cls.original = Bearing.objects.create(
            manufacturer=cls.fag,
            dimension=cls.dimension,

            designation="7014-P4-TEST",

            precision_class=cls.p4,
            seal=cls.open_seal,
            cage=cls.cage,
            arrangement=cls.arrangement,
            preload=cls.preload,

            contact_angle_deg=15,
            rolling_element_material=cls.steel,

            Cr_kN=40,
            C0r_kN=30,

            speed_grease_rpm=10000,
            speed_oil_rpm=15000
        )

        # Правила парсинга

        DesignationCode.objects.create(
            manufacturer=cls.fag,
            code="P4",
            position="suffix",
            target_column="precision_class_id",
            target_value="P4",
            meaning_ru="Класс точности 4",
            is_active=True
        )

        DesignationCode.objects.create(
            manufacturer=cls.hbb,
            code="P4",
            position="suffix",
            target_column="precision_class_id",
            target_value="P4",
            meaning_ru="Класс точности 4",
            is_active=True
        )

        DesignationCode.objects.create(
            manufacturer=cls.fag,
            code="2RS",
            position="suffix",
            target_column="seal_id",
            target_value="2RS",
            meaning_ru="Двустороннее уплотнение",
            is_active=True
        )

    # Создание кандидата с характеристиками исходного подшипника

    def create_candidate(self, **changes):

        values = {
            "manufacturer": self.hbb,
            "dimension": self.dimension,
            "designation": "7014-ANALOG",

            "precision_class": self.p4,
            "seal": self.open_seal,
            "cage": self.cage,
            "arrangement": self.arrangement,
            "preload": self.preload,

            "contact_angle_deg": 15,
            "rolling_element_material": self.steel,

            "Cr_kN": 40,
            "C0r_kN": 30,

            "speed_grease_rpm": 10000,
            "speed_oil_rpm": 15000
        }

        values.update(changes)

        return Bearing.objects.create(**values)

    def get_analogs(self):
        return find_analogs(
            bearing_values(self.original),
            exclude_id=self.original.pk
        )

    # ==================================
    # ПАРСИНГ
    # ==================================

    def test_exact_bearing(self):

        result = parse_article(
            "7014-P4-TEST",
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(result["status"], "exact")
        self.assertTrue(result["catalog_found"])
        self.assertEqual(
            result["bearing_id"],
            self.original.pk
        )

    def test_normalized_article(self):

        result = parse_article(" 7014 - p4 - test ")

        self.assertEqual(result["status"], "exact")
        self.assertEqual(
            result["bearing_id"],
            self.original.pk
        )

    def test_base_number(self):

        result = parse_article("7014")

        self.assertEqual(result["status"], "partial")
        self.assertFalse(result["catalog_found"])

        values = result["characteristics"]

        self.assertEqual(values["type_id"], self.radial_type.pk)
        self.assertEqual(values["d"], 70)
        self.assertEqual(values["D"], 110)
        self.assertEqual(values["B"], 20)

    def test_multiple_designation_codes(self):

        result = parse_article(
            "7014P42RS",
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(result["status"], "parsed")

        self.assertEqual(
            result["characteristics"]["precision_class_id"],
            self.p4.pk
        )

        self.assertEqual(
            result["characteristics"]["seal_id"],
            self.closed_seal.pk
        )

    def test_parsing_without_manufacturer(self):

        result = parse_article("7014P4")

        self.assertEqual(result["status"], "parsed")

        self.assertEqual(
            result["characteristics"]["precision_class_id"],
            self.p4.pk
        )

        self.assertIsNone(result["manufacturer_id"])

    def test_conflicting_rules(self):

        DesignationCode.objects.create(
            manufacturer=self.nsk,
            code="P4",
            position="suffix",
            target_column="precision_class_id",
            target_value="P5",
            meaning_ru="Тестовое конфликтующее правило",
            is_active=True
        )

        result = parse_article("7014P4")

        self.assertEqual(result["status"], "partial")

        self.assertIsNone(
            result["characteristics"]["precision_class_id"]
        )

    def test_inactive_rules(self):

        DesignationCode.objects.filter(
            manufacturer=self.fag,
            code="P4"
        ).update(is_active=False)

        result = parse_article(
            "7014P4",
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(result["status"], "partial")

        self.assertIsNone(
            result["characteristics"]["precision_class_id"]
        )

    def test_invalid_rule_position(self):

        result = parse_article(
            "P47014",
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(result["status"], "partial")

        self.assertIsNone(
            result["characteristics"]["precision_class_id"]
        )

    def test_unknown_suffix(self):

        result = parse_article(
            "7014P4XYZ",
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(result["status"], "partial")

        self.assertEqual(
            result["characteristics"]["precision_class_id"],
            self.p4.pk
        )

    def test_unknown_article(self):

        result = parse_article("ZXQ999999")

        self.assertEqual(
            result["status"],
            "unrecognized"
        )

    def test_longest_base_number(self):

        StandardDimension.objects.create(
            type=self.radial_type,
            base_number="14",
            series="TEST",
            inner_d=10,
            outer_d=20,
            width=5
        )

        result = parse_article("7014P4")

        self.assertEqual(
            result["dimension_id"],
            self.dimension.pk
        )

    def test_ambiguous_exact_bearing(self):

        candidate = self.create_candidate(
            designation=self.original.designation
        )

        result = parse_article(
            self.original.designation
        )

        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(len(result["options"]), 2)

        result = parse_article(
            self.original.designation,
            bearing_id=candidate.pk
        )

        self.assertEqual(result["status"], "exact")
        self.assertEqual(result["bearing_id"], candidate.pk)

    # ==================================
    # ОТСУТСТВУЮЩИЕ АРТИКУЛЫ
    # ==================================

    def test_register_missing_article(self):

        process_article("7014P4")

        item = MissingArticle.objects.get(
            article="7014P4"
        )

        self.assertEqual(
            item.recognition_status,
            "parsed"
        )

        self.assertEqual(item.hits, 1)

    def test_missing_article_counter(self):

        process_article("7014P4")
        process_article("7014P4")
        process_article("7014 P4")

        self.assertEqual(
            MissingArticle.objects.count(),
            1
        )

        self.assertEqual(
            MissingArticle.objects.get().hits,
            3
        )

    def test_existing_article_not_registered(self):

        process_article(
            self.original.designation,
            manufacturer_id=self.fag.pk
        )

        self.assertEqual(
            MissingArticle.objects.count(),
            0
        )

    # ==================================
    # КРОСС-ПОДБОР
    # ==================================

    def test_full_analog(self):

        candidate = self.create_candidate()

        results = self.get_analogs()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], candidate.pk)
        self.assertEqual(results[0]["status"], "full")

    def test_exclude_original(self):

        results = self.get_analogs()

        self.assertEqual(results, [])

    def test_wrong_dimensions(self):

        dimension = StandardDimension.objects.create(
            type=self.radial_type,
            base_number="7015",
            series="70",
            inner_d=75,
            outer_d=115,
            width=20
        )

        self.create_candidate(dimension=dimension)

        self.assertEqual(self.get_analogs(), [])

    def test_wrong_width(self):

        dimension = StandardDimension.objects.create(
            type=self.radial_type,
            base_number="TEST-WIDTH",
            series="TEST",
            inner_d=70,
            outer_d=110,
            width=25
        )

        self.create_candidate(dimension=dimension)

        self.assertEqual(self.get_analogs(), [])

    def test_wrong_bearing_type(self):

        self.create_candidate(
            dimension=self.thrust_dimension
        )

        self.assertEqual(self.get_analogs(), [])

    def test_worse_precision(self):

        self.create_candidate(
            precision_class=self.p5
        )

        self.assertEqual(self.get_analogs(), [])

    def test_better_precision(self):

        self.create_candidate(
            precision_class=self.p2
        )

        results = self.get_analogs()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["status"], "full")

        improved = results[0]["improved"]

        self.assertTrue(any(
            item["field"] == "precision_class_id"
            for item in improved
        ))

    def test_lower_load_capacity(self):

        self.create_candidate(Cr_kN=30)

        self.assertEqual(self.get_analogs(), [])

    def test_higher_load_capacity(self):

        self.create_candidate(
            Cr_kN=45,
            C0r_kN=35
        )

        results = self.get_analogs()

        self.assertEqual(results[0]["status"], "full")

        fields = {
            item["field"]
            for item in results[0]["improved"]
        }

        self.assertIn("Cr_kN", fields)
        self.assertIn("C0r_kN", fields)

    def test_lower_speed(self):

        self.create_candidate(
            speed_grease_rpm=8000
        )

        self.assertEqual(self.get_analogs(), [])

    def test_higher_speed(self):

        self.create_candidate(
            speed_grease_rpm=12000
        )

        results = self.get_analogs()

        self.assertEqual(results[0]["status"], "full")

        self.assertTrue(any(
            item["field"] == "speed_grease_rpm"
            for item in results[0]["improved"]
        ))

    def test_different_contact_angle(self):

        self.create_candidate(
            contact_angle_deg=25
        )

        results = self.get_analogs()

        self.assertEqual(
            results[0]["status"],
            "conditional"
        )

        self.assertTrue(any(
            item["field"] == "contact_angle_deg"
            for item in results[0]["differences"]
        ))

    def test_different_seal(self):

        self.create_candidate(
            seal=self.closed_seal
        )

        results = self.get_analogs()

        self.assertEqual(
            results[0]["status"],
            "conditional"
        )

        self.assertTrue(any(
            item["field"] == "seal_id"
            for item in results[0]["differences"]
        ))

    def test_unknown_precision(self):

        self.create_candidate(
            precision_class=None
        )

        results = self.get_analogs()

        self.assertEqual(
            results[0]["status"],
            "conditional"
        )

        self.assertIn(
            "precision_class_id",
            results[0]["unknown"]
        )

    def test_unknown_load_capacity(self):

        self.create_candidate(Cr_kN=None)

        results = self.get_analogs()

        self.assertEqual(
            results[0]["status"],
            "conditional"
        )

        self.assertIn(
            "Cr_kN",
            results[0]["unknown"]
        )

    def test_unknown_speed(self):

        self.create_candidate(
            speed_grease_rpm=None
        )

        results = self.get_analogs()

        self.assertEqual(
            results[0]["status"],
            "conditional"
        )

    def test_incomplete_geometry(self):

        original = bearing_values(self.original)
        original["B"] = None

        self.create_candidate()

        results = find_analogs(
            original,
            exclude_id=self.original.pk
        )

        self.assertEqual(results, [])

    def test_result_ordering(self):

        conditional = self.create_candidate(
            designation="A-CONDITIONAL",
            contact_angle_deg=25
        )

        full = self.create_candidate(
            designation="Z-FULL"
        )

        results = self.get_analogs()

        self.assertEqual(results[0]["id"], full.pk)
        self.assertEqual(results[1]["id"], conditional.pk)

    # ==================================
    # УПОРНЫЕ ПОДШИПНИКИ
    # ==================================

    def test_thrust_bearing_matching(self):

        original = Bearing.objects.create(
            manufacturer=self.fag,
            dimension=self.thrust_dimension,
            designation="51114-FAG",

            precision_class=self.p4,

            Ca_kN=60,
            C0a_kN=100,
            speed_grease_rpm=3000
        )

        candidate = Bearing.objects.create(
            manufacturer=self.hbb,
            dimension=self.thrust_dimension,
            designation="51114-HBB",

            precision_class=self.p4,

            Ca_kN=60,
            C0a_kN=100,
            speed_grease_rpm=3000
        )

        results = find_analogs(
            bearing_values(original),
            exclude_id=original.pk
        )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], candidate.pk)
        self.assertEqual(results[0]["status"], "full")

    def test_thrust_bearing_lower_axial_load(self):

        original = Bearing.objects.create(
            manufacturer=self.fag,
            dimension=self.thrust_dimension,
            designation="51114-FAG",

            precision_class=self.p4,

            Ca_kN=60,
            C0a_kN=100,
            speed_grease_rpm=3000
        )

        Bearing.objects.create(
            manufacturer=self.hbb,
            dimension=self.thrust_dimension,
            designation="51114-HBB",

            precision_class=self.p4,

            Ca_kN=40,
            C0a_kN=100,
            speed_grease_rpm=3000
        )

        results = find_analogs(
            bearing_values(original),
            exclude_id=original.pk
        )

        self.assertEqual(results, [])