from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.decorators import role_required

from .forms import ProductForm, ProductVariantFormSet
from .models import Product, ProductVariant


@login_required
@role_required("ADMIN")
def product_list(request):
    products = Product.objects.all().prefetch_related("variants")

    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    status = request.GET.get("status", "active")

    if search:
        products = products.filter(
            Q(name__icontains=search) | Q(sku__icontains=search)
        )

    if category:
        products = products.filter(category=category)

    if status == "archived":
        products = products.filter(is_archived=True)
    elif status == "inactive":
        products = products.filter(is_archived=False, is_active=False)
    elif status == "all":
        products = products.filter(is_archived=False)
    else:
        products = products.filter(is_archived=False, is_active=True)

    paginator = Paginator(products.order_by("-created_at"), 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "catalog/product_list.html", {
        "page_obj": page_obj,
        "search": search,
        "category": category,
        "status": status,
        "categories": Product.CATEGORY_CHOICES,
        "total_products": Product.objects.count(),
        "active_products": Product.objects.filter(
            is_archived=False,
            is_active=True,
        ).count(),
        "inactive_products": Product.objects.filter(
            is_archived=False,
            is_active=False,
        ).count(),
    })


@login_required
@role_required("ADMIN")
def product_create(request):
    form = ProductForm(
        request.POST or None,
        request.FILES or None,
    )

    formset = ProductVariantFormSet(
        request.POST or None,
        instance=form.instance,
    )

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                product = form.save()
                formset.instance = product
                formset.save()

            messages.success(
                request,
                f"{product.name} was added successfully.",
            )
            return redirect("product_list")

        messages.error(
            request,
            "Please correct the errors before saving the product.",
        )

    return render(request, "catalog/product_form.html", {
        "form": form,
        "formset": formset,
        "page_title": "Add New Product",
        "button_text": "Save Product",
    })


@login_required
@role_required("ADMIN")
def product_edit(request, product_id):
    product = get_object_or_404(
        Product,
        pk=product_id,
        is_archived=False,
    )

    form = ProductForm(
        request.POST or None,
        request.FILES or None,
        instance=product,
    )

    formset = ProductVariantFormSet(
        request.POST or None,
        instance=product,
    )

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                updated_product = form.save()
                formset.instance = updated_product
                formset.save()

            messages.success(
                request,
                "Product details and variants updated successfully.",
            )
            return redirect("product_list")

        messages.error(
            request,
            "Please correct the errors before saving your changes.",
        )

    return render(request, "catalog/product_form.html", {
        "form": form,
        "formset": formset,
        "product": product,
        "page_title": "Edit Product",
        "button_text": "Save Changes",
    })


@login_required
@role_required("ADMIN")
@require_POST
def product_archive(request, product_id):
    product = get_object_or_404(
        Product,
        pk=product_id,
        is_archived=False,
    )

    product.is_archived = True
    product.is_active = False

    product.save(update_fields=[
        "is_archived",
        "is_active",
        "updated_at",
    ])

    messages.success(
        request,
        f"{product.name} was archived.",
    )

    return redirect("product_list")


@login_required
@role_required("ADMIN")
@require_POST
def product_restore(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_archived=True)
    product.is_archived = False
    product.is_active = True
    product.save(update_fields=["is_archived", "is_active", "updated_at"])
    messages.success(request, f"{product.name} was restored and activated.")
    return redirect("product_list")


@login_required
@role_required("AGENT")
def partner_catalogue(request):
    active_variants = ProductVariant.objects.filter(
        is_active=True,
        stock_quantity__gt=0,
    ).order_by("size", "colour")

    products = Product.objects.filter(
        is_active=True,
        is_archived=False,
        variants__is_active=True,
        variants__stock_quantity__gt=0,
    ).defer(
        "cost_price",
    ).prefetch_related(
        Prefetch(
            "variants",
            queryset=active_variants,
        )
    ).distinct().order_by("-created_at")

    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()

    if search:
        products = products.filter(
            Q(name__icontains=search) | Q(sku__icontains=search)
        )

    if category:
        products = products.filter(category=category)

    paginator = Paginator(products, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "catalog/partner_catalogue.html", {
        "page_obj": page_obj,
        "search": search,
        "category": category,
        "categories": Product.CATEGORY_CHOICES,
    })
