from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class Product(models.Model):

    CATEGORY_CHOICES = [
        ("FORMAL", "Formal Shoes"),
        ("CASUAL", "Casual Shoes"),
        ("SNEAKERS", "Sneakers"),
        ("SANDALS", "Sandals"),
        ("BOOTS", "Boots"),
        ("OTHER", "Other"),
    ]

    name = models.CharField(max_length=180)
    sku = models.CharField(max_length=50, unique=True)
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="CASUAL",
    )
    description = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="products/",
        blank=True,
        null=True,
    )

    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    selling_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    previous_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    is_active = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Product"
        verbose_name_plural = "Products"
        constraints = [
            models.CheckConstraint(
                condition=Q(cost_price__gte=0),
                name="product_cost_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(selling_price__gte=0),
                name="product_selling_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(previous_price__isnull=True)
                    | Q(previous_price__gt=F("selling_price"))
                ),
                name="product_previous_price_above_selling",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    @property
    def profit_margin_amount(self):
        return self.selling_price - self.cost_price

    @property
    def size_stock_summary(self):
        """Combine stock by size so one shoe card never repeats a size."""
        totals = {}
        for variant in self.variants.all():
            if variant.is_active:
                totals[variant.size] = totals.get(variant.size, 0) + variant.stock_quantity

        def size_sort_key(size):
            try:
                return (0, Decimal(size))
            except Exception:
                return (1, size.casefold())

        return [
            {"size": size, "quantity": totals[size]}
            for size in sorted(totals, key=size_sort_key)
        ]


class ProductVariant(models.Model):

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="variants",
    )

    size = models.CharField(max_length=20)
    colour = models.CharField(max_length=50)

    stock_quantity = models.PositiveIntegerField(default=0)

    variant_sku = models.CharField(
        max_length=60,
        unique=True,
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["product__name", "size", "colour"]
        constraints = [
            models.UniqueConstraint(
                fields=["product", "size", "colour"],
                name="unique_product_size_colour",
            )
        ]

    def __str__(self):
        return f"{self.product.name} - Size {self.size} - {self.colour}"
