from rest_framework import serializers

from .models import BearingType
from .parser import REFERENCES


class ManualCharacteristicsSerializer(serializers.Serializer):

    def get_fields(self):
        fields = {}

        for name in ("type_id", *REFERENCES):
            fields[name] = serializers.IntegerField(
                required=False,
                allow_null=True,
                min_value=1,
                max_value=2147483647,
            )

        for name in ("d", "D", "B", "H"):
            fields[name] = serializers.DecimalField(
                max_digits=12,
                decimal_places=4,
                required=False,
                allow_null=True,
                min_value=0.0001,
            )

        for name in ("Cr_kN", "C0r_kN", "Ca_kN", "C0a_kN"):
            fields[name] = serializers.DecimalField(
                max_digits=12,
                decimal_places=4,
                required=False,
                allow_null=True,
                min_value=0,
            )

        for name in (
            "speed_grease_rpm",
            "speed_oil_rpm",
            "speed_oil_air_rpm",
        ):
            fields[name] = serializers.IntegerField(
                required=False,
                allow_null=True,
                min_value=0,
                max_value=2147483647,
            )

        fields["contact_angle_deg"] = serializers.DecimalField(
            max_digits=6,
            decimal_places=2,
            min_value=0,
            max_value=90,
            required=False,
            allow_null=True,
        )

        return fields

    def validate(self, attrs):

        references = {
            "type_id": BearingType,
            **REFERENCES,
        }

        for name, model in references.items():

            value = attrs.get(name)

            if value is not None:

                if not model.objects.filter(pk=value).exists():

                    raise serializers.ValidationError({
                        name: "Значение отсутствует в справочнике"
                    })

        return attrs


class ParseRequestSerializer(serializers.Serializer):

    article = serializers.CharField(
        max_length=150
    )

    manufacturer_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=2147483647,
    )

    dimension_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=2147483647,
    )

    bearing_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=2147483647,
    )


class MatchRequestSerializer(ParseRequestSerializer):

    article = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        default="",
    )

    characteristics = ManualCharacteristicsSerializer(
        required=False,
    )

    def validate(self, attrs):

        if (
            not attrs.get("article")
            and not attrs.get("characteristics")
        ):
            raise serializers.ValidationError(
                "Укажите артикул или характеристики подшипника"
            )

        if not attrs.get("article"):

            if any(
                attrs.get(field) is not None
                for field in (
                    "manufacturer_id",
                    "dimension_id",
                    "bearing_id",
                )
            ):
                raise serializers.ValidationError(
                    "Для ручного подбора укажите характеристики"
                )

        return attrs


class BearingFilterSerializer(serializers.Serializer):

    article = serializers.CharField(
        max_length=150,
        required=False,
    )

    manufacturer = serializers.CharField(
        max_length=20,
        required=False,
    )

    manufacturer_id = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=2147483647,
    )
