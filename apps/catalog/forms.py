from django import forms
from django.forms import inlineformset_factory

from .models import Product, ProductVariant


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        # Keep the everyday upload focused. Description and existing metadata
        # remain in the database and are not overwritten during edits.
        fields = [
            "name",
            "sku",
            "category",
            "image",
            "cost_price",
            "selling_price",
            "previous_price",
        ]
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Official Leather Shoe",
                "autofocus": True,
            }),
            "sku": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. OFL-001",
            }),
            "category": forms.Select(attrs={"class": "form-control"}),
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
                "placeholder": "Customer price per pair",
            }),
            "previous_price": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
                "placeholder": "Optional",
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
    # Colour and variant SKU remain supported for older records and sales.
    # New stock entries use a simple size + quantity row.
    colour = forms.CharField(
        required=False,
        initial="Standard",
        widget=forms.HiddenInput(),
    )
    variant_sku = forms.CharField(
        required=False,
        empty_value=None,
        widget=forms.HiddenInput(),
    )

    def clean_colour(self):
        return (self.cleaned_data.get("colour") or "Standard").strip() or "Standard"

    class Meta:
        model = ProductVariant
        fields = ["size", "colour", "variant_sku", "stock_quantity"]
        widgets = {
            "size": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. 42",
                "inputmode": "numeric",
            }),
            "stock_quantity": forms.NumberInput(attrs={
                "class": "form-control",
                "min": "0",
                "step": "1",
                "placeholder": "Pairs",
            }),
        }


ProductVariantFormSet = inlineformset_factory(
    Product,
    ProductVariant,
    form=ProductVariantForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
