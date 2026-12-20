import json
import uuid

from collections import defaultdict
from decimal import Decimal

from django import forms
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.cache import never_cache

from .models import Customer, Product, Order, OrderItem, JournalEntry
from .views import product_data, product_queryset


# Вспомогательные функции

def error(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def request_data(request):
    try:
        data = json.loads(request.body)

        if not isinstance(data, dict):
            raise ValueError

        return data

    except (ValueError, UnicodeDecodeError):
        return {}


def form_error(form):
    return error(" ".join(
        str(message)
        for errors in form.errors.values()
        for message in errors
    ))


def customer_data(customer):
    if not customer.is_authenticated:
        return None

    return {
        "id": customer.pk,
        "email": customer.email,
        "full_name": customer.full_name or "",
        "organization": customer.organization or "",
        "phone": customer.phone or "",
        "address": customer.address or ""
    }


def journal(request, action, object_type=None, object_id=None, customer=None):
    JournalEntry.objects.create(
        customer=customer or (
            request.user if request.user.is_authenticated else None
        ),
        action=action,
        object_type=object_type,
        object_id=object_id,
        ip_address=request.META.get("REMOTE_ADDR")
    )


# Формы валидации

class RegistrationForm(forms.Form):
    email = forms.EmailField(max_length=254)
    full_name = forms.CharField(max_length=200)
    password = forms.CharField(max_length=128, strip=False)
    password_confirm = forms.CharField(max_length=128, strip=False)


class LoginForm(forms.Form):
    email = forms.EmailField(max_length=254)
    password = forms.CharField(max_length=128, strip=False)


class ProfileForm(forms.Form):
    full_name = forms.CharField(max_length=200, required=False)
    organization = forms.CharField(max_length=255, required=False)
    phone = forms.CharField(max_length=30, required=False)
    address = forms.CharField(max_length=500, required=False)


class CheckoutForm(forms.Form):
    full_name = forms.CharField(max_length=200)
    organization = forms.CharField(max_length=255, required=False)
    email = forms.EmailField(max_length=254)
    phone = forms.CharField(max_length=30)
    delivery_address = forms.CharField(max_length=500, required=False)
    comment = forms.CharField(max_length=2000, required=False)


# Текущая сессия

@require_GET
@never_cache
@ensure_csrf_cookie
def session_view(request):
    return JsonResponse({
        "customer": customer_data(request.user)
    })


# Регистрация

@require_POST
@csrf_protect
def register_view(request):
    form = RegistrationForm(request_data(request))

    if not form.is_valid():
        return form_error(form)

    data = form.cleaned_data

    email = data["email"].lower()
    password = data["password"]

    if password != data["password_confirm"]:
        return error("Пароли не совпадают")

    if Customer.objects.filter(email__iexact=email).exists():
        return error("Пользователь с таким email уже существует")

    customer = Customer(
        email=email,
        full_name=data["full_name"]
    )

    try:
        validate_password(password, customer)
    except ValidationError as exc:
        return error(" ".join(exc.messages))

    customer.set_password(password)

    try:
        with transaction.atomic():
            customer.save()
    except IntegrityError:
        return error("Пользователь с таким email уже существует")

    login(
        request,
        customer,
        backend="django.contrib.auth.backends.ModelBackend"
    )

    journal(request, "registration", "customer", customer.pk)

    return JsonResponse({
        "customer": customer_data(customer)
    }, status=201)


# Авторизация

@require_POST
@csrf_protect
def login_view(request):
    form = LoginForm(request_data(request))

    if not form.is_valid():
        return form_error(form)

    customer = authenticate(
        request,
        username=form.cleaned_data["email"].lower(),
        password=form.cleaned_data["password"]
    )

    if customer is None:
        return error("Неверный email или пароль", 401)

    login(request, customer)

    journal(request, "login", "customer", customer.pk)

    return JsonResponse({
        "customer": customer_data(customer)
    })


# Выход

@require_POST
@csrf_protect
def logout_view(request):
    if request.user.is_authenticated:
        journal(request, "logout", "customer", request.user.pk)

    logout(request)

    return JsonResponse({"customer": None})


# Редактирование профиля

@require_POST
@csrf_protect
def profile_view(request):
    if not request.user.is_authenticated:
        return error("Необходима авторизация", 401)

    form = ProfileForm(request_data(request))

    if not form.is_valid():
        return form_error(form)

    customer = request.user

    for field, value in form.cleaned_data.items():
        setattr(customer, field, value)

    customer.save(update_fields=list(form.cleaned_data.keys()))

    journal(request, "profile_updated", "customer", customer.pk)

    return JsonResponse({
        "customer": customer_data(customer)
    })


# Проверка содержимого корзины

def cart_quantities(data):
    items = data.get("items")

    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("Некорректный состав корзины")

    quantities = {}

    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Некорректная позиция корзины")

        product_id = item.get("product_id")
        quantity = item.get("quantity")

        if (
            type(product_id) is not int
            or type(quantity) is not int
            or product_id < 1
            or product_id in quantities
            or not 1 <= quantity <= 10000
        ):
            raise ValueError("Некорректная позиция корзины")

        quantities[product_id] = quantity

    return quantities


def calculate_total(products, quantities):
    total = Decimal("0.00")

    for product in products:
        if product.price is None:
            return None

        total += product.price * quantities[product.pk]

    return total


# Получение актуальных данных корзины

@require_POST
@csrf_protect
@never_cache
def cart_view(request):
    try:
        quantities = cart_quantities(request_data(request))
    except ValueError as exc:
        return error(str(exc))

    products = list(
        product_queryset().filter(pk__in=quantities.keys())
    )

    available_ids = {product.pk for product in products}

    unavailable = [
        pk for pk in quantities
        if pk not in available_ids
    ]

    items = []

    for product in products:
        quantity = quantities[product.pk]

        items.append({
            "product": product_data(product),
            "quantity": quantity,
            "line_total": (
                product.price * quantity
                if product.price is not None
                else None
            )
        })

    return JsonResponse({
        "items": items,
        "unavailable": unavailable,
        "total": (
            calculate_total(products, quantities)
            if not unavailable
            else None
        )
    })


# Представление заявки

def order_data(order, items):
    return {
        "id": order.pk,
        "number": order.number,
        "status": order.status,
        "status_label": order.get_status_display(),
        "total_amount": order.total_amount,
        "created_at": order.created_at,
        "full_name": order.full_name,
        "email": order.email,
        "phone": order.phone,
        "organization": order.organization,
        "delivery_address": order.delivery_address,
        "comment": order.comment,

        "items": [
            {
                "product_id": item.product_id,
                "article": item.product.article,
                "manufacturer": item.product.manufacturer.code,
                "quantity": item.quantity,
                "price": item.price
            }
            for item in items
        ]
    }


# Оформление заявки

@require_POST
@csrf_protect
@transaction.atomic
def checkout_view(request):
    data = request_data(request)

    form = CheckoutForm(data)

    if not form.is_valid():
        return form_error(form)

    try:
        quantities = cart_quantities(data)
    except ValueError as exc:
        return error(str(exc))

    if not quantities:
        return error("Корзина пуста")

    products = list(
        Product.objects.select_for_update()
        .filter(pk__in=quantities.keys(), is_active=True)
        .order_by("pk")
    )

    if len(products) != len(quantities):
        return error("Некоторые товары больше недоступны", 409)

    total = calculate_total(products, quantities)

    if total is not None and total > Decimal("999999999999.99"):
        return error("Сумма заявки слишком велика")

    number = (
        f"SP-{timezone.localdate():%Y%m%d}-"
        f"{uuid.uuid4().hex}"
    )

    order = Order.objects.create(
        customer=(
            request.user if request.user.is_authenticated else None
        ),
        number=number,
        total_amount=total,
        **form.cleaned_data
    )

    OrderItem.objects.bulk_create([
        OrderItem(
            order=order,
            product=product,
            quantity=quantities[product.pk],
            price=product.price
        )
        for product in products
    ])

    journal(request, "order_created", "order", order.pk)

    items = OrderItem.objects.filter(order=order).select_related(
        "product", "product__manufacturer"
    )

    return JsonResponse(
        order_data(order, items),
        status=201
    )


# История заявок клиента

@require_GET
@never_cache
def orders_view(request):
    if not request.user.is_authenticated:
        return error("Необходима авторизация", 401)

    orders = list(
        Order.objects
        .filter(customer=request.user)
        .order_by("-created_at")
    )

    items = OrderItem.objects.filter(
        order_id__in=[order.pk for order in orders]
    ).select_related("product", "product__manufacturer")

    items_by_order = defaultdict(list)

    for item in items:
        items_by_order[item.order_id].append(item)

    return JsonResponse({
        "items": [
            order_data(order, items_by_order[order.pk])
            for order in orders
        ]
    })

@require_GET
def repeat_order_view(request, pk):

    if not request.user.is_authenticated:
        return error("Необходимо авторизоваться", 401)

    order = Order.objects.filter(
        pk=pk,
        customer=request.user,
    ).first()

    if order is None:
        return error("Заявка не найдена", 404)

    order_items = OrderItem.objects.filter(
        order=order
    ).select_related(
        "product",
        "product__manufacturer",
    )

    items = []
    unavailable = []

    for item in order_items:

        product = item.product

        if not product.is_active or product.stock <= 0:

            unavailable.append({
                "product_id": product.pk,
                "article": product.article,
                "manufacturer": product.manufacturer.code,
                "quantity": item.quantity,
                "reason": "Товар недоступен",
            })

            continue

        quantity = min(
            item.quantity,
            product.stock,
        )

        items.append({
            "product_id": product.pk,
            "article": product.article,
            "manufacturer": product.manufacturer.code,

            "requested_quantity": item.quantity,
            "quantity": quantity,
            "stock": product.stock,

            "old_price": (
                str(item.price)
                if item.price is not None
                else None
            ),

            "price": (
                str(product.price)
                if product.price is not None
                else None
            ),

            "price_changed": item.price != product.price,
        })

    return JsonResponse({
        "order_number": order.number,
        "items": items,
        "unavailable": unavailable,
    })