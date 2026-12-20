import re
from decimal import Decimal, InvalidOperation
from collections import defaultdict

from django.db.models import F
from django.utils import timezone

from .models import (
    Manufacturer,
    BearingType,
    Bearing,
    StandardDimension,
    DesignationCode,
    PrecisionClass,
    SealType,
    CageType,
    Arrangement,
    PreloadClass,
    RollingElementMaterial,
    MissingArticle,
    normalized_expression,
)



REFERENCES = {
    "precision_class_id": PrecisionClass,
    "seal_id": SealType,
    "cage_id": CageType,
    "arrangement_id": Arrangement,
    "preload_id": PreloadClass,
    "rolling_element_material_id": RollingElementMaterial,
}



FIELDS = (
    "precision_class_id",
    "seal_id",
    "cage_id",
    "arrangement_id",
    "preload_id",
    "rolling_element_material_id",
    "contact_angle_deg",
    "Cr_kN",
    "C0r_kN",
    "Ca_kN",
    "C0a_kN",
    "speed_grease_rpm",
    "speed_oil_rpm",
    "speed_oil_air_rpm",
    "mass_kg",
)


def normalize(article):

    return re.sub(r"\s+", "", article).upper()


def bearing_queryset():

    return Bearing.objects.select_related(
        "manufacturer",
        "dimension__type",
        "precision_class",
        "seal",
        "cage",
        "arrangement",
        "preload",
        "rolling_element_material",
    ).exclude(
        manufacturer__code__iexact="GOST"
    ).exclude(
        manufacturer__code="ГОСТ"
    )


def dimension_values(dimension):

    return {
        "type_id": dimension.type_id,
        "type": dimension.type.name_ru,
        "is_thrust": dimension.type.is_thrust,
        "base_number": dimension.base_number,
        "series": dimension.series,
        "d": dimension.inner_d,
        "D": dimension.outer_d,
        "B": dimension.width,
        "H": dimension.height,
    }


def bearing_values(bearing):

    values = dimension_values(bearing.dimension)

    for field in FIELDS:
        values[field] = getattr(bearing, field)

    return values


def dimension_option(dimension):
    return {
        "id": dimension.pk,
        **dimension_values(dimension),
    }


def find_exact_bearings(article, manufacturer_id=None):

    qs = bearing_queryset().alias(
        normalized=normalized_expression("designation")
    ).filter(
        normalized=normalize(article)
    )

    if manufacturer_id is not None:
        qs = qs.filter(
            manufacturer_id=manufacturer_id
        )

    return list(qs.order_by("manufacturer_id", "pk"))


def find_dimensions(article):
    text = normalize(article)

    fragments = {
        text[start:end]
        for start in range(len(text))
        for end in range(
            start + 1,
            min(len(text), start + 50) + 1
        )
    }

    dimensions = list(
        StandardDimension.objects.select_related("type")
        .alias(
            normalized=normalized_expression("base_number")
        )
        .filter(normalized__in=fragments)
    )

    if not dimensions:
        return []

    longest = max(
        len(normalize(item.base_number))
        for item in dimensions
    )

    return [
        item
        for item in dimensions
        if len(normalize(item.base_number)) == longest
    ]


def convert_rule_value(target, value):

    if target in REFERENCES:
        model = REFERENCES[target]

        field = (
            "name_en"
            if model is RollingElementMaterial
            else "code"
        )

        return model.objects.filter(
            **{field: value}
        ).values_list("pk", flat=True).first()

    if target == "contact_angle_deg":
        try:
            angle = Decimal(value)

            if angle.is_finite() and 0 <= angle <= 90:
                return angle

        except (ValueError, InvalidOperation):
            pass

    return None


def parse_extra_codes(text, position, rules):

    text = normalize(text)

    groups = defaultdict(list)

    for rule in rules:

        if rule.position not in ("any", position):
            continue

        code = normalize(rule.code)

        if code:
            groups[code].append(rule)

    codes = sorted(
        groups,
        key=lambda value: (-len(value), value)
    )

    matched = []
    unknown = []
    index = 0

    while index < len(text):

        found = next(
            (
                code for code in codes
                if text.startswith(code, index)
            ),
            None,
        )

        if found is not None:

            matched.extend(groups[found])
            index += len(found)

        else:

            if text[index] not in "/-.":
                unknown.append(text[index])

            index += 1

    return matched, "".join(unknown)


