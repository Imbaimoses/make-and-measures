from decimal import Decimal
from io import BytesIO
from uuid import uuid4

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from .forms import ProductForm, ProductVariantForm
from .models import Product, ProductVariant


class ProductFormValidationTests(TestCase):
    def data(self, **updates):
        values = {"name": "Court Shoe", "sku": "COURT-001", "category": "FORMAL", "description": "", "cost_price": "45.00", "selling_price": "80.00", "previous_price": ""}
        values.update(updates)
        return values

    def test_variant_upload_needs_only_size_and_quantity(self):
        form = ProductVariantForm(data={"size": "42", "stock_quantity": "3"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["colour"], "Standard")
        self.assertIsNone(form.cleaned_data["variant_sku"])

    def test_product_upload_form_uses_short_everyday_field_list(self):
        self.assertEqual(
            list(ProductForm().fields),
            ["name", "sku", "category", "image", "cost_price", "selling_price", "previous_price"],
        )
        self.assertEqual(
            list(ProductVariantForm().fields),
            ["size", "colour", "variant_sku", "stock_quantity"],
        )

    def test_size_and_quantity_are_required_for_a_new_shoe(self):
        formset_data = {
            "variants-TOTAL_FORMS": "1",
            "variants-INITIAL_FORMS": "0",
            "variants-MIN_NUM_FORMS": "0",
            "variants-MAX_NUM_FORMS": "1000",
            "variants-0-size": "",
            "variants-0-stock_quantity": "",
        }
        from .forms import ProductVariantFormSet
        formset = ProductVariantFormSet(data=formset_data, instance=Product())
        self.assertFalse(formset.is_valid())

    def test_negative_cost_or_selling_price_is_rejected(self):
        for field in ("cost_price", "selling_price"):
            with self.subTest(field=field):
                form = ProductForm(data=self.data(**{field: "-0.01"}))
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_previous_price_must_be_positive_and_above_selling_price(self):
        for value in ("-1.00", "79.99", "80.00"):
            with self.subTest(value=value):
                form = ProductForm(data=self.data(previous_price=value))
                self.assertFalse(form.is_valid())
                self.assertIn("previous_price", form.errors)

    def test_previous_price_can_be_blank_or_greater_than_selling_price(self):
        for value in ("", "80.01"):
            with self.subTest(value=value):
                form = ProductForm(data=self.data(previous_price=value))
                self.assertTrue(form.is_valid(), form.errors)

    def test_database_rejects_negative_product_prices(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.create(name="Bad Price", sku="BAD-PRICE", category="FORMAL", cost_price=Decimal("-1.00"), selling_price=Decimal("80.00"))


class CatalogueAccessAndActionsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username="catalogue-admin", password="TestPassword!739", staff_id="CAT-ADMIN")
        self.partner = User.objects.create_user(username="catalogue-partner", password="TestPassword!739", staff_id="CAT-PARTNER")
        self.product = Product.objects.create(name="Leather Runner", sku="LEATHER-001", category="CASUAL", cost_price=Decimal("1234.56"), selling_price=Decimal("8765.43"), previous_price=Decimal("9876.54"))
        self.available = ProductVariant.objects.create(product=self.product, size="42", colour="Black", stock_quantity=3, variant_sku="LEATHER-001-42-BLK")
        ProductVariant.objects.create(product=self.product, size="43", colour="Black", stock_quantity=0, variant_sku="LEATHER-001-43-BLK")
        ProductVariant.objects.create(product=self.product, size="44", colour="Brown", stock_quantity=5, variant_sku="LEATHER-001-44-BRN", is_active=False)
        inactive = Product.objects.create(name="Inactive Shoe", sku="INACTIVE-001", category="FORMAL", cost_price=Decimal("20.00"), selling_price=Decimal("40.00"), is_active=False)
        ProductVariant.objects.create(product=inactive, size="40", colour="Blue", stock_quantity=4)
        self.archived_product = Product.objects.create(name="Archived Shoe", sku="ARCHIVED-001", category="BOOTS", cost_price=Decimal("30.00"), selling_price=Decimal("60.00"), is_active=False, is_archived=True)
        ProductVariant.objects.create(product=self.archived_product, size="39", colour="Brown", stock_quantity=1, variant_sku="ARCHIVED-001-39-BRN")

    def test_only_admin_can_open_product_management(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("product_list")), "Leather Runner")
        self.client.force_login(self.partner)
        self.assertEqual(self.client.get(reverse("product_list")).status_code, 403)

    def test_partner_sees_only_active_products_and_in_stock_active_variants_without_cost(self):
        self.client.force_login(self.partner)
        response = self.client.get(reverse("partner_catalogue"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Leather Runner")
        self.assertContains(response, "Size 42")
        self.assertContains(response, "photo-theme-casual")
        for hidden in ("Size 43", "Size 44", "Inactive Shoe", "Archived Shoe", "1234.56", "cost_price"):
            self.assertNotContains(response, hidden)
        self.assertContains(response, "8765.43")

    def test_admin_cannot_open_partner_catalogue(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("partner_catalogue")).status_code, 403)

    def test_admin_can_search_and_filter_products(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("product_list"), {"q": "Leather", "category": "CASUAL", "status": "active"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Leather Runner")
        self.assertNotContains(response, "Inactive Shoe")
        response = self.client.get(reverse("product_list"), {"status": "inactive"})
        self.assertContains(response, "Inactive Shoe")
        self.assertNotContains(response, "Leather Runner")

    def test_anonymous_users_cannot_open_catalogue_pages(self):
        response = self.client.get(reverse("product_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
        response = self.client.get(reverse("partner_catalogue"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)
    def test_admin_can_view_and_restore_archived_products(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("product_list"), {"status": "archived"})
        self.assertContains(response, "Archived Shoe")
        self.assertNotContains(response, "Leather Runner")
        response = self.client.post(reverse("product_restore", args=[self.archived_product.pk]))
        self.assertRedirects(response, reverse("product_list"))
        self.archived_product.refresh_from_db()
        self.assertFalse(self.archived_product.is_archived)
        self.assertTrue(self.archived_product.is_active)
        self.client.force_login(self.partner)
        self.assertContains(self.client.get(reverse("partner_catalogue")), "Archived Shoe")

    def test_size_stock_summary_combines_colours_and_ignores_inactive_variants(self):
        ProductVariant.objects.create(
            product=self.product, size="42", colour="Brown", stock_quantity=4
        )
        self.assertEqual(
            self.product.size_stock_summary,
            [
                {"size": "42", "quantity": 7},
                {"size": "43", "quantity": 0},
            ],
        )

    def test_variant_size_and_colour_must_be_unique_per_product(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProductVariant.objects.create(product=self.product, size="42", colour="Black", stock_quantity=1)

    def test_admin_can_create_product_and_variant(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("product_create"), {
            "name": "Court Shoe", "sku": "COURT-010", "category": "FORMAL", "description": "", "cost_price": "40.00", "selling_price": "75.00", "previous_price": "85.00",
            "variants-TOTAL_FORMS": "3", "variants-INITIAL_FORMS": "0", "variants-MIN_NUM_FORMS": "0", "variants-MAX_NUM_FORMS": "1000",
            "variants-0-size": "41", "variants-0-colour": "Navy", "variants-0-variant_sku": "COURT-010-41-NAV", "variants-0-stock_quantity": "2",
            "variants-1-size": "42", "variants-1-colour": "Navy", "variants-1-variant_sku": "COURT-010-42-NAV", "variants-1-stock_quantity": "3",
            "variants-2-size": "43", "variants-2-colour": "Navy", "variants-2-variant_sku": "COURT-010-43-NAV", "variants-2-stock_quantity": "4",
        })
        self.assertRedirects(response, reverse("product_list"))
        created = Product.objects.get(sku="COURT-010")
        self.assertEqual(created.variants.count(), 3)
        self.assertEqual(created.variants.get(size="41").stock_quantity, 2)
        self.assertEqual(created.variants.get(size="42").stock_quantity, 3)
        self.assertEqual(created.variants.get(size="43").stock_quantity, 4)

    def test_uploaded_product_photo_is_saved_and_referenced_by_partner_catalogue(self):
        image_buffer = BytesIO()
        Image.new("RGB", (12, 12), color=(40, 80, 120)).save(image_buffer, format="PNG")
        filename = f"catalog-test-{uuid4().hex}.png"
        image_file = SimpleUploadedFile(filename, image_buffer.getvalue(), content_type="image/png")
        self.client.force_login(self.admin)
        response = self.client.post(reverse("product_create"), {
            "name": "Photo Test Shoe", "sku": "PHOTO-001", "category": "FORMAL",
            "description": "", "cost_price": "40.00", "selling_price": "75.00",
            "previous_price": "", "image": image_file,
            "variants-TOTAL_FORMS": "1", "variants-INITIAL_FORMS": "0",
            "variants-MIN_NUM_FORMS": "0", "variants-MAX_NUM_FORMS": "1000",
            "variants-0-size": "41", "variants-0-colour": "Black",
            "variants-0-variant_sku": "PHOTO-001-41-BLK", "variants-0-stock_quantity": "2",
        })
        self.assertRedirects(response, reverse("product_list"))
        created = Product.objects.get(sku="PHOTO-001")
        self.assertTrue(created.image)
        storage = created.image.storage
        image_name = created.image.name
        self.addCleanup(storage.delete, image_name)
        self.assertTrue(storage.exists(image_name))
        self.client.force_login(self.partner)
        response = self.client.get(reverse("partner_catalogue"))
        self.assertContains(response, "Photo Test Shoe")
        self.assertContains(response, created.image.url)

    def test_admin_can_edit_product(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("product_edit", args=[self.product.pk]), {
            "name": "Updated Runner", "sku": "LEATHER-001", "category": "CASUAL", "description": "", "cost_price": "1234.56", "selling_price": "9000.00", "previous_price": "",
            "variants-TOTAL_FORMS": "3", "variants-INITIAL_FORMS": "3", "variants-MIN_NUM_FORMS": "0", "variants-MAX_NUM_FORMS": "1000",
            "variants-0-id": str(self.available.pk), "variants-0-product": str(self.product.pk), "variants-0-size": "42", "variants-0-colour": "Black", "variants-0-variant_sku": "LEATHER-001-42-BLK", "variants-0-stock_quantity": "3",
            "variants-1-id": str(self.product.variants.get(size="43").pk), "variants-1-product": str(self.product.pk), "variants-1-size": "43", "variants-1-colour": "Black", "variants-1-variant_sku": "LEATHER-001-43-BLK", "variants-1-stock_quantity": "0",
            "variants-2-id": str(self.product.variants.get(size="44").pk), "variants-2-product": str(self.product.pk), "variants-2-size": "44", "variants-2-colour": "Brown", "variants-2-variant_sku": "LEATHER-001-44-BRN", "variants-2-stock_quantity": "5",
        })
        self.assertRedirects(response, reverse("product_list"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Updated Runner")
        self.assertEqual(self.product.selling_price, Decimal("9000.00"))

    def test_admin_can_archive_and_partner_no_longer_sees_product(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("product_archive", args=[self.product.pk]))
        self.assertRedirects(response, reverse("product_list"))
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_archived)
        self.assertFalse(self.product.is_active)
        self.client.force_login(self.partner)
        self.assertNotContains(self.client.get(reverse("partner_catalogue")), "Leather Runner")

    def test_archive_requires_post(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("product_archive", args=[self.product.pk])).status_code, 405)