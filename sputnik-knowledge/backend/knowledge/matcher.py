from .models import BearingType, PrecisionClass

from .parser import (
    REFERENCES,
    bearing_queryset,
    bearing_values,
    parse_article,
    register_missing,
)

RADIAL_LOADS = (
    "Cr_kN",
    "C0r_kN",
)

AXIAL_LOADS = (
    "Ca_kN",
    "C0a_kN",
)

SPEEDS = (
    "speed_grease_rpm",
    "speed_oil_rpm",
    "speed_oil_air_rpm",
)

ADDITIONAL = (
    "contact_angle_deg",
    "preload_id",
    "arrangement_id",
    "seal_id",
    "cage_id",
    "rolling_element_material_id",
)


LABELS = {
    "type_id": "Тип подшипника",
    "d": "Внутренний диаметр",
    "D": "Наружный диаметр",
    "B": "Ширина",
    "H": "Высота",

    "precision_class_id": "Класс точности",

    "Cr_kN": "Радиальная динамическая грузоподъёмность",
    "C0r_kN": "Радиальная статическая грузоподъёмность",
    "Ca_kN": "Осевая динамическая грузоподъёмность",
    "C0a_kN": "Осевая статическая грузоподъёмность",

    "speed_grease_rpm": "Скорость при пластичной смазке",
    "speed_oil_rpm": "Скорость при масляной смазке",
    "speed_oil_air_rpm": "Скорость при смазке масло-воздух",

    "contact_angle_deg": "Угол контакта",
    "preload_id": "Преднатяг",
    "arrangement_id": "Схема установки",
    "seal_id": "Тип уплотнения",
    "cage_id": "Тип сепаратора",
    "rolling_element_material_id": "Материал тел качения",
}


def difference(field, original, candidate):
    return {
        "field": field,
        "label": LABELS.get(field, field),
        "original": original,
        "candidate": candidate,
    }

def add_reference_labels(results):

    for field, model in REFERENCES.items():

        entries = [
            item
            for result in results
            for group in ("differences", "improved")
            for item in result[group]
            if item["field"] == field
        ]

        if not entries:
            continue

        ids = {
            item[key]
            for item in entries
            for key in ("original", "candidate")
            if item[key] is not None
        }

        references = model.objects.in_bulk(ids)

        for item in entries:

            for key in ("original", "candidate"):

                reference = references.get(item[key])

                if reference is None:
                    continue

                code = getattr(
                    reference,
                    "code",
                    getattr(reference, "name_en", "")
                )

                item[f"{key}_label"] = (
                    f"{code} — {reference.name_ru}"
                    if code
                    else reference.name_ru
                )


def find_analogs(original, exclude_id=None):

    bearing_type = BearingType.objects.filter(
        pk=original.get("type_id")
    ).first()

    if bearing_type is None:
        return []

    axial_size = (
        "H" if bearing_type.is_thrust else "B"
    )

    geometry = [
        "type_id",
        "d",
        "D",
        axial_size,
    ]


    if any(
        original.get(field) is None
        for field in geometry
    ):
        return []

    candidates = bearing_queryset().filter(
        dimension__type_id=original["type_id"],
        dimension__inner_d=original["d"],
        dimension__outer_d=original["D"],
    )

    if bearing_type.is_thrust:

        candidates = candidates.filter(
            dimension__height=original["H"]
        )

    else:

        candidates = candidates.filter(
            dimension__width=original["B"]
        )

    if exclude_id is not None:
        candidates = candidates.exclude(pk=exclude_id)

    ranks = dict(
        PrecisionClass.objects.values_list(
            "pk",
            "rank",
        )
    )

    required_loads = (
        AXIAL_LOADS
        if bearing_type.is_thrust
        else RADIAL_LOADS
    )

    load_fields = list(dict.fromkeys(
        list(required_loads) + [
            field
            for field in RADIAL_LOADS + AXIAL_LOADS
            if original.get(field) is not None
        ]
    ))

    speed_fields = [
        field
        for field in SPEEDS
        if original.get(field) is not None
    ]

    results = []


    for bearing in candidates:

        candidate = bearing_values(bearing)

        matches = list(geometry)
        differences = []
        unknown = []
        improved = []
        unspecified = []


        other_size = (
            "B" if axial_size == "H" else "H"
        )

        if original.get(other_size) is not None:

            if candidate.get(other_size) is None:
                unknown.append(other_size)

            elif candidate[other_size] != original[other_size]:
                continue

            else:
                matches.append(other_size)


        original_precision = original.get(
            "precision_class_id"
        )

        candidate_precision = candidate.get(
            "precision_class_id"
        )

        a = ranks.get(original_precision)
        b = ranks.get(candidate_precision)

        if a is None or b is None:

            unknown.append("precision_class_id")

        elif b < a:

            continue

        elif b > a:

            improved.append(
                difference(
                    "precision_class_id",
                    original_precision,
                    candidate_precision,
                )
            )

        else:

            matches.append("precision_class_id")


        rejected = False

        for field in load_fields:

            a = original.get(field)
            b = candidate.get(field)

            if a is None or b is None:

                unknown.append(field)

            elif b < a:

                rejected = True
                break

            elif b > a:

                improved.append(
                    difference(field, a, b)
                )

            else:

                matches.append(field)

        if rejected:
            continue


        if not speed_fields:

            unknown.append("speed_rpm")

        for field in speed_fields:

            a = original.get(field)
            b = candidate.get(field)

            if b is None:

                unknown.append(field)

            elif b < a:

                rejected = True
                break

            elif b > a:

                improved.append(
                    difference(field, a, b)
                )

            else:

                matches.append(field)

        if rejected:
            continue


        for field in ADDITIONAL:

            if original.get(field) is None:

                unspecified.append(field)

            elif candidate.get(field) is None:

                unknown.append(field)

            elif original[field] != candidate[field]:

                differences.append(
                    difference(
                        field,
                        original[field],
                        candidate[field],
                    )
                )

            else:

                matches.append(field)


        status = (
            "conditional"
            if differences or unknown
            else "full"
        )

        results.append({
            "id": bearing.pk,
            "designation": bearing.designation,
            "manufacturer": bearing.manufacturer.code,
            "manufacturer_id": bearing.manufacturer_id,

            "status": status,

            "matches": matches,
            "differences": differences,
            "improved": improved,
            "unknown": unknown,

            "unspecified": unspecified,

            "characteristics": candidate,
        })


    results.sort(
        key=lambda item: (
            item["status"] != "full",
            len(item["differences"]),
            len(item["unknown"]),
            item["manufacturer"],
            item["designation"],
        )
    )
    
    add_reference_labels(results)

    return results


def process_article(
    article,
    manufacturer_id=None,
    dimension_id=None,
    bearing_id=None,
):

    parsed = parse_article(
        article=article,
        manufacturer_id=manufacturer_id,
        dimension_id=dimension_id,
        bearing_id=bearing_id,
    )

    register_missing(parsed)

    if parsed["status"] == "ambiguous":

        return {
            "status": "ambiguous",
            "parsed": parsed,
            "analogs": [],
        }

    analogs = find_analogs(
        parsed["characteristics"],
        exclude_id=parsed["bearing_id"],
    )

    return {
        "status": parsed["status"],
        "parsed": parsed,
        "analogs": analogs,
    }