def parse_article(
    article,
    manufacturer_id=None,
    dimension_id=None,
    bearing_id=None,
):

    article = article.strip()

    if not article or len(article) > 150:
        raise ValueError("Некорректный артикул")

    result = {
        "article": article,
        "manufacturer_id": manufacturer_id,
        "manufacturer": None,
        "bearing_id": None,
        "dimension_id": None,
        "catalog_found": False,
        "status": "unrecognized",
        "characteristics": {
            field: None for field in FIELDS
        },
        "options": [],
        "parsed_rules": [],
        "warnings": [],
    }


    if manufacturer_id is not None:

        manufacturer = Manufacturer.objects.filter(
            pk=manufacturer_id
        ).exclude(
            code__iexact="GOST"
        ).exclude(
            code="ГОСТ"
        ).first()

        if manufacturer is None:
            raise ValueError(
                "Производитель не найден"
            )

        result["manufacturer"] = manufacturer.code

    exact = find_exact_bearings(
        article,
        manufacturer_id,
    )

    if bearing_id is not None:
        exact = [
            item for item in exact
            if item.pk == bearing_id
        ]

        if not exact:
            raise ValueError(
                "Карточка не соответствует артикулу"
            )

    if exact:
        result["catalog_found"] = True

    if len(exact) == 1:

        bearing = exact[0]

        result.update({
            "manufacturer_id": bearing.manufacturer_id,
            "manufacturer": bearing.manufacturer.code,
            "bearing_id": bearing.pk,
            "dimension_id": bearing.dimension_id,
            "status": "exact",
            "characteristics": bearing_values(bearing),
        })

        return result

    if len(exact) > 1:

        result["status"] = "ambiguous"

        result["options"] = [
            {
                "bearing_id": item.pk,
                "manufacturer_id": item.manufacturer_id,
                "manufacturer": item.manufacturer.code,
                "designation": item.designation,
            }
            for item in exact
        ]

        return result

    dimensions = find_dimensions(article)

    if dimension_id is not None:

        dimensions = [
            item for item in dimensions
            if item.pk == dimension_id
        ]

        if not dimensions:
            raise ValueError(
                "Типоразмер не соответствует артикулу"
            )

    if not dimensions:

        result["warnings"].append(
            "Базовое обозначение не найдено"
        )

        return result

    if len(dimensions) > 1:

        result["status"] = "ambiguous"

        result["options"] = [
            dimension_option(item)
            for item in dimensions
        ]

        return result

    dimension = dimensions[0]

    result["dimension_id"] = dimension.pk

    result["characteristics"].update(
        dimension_values(dimension)
    )

    result["status"] = "partial"

    text = normalize(article)
    base = normalize(dimension.base_number)

    index = text.find(base)

    prefix = text[:index]
    suffix = text[index + len(base):]

    if text.find(base, index + 1) != -1:

        result["warnings"].append(
            "Неоднозначное положение "
            "базового обозначения"
        )

        return result

    if manufacturer_id is None:
        result["warnings"].append(
            "Производитель не определён. "
            "Применяются правила всех производителей"
        )

    if not prefix and not suffix:
        return result

    rules_queryset = DesignationCode.objects.select_related(
        "manufacturer"
    ).filter(
        is_active=True
    ).exclude(
        manufacturer__code__iexact="GOST"
    ).exclude(
        manufacturer__code="ГОСТ"
    )

    if manufacturer_id is not None:
        rules_queryset = rules_queryset.filter(
            manufacturer_id=manufacturer_id
        )

    rules = list(rules_queryset)

    prefix_rules, unknown_prefix = parse_extra_codes(
        prefix,
        "prefix",
        rules,
    )

    suffix_rules, unknown_suffix = parse_extra_codes(
        suffix,
        "suffix",
        rules,
    )

    resolved = {}
    conflicts = set()
    invalid_rule = False


    if manufacturer_id is None:
        for matched_rules in (prefix_rules, suffix_rules):

            rules_by_code = defaultdict(list)

            for rule in matched_rules:
                rules_by_code[normalize(rule.code)].append(rule)

            for code, code_rules in rules_by_code.items():
                targets_by_manufacturer = defaultdict(set)

                for rule in code_rules:
                    targets_by_manufacturer[
                        rule.manufacturer_id
                    ].add(rule.target_column)

                target_sets = list(
                    targets_by_manufacturer.values()
                )

                if len(target_sets) > 1:
                    common_targets = set.intersection(*target_sets)
                    all_targets = set.union(*target_sets)

                    conflicts.update(
                        all_targets - common_targets
                    )

    for rule in prefix_rules + suffix_rules:

        target = rule.target_column

        value = convert_rule_value(
            target,
            rule.target_value,
        )

        if value is None:

            invalid_rule = True

            result["warnings"].append(
                f"Некорректное правило: {rule.code}"
            )

            continue

        if target in resolved:
            if resolved[target] != value:
                conflicts.add(target)
        else:
            resolved[target] = value

        result["parsed_rules"].append({
            "manufacturer": rule.manufacturer.code,
            "code": rule.code,
            "characteristic": target,
            "value": rule.target_value,
            "meaning": rule.meaning_ru,
        })

    for target, value in resolved.items():

        if target not in conflicts:
            result["characteristics"][target] = value

    for target in conflicts:
        result["warnings"].append(
            f"Неоднозначная характеристика: {target}"
        )

    unknown = unknown_prefix + unknown_suffix

    if unknown:
        result["warnings"].append(
            f"Нераспознанные символы: {unknown}"
        )

    if not unknown and not conflicts and not invalid_rule:
        result["status"] = "parsed"

    return result


def register_missing(parsed):
    if parsed["catalog_found"]:
        return

    status = parsed["status"]

    if status == "ambiguous":
        status = "unrecognized"

    item, created = MissingArticle.objects.get_or_create(
        manufacturer_id=parsed["manufacturer_id"],
        article=normalize(parsed["article"]),
        defaults={
            "recognition_status": status,
            "hits": 1,
        },
    )

    if not created:

        MissingArticle.objects.filter(pk=item.pk).update(
            hits=F("hits") + 1,
            last_seen=timezone.now(),
            recognition_status=status,
        )
