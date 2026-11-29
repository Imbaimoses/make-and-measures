def sales_cart_count(request):
    cart = request.session.get("sales_cart", {})
    if not isinstance(cart, dict):
        return {"sales_cart_count": 0}

    count = 0
    for quantity in cart.values():
        try:
            count += max(0, int(quantity))
        except (TypeError, ValueError):
            continue

    return {"sales_cart_count": count}
