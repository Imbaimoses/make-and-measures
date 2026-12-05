from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django import forms

from .models import BusinessSetting


class BusinessSettingForm(forms.ModelForm):
    class Meta:
        model = BusinessSetting
        fields = [
            "business_name",
            "contact_phone",
            "contact_email",
            "business_address",
            "pochi_phone_number",
            "buy_goods_till_number",
            "payment_qr_sticker",
            "currency",
            "timezone",
            "date_format",
        ]

        widgets = {
            "business_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Make & Measures"}),
            "contact_phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "Business phone number"}),
            "contact_email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "Business email address"}),
            "business_address": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Business location or address"}),
            "pochi_phone_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "0746753018"}),
            "buy_goods_till_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "5273981"}),
            "payment_qr_sticker": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*,.pdf"}),
            "currency": forms.Select(attrs={"class": "form-control"}),
            "timezone": forms.TextInput(attrs={"class": "form-control", "placeholder": "Africa/Nairobi"}),
            "date_format": forms.Select(attrs={"class": "form-control"}),
        }

    def clean_payment_qr_sticker(self):
        uploaded = self.cleaned_data.get("payment_qr_sticker")
        if not uploaded:
            return uploaded
        allowed_extensions = (".pdf", ".png", ".jpg", ".jpeg", ".webp")
        if not uploaded.name.lower().endswith(allowed_extensions):
            raise forms.ValidationError("Upload the payment sticker as a PDF, PNG, JPG, or WEBP file.")
        return uploaded

    def clean_timezone(self):
        timezone = self.cleaned_data["timezone"].strip()
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise forms.ValidationError("Enter a valid timezone, for example Africa/Nairobi.")
        return timezone
