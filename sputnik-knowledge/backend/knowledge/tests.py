from decimal import Decimal

from django.test import TestCase

from .models import (
    Manufacturer,
    BearingType,
    PrecisionClass,
    StandardDimension,
    DesignationCode,
    MissingArticle,
    Bearing,
    SealType,
)

from .parser import parse_article
from .matcher import process_article, find_analogs


class KnowledgeTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.skf = Manufacturer.objects.create(
            code="SKF"
        )

        cls.nsk = Manufacturer.objects.create(
            code="NSK"
        )

        cls.kind = BearingType.objects.create(
            code="ACBB",
            name_ru="Шариковый радиально-упорный",
            is_thrust=False,
        )

        cls.dimension = StandardDimension.objects.create(
            type=cls.kind,
            base_number="7014",
            series="70",
            inner_d=70,
            outer_d=110,
            width=20,
        )

        cls.p4 = PrecisionClass.objects.create(
            code="P4",
            rank=3,
        )

        cls.p2 = PrecisionClass.objects.create(
            code="P2",
            rank=5,
        )

        cls.seal = SealType.objects.create(
            code="2Z",
            name_ru="Металлические шайбы с двух сторон",
        )

        cls.original = Bearing.objects.create(
            manufacturer=cls.skf,
            dimension=cls.dimension,
            designation="7014 CD/P4",
            precision_class=cls.p4,
            contact_angle_deg=15,
            Cr_kN=40,
            C0r_kN=30,
            speed_grease_rpm=10000,
        )

        cls.analog = Bearing.objects.create(
            manufacturer=cls.nsk,
            dimension=cls.dimension,
            designation="7014 TEST",
            precision_class=cls.p2,
            contact_angle_deg=15,
            Cr_kN=45,
            C0r_kN=35,
            speed_grease_rpm=12000,
        )

        for code, target, value in [
            ("CD", "contact_angle_deg", "15"),
            ("C", "contact_angle_deg", "25"),
            ("P4", "precision_class_id", "P4"),
            ("2Z", "seal_id", "2Z"),
        ]:

            DesignationCode.objects.create(
                manufacturer=cls.skf,
                code=code,
                position="suffix",
                target_column=target,
                target_value=value,
                meaning_ru=code,
            )

    def test_exact_search(self):

        result = parse_article("7014 cd/p4")

        self.assertEqual(
            result["status"],
            "exact",
        )

        self.assertEqual(
            result["bearing_id"],
            self.original.pk,
        )

    def test_partial_recognition(self):

        result = parse_article("7014")

        self.assertEqual(result["status"], "partial")

        self.assertEqual(
            result["characteristics"]["d"],
            Decimal("70"),
        )

        self.assertIsNone(
            result["characteristics"]["Cr_kN"]
        )

    def test_parse_new_article(self):

        result = parse_article(
            "7014CD/P4-2Z",
            manufacturer_id=self.skf.pk,
        )

        self.assertEqual(result["status"], "parsed")

        values = result["characteristics"]

        # Код CD имеет приоритет над кодом C.

        self.assertEqual(
            values["contact_angle_deg"],
            Decimal("15"),
        )

        self.assertEqual(
            values["precision_class_id"],
            self.p4.pk,
        )

        self.assertEqual(
            values["seal_id"],
            self.seal.pk,
        )

    def test_missing_registration(self):

        process_article("7014")
        process_article("7014")

        item = MissingArticle.objects.get(
            article="7014"
        )

        self.assertEqual(item.hits, 2)

    def test_existing_article_not_registered(self):

        process_article("7014 CD/P4")

        self.assertFalse(
            MissingArticle.objects.exists()
        )

    def test_higher_load_speed_and_precision(self):

        result = process_article("7014 CD/P4")

        analog = next(
            item for item in result["analogs"]
            if item["id"] == self.analog.pk
        )

        self.assertEqual(analog["status"], "full")

    def test_lower_speed_rejected(self):

        self.analog.speed_grease_rpm = 9000
        self.analog.save()

        result = process_article("7014 CD/P4")

        self.assertNotIn(
            self.analog.pk,
            [item["id"] for item in result["analogs"]],
        )

    def test_unknown_load_is_conditional(self):

        self.analog.Cr_kN = None
        self.analog.save()

        result = process_article("7014 CD/P4")

        analog = next(
            item for item in result["analogs"]
            if item["id"] == self.analog.pk
        )

        self.assertEqual(
            analog["status"],
            "conditional",
        )

        self.assertIn("Cr_kN", analog["unknown"])

    def test_insufficient_geometry(self):

        self.assertEqual(
            find_analogs({
                "type_id": self.kind.pk,
                "d": 70,
            }),
            [],
        )

    def test_ambiguous_manufacturer(self):

        Bearing.objects.create(
            manufacturer=self.nsk,
            dimension=self.dimension,
            designation=self.original.designation,
        )

        result = parse_article(
            self.original.designation
        )

        self.assertEqual(
            result["status"],
            "ambiguous",
        )

        self.assertEqual(len(result["options"]), 2)
