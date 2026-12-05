from django import forms

from .models import Sale


class SaleCheckoutForm(forms.Form):
    payment_method = forms.ChoiceField(
        choices=Sale.PaymentMethod.choices,
        widget=forms.RadioSelect,
        initial=Sale.PaymentMethod.CASH,
    )
    customer_phone = forms.CharField(
        label="Customer phone number",
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "autocomplete": "tel",
            "inputmode": "tel",
            "placeholder": "e.g. 0712 345 678",
        }),
    )
    manual_reference = forms.CharField(
        label="M-Pesa transaction code",
        required=False,
        max_length=40,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "autocomplete": "off",
            "placeholder": "e.g. QAB12CDE34",
        }),
    )
    cash_received = forms.BooleanField(
        required=False,
        label="I confirm the cash has been received",
    )
    manual_payment_received = forms.BooleanField(
        required=False,
        label="I have checked and confirmed that the payment was received.",
    )
    mpesa_consent = forms.BooleanField(
        required=False,
        label="The customer agrees to receive an M-Pesa payment prompt",
    )

    def __init__(self, *args, mpesa_enabled=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not mpesa_enabled:
            self.fields["payment_method"].choices = [
                (value, label)
                for value, label in Sale.PaymentMethod.choices
                if value != Sale.PaymentMethod.MPESA
            ]

    def clean_customer_phone(self):
        phone = self.cleaned_data.get("customer_phone", "")
        digits = "".join(character for character in phone if character.isdigit())
        if digits.startswith("0") and len(digits) == 10:
            digits = "254" + digits[1:]
        elif digits.startswith("7") or digits.startswith("1"):
            digits = "254" + digits
        if digits and (len(digits) != 12 or not digits.startswith(("2547", "2541"))):
            raise forms.ValidationError("Enter a valid Kenyan mobile number, for example 0712 345 678.")
        return digits

    def clean_manual_reference(self):
        return self.cleaned_data.get("manual_reference", "").strip().upper()

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get("payment_method")

        if method == Sale.PaymentMethod.CASH:
            if not cleaned.get("cash_received"):
                self.add_error("cash_received", "Confirm that cash has been received before recording the sale.")
            cleaned["customer_phone"] = ""
            cleaned["manual_reference"] = ""
        elif method in {Sale.PaymentMethod.BUYGOODS, Sale.PaymentMethod.POCHI}:
            reference = cleaned.get("manual_reference", "")
            if not reference:
                self.add_error("manual_reference", "Enter the M-Pesa transaction code.")
            elif Sale.objects.filter(mpesa_reference__iexact=reference).exists():
                self.add_error(
                    "manual_reference",
                    "This M-Pesa transaction code has already been recorded. Check the receipt and enter the correct code.",
                )
            if not cleaned.get("manual_payment_received"):
                self.add_error(
                    "manual_payment_received",
                    "Confirm that you have checked and received this payment before recording the sale.",
                )
            cleaned["customer_phone"] = ""
        elif method == Sale.PaymentMethod.MPESA:
            if not cleaned.get("customer_phone"):
                self.add_error("customer_phone", "Enter the customer's Kenyan phone number.")
            if not cleaned.get("mpesa_consent"):
                self.add_error("mpesa_consent", "Confirm the customer agrees to receive the payment prompt.")
            cleaned["manual_reference"] = ""

        return cleaned
