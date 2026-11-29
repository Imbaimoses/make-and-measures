from django.contrib import admin

from .models import Product, ProductVariant


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sku",
        "category",
        "cost_price",
        "selling_price",
        "is_active",
        "is_archived",
    )

    list_filter = ("category", "is_active", "is_archived")
    search_fields = ("name", "sku")
    inlines = [ProductVariantInline]


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("product", "size", "colour", "variant_sku", "is_active")
    search_fields = ("product__name", "variant_sku")
