from django import forms
from django.forms import inlineformset_factory

from .models import Product, ProductVariant


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "name",
            "sku",
            "category",
            "description",
            "image",
            "cost_price",
            "selling_price",
            "previous_price",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Men's Classic Leather Shoe",
            }),
            "sku": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter product SKU",
            }),
            "category": forms.Select(attrs={
                "class": "form-control",
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe the shoe...",
            }),
            "image": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": "image/*",
            }),
            "cost_price": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "Your purchase cost",
            }),
            "selling_price": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "Customer selling price",
            }),
            "previous_price": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "Optional previous price",
            }),
        }

    def clean(self):
        cleaned_data = super().clean()

        selling_price = cleaned_data.get("selling_price")
        previous_price = cleaned_data.get("previous_price")

        if (
            selling_price is not None
            and previous_price is not None
            and previous_price <= selling_price
        ):
            self.add_error(
                "previous_price",
                "Previous price must be higher than the current selling price.",
            )

        return cleaned_data


class ProductVariantForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = [
            "size",
            "colour",
            "variant_sku",
            "stock_quantity",
        ]

        widgets = {
            "size": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. 42",
            }),
            "colour": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Black",
            }),
            "variant_sku": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Optional variant SKU",
            }),
            "stock_quantity": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "1",
                "placeholder": "Available pairs",
            }),
        }


ProductVariantFormSet = inlineformset_factory(
    Product,
    ProductVariant,
    form=ProductVariantForm,
    extra=1,
    can_delete=True,
)
