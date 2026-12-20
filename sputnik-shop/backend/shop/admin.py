from django.contrib import admin

from .models import (
    Manufacturer,
    BearingType,
    Product,
    ProductImage,
)


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    list_display = ("code", "name")

    search_fields = ("code", "name")


@admin.register(BearingType)
class BearingTypeAdmin(admin.ModelAdmin):
    list_display = ("code", "name_ru")

    search_fields = ("code", "name_ru")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "article",
        "manufacturer",
        "bearing_type",
        "price",
        "stock",
        "is_active",
    )

    list_filter = (
        "manufacturer",
        "bearing_type",
        "is_active",
    )

    search_fields = (
        "article",
        "name",
        "external_1c_id",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    autocomplete_fields = (
        "manufacturer",
        "bearing_type",
    )


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = (
        "bearing_type",
        "file_path",
        "is_main",
    )

    list_filter = (
        "bearing_type",
        "is_main",
    )