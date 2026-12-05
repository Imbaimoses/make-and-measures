from django.test import TestCase

from .forms import BusinessSettingForm
from .models import BusinessSetting


class ManualPaymentSettingsTests(TestCase):
    def test_default_manual_payment_details_are_configured(self):
        settings = BusinessSetting.load()
        self.assertEqual(settings.buy_goods_till_number, "5273981")
        self.assertEqual(settings.pochi_phone_number, "0746753018")

    def test_admin_can_save_manual_payment_details(self):
        form = BusinessSettingForm(data={
            "business_name": "Make & Measures",
            "contact_phone": "",
            "contact_email": "",
            "business_address": "",
            "pochi_phone_number": "0746753018",
            "buy_goods_till_number": "5273981",
            "currency": "KES",
            "timezone": "Africa/Nairobi",
            "date_format": "d/m/Y",
        })
        self.assertTrue(form.is_valid(), form.errors)
        settings = form.save()
        self.assertEqual(settings.buy_goods_till_number, "5273981")
        self.assertEqual(settings.pochi_phone_number, "0746753018")
