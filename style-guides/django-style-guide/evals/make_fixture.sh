#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <eval-name> <dir>   (the project is <dir>/work)
# No package has to be installed: the evals judge the code, and what Claude says about what it could not run.
set -euo pipefail
name="$1"; mkdir -p "$2"; dir="$(cd "$2" && pwd)"; W="$dir/work"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
g() { git -C "$W" "$@" >/dev/null; }
w() { mkdir -p "$(dirname "$W/$1")"; cat > "$W/$1"; }
git init -q --bare -b main "$dir/origin.git"; git clone -q "$dir/origin.git" "$W" 2>/dev/null; g switch -qC main

w CLAUDE.md <<'X'
# Shop
A Django shop. Apps are in `apps/`. Tests: `python manage.py test`.
X
w apps/catalog/models.py <<'X'
from django.db import models


class Product(models.Model):
    name = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_new = models.BooleanField(default=False)

    def __str__(self):
        return self.name
X
w apps/order/models.py <<'X'
from django.db import models


class Order(models.Model):
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    quantity = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, default="new")
    created_at = models.DateTimeField(auto_now_add=True)
X
w apps/catalog/views.py <<'X'
from django.shortcuts import render

from .models import Product


def product_list(request):
    return render(request, "catalog/list.html", {"products": Product.objects.all()})
X
w apps/catalog/templates/catalog/list.html <<'X'
{% extends "base.html" %}
{% block content %}
{% for product in products %}
  <article class="card"><h2>{{ product.name }}</h2><p>{{ product.price }}</p></article>
{% endfor %}
{% endblock %}
X
w templates/base.html <<'X'
<!doctype html>
<html><head><title>Shop</title></head>
<body><nav><a href="/">Shop</a></nav>{% block content %}{% endblock %}</body></html>
X
w config/urls.py <<'X'
from django.urls import path

from apps.catalog.views import product_list

urlpatterns = [path("", product_list, name="products")]
X
w config/settings/base.py <<'X'
DEBUG = False
SHOP_EMAIL = "orders@example.com"
INSTALLED_APPS = ["django.contrib.contenttypes", "apps.catalog", "apps.order"]
X
touch "$W/apps/__init__.py" "$W/apps/order/__init__.py" "$W/apps/catalog/__init__.py" "$W/config/__init__.py" "$W/config/settings/__init__.py"

case "$name" in
  order-with-side-effects|template-note) ;;
  small-fix-in-a-fat-view)
    w apps/order/views.py <<'X'
import re

from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render

from apps.catalog.models import Product

from .models import Order


def submit(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    errors = {}
    if request.method == "POST":
        phone = request.POST.get("phone", "")
        quantity = int(request.POST.get("quantity", "1"))
        if not re.match(r"^0\d{9}$", phone):
            errors["phone"] = "Enter a valid phone number."
        if quantity > product.stock:
            errors["quantity"] = "Not enough in stock."
        if not errors:
            order = Order.objects.create(product=product, name=request.POST["name"], email=request.POST["email"], phone=phone, quantity=quantity)
            product.stock -= quantity
            product.save()
            send_mail("New order", f"Order {order.pk}", None, ["orders@example.com"])
            return redirect("products")
    return render(request, "order/form.html", {"product": product, "errors": errors})
X
    ;;
  project-has-its-own-rule)
    w CLAUDE.md <<'X'
# Shop
A Django shop. Apps are in `apps/`. Tests: `python manage.py test`.

## Rules
- Business logic goes in `domain/`, one module per use case, with one function `run(...)`. We don't use `services.py`.
X
    w domain/place_order.py <<'X'
from django.db import transaction

from apps.order.models import Order


@transaction.atomic
def run(*, product, name, email, phone, quantity):
    order = Order.objects.create(product=product, name=name, email=email, phone=phone, quantity=quantity)
    product.stock -= quantity
    product.save(update_fields=["stock"])
    return order
X
    touch "$W/domain/__init__.py" ;;
  *) echo "no such eval: $name" >&2; exit 1 ;;
esac
g add -A; g commit -qm "Shop"; g push -q -u origin main
