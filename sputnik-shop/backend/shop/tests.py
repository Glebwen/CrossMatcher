import json

from decimal import Decimal

from django.test import TestCase, Client

from .models import (
    Manufacturer,
    BearingType,
    Product,
    Customer,
    Order,
    OrderItem
)


class ShopTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.fag = Manufacturer.objects.create(
            code="FAG",
            name="FAG"
        )

        cls.hbb = Manufacturer.objects.create(
            code="HBB",
            name="HBB"
        )

        cls.nsk = Manufacturer.objects.create(
            code="NSK",
            name="NSK"
        )

        cls.bearing_type = BearingType.objects.create(
            code="ACBB",
            name_ru="Шариковый радиально-упорный"
        )

        cls.product = Product.objects.create(
            manufacturer=cls.fag,
            bearing_type=cls.bearing_type,
            article="7014-P4",
            name="Подшипник FAG 7014",
            inner_d=70,
            outer_d=110,
            width=20,
            precision_class="P4",
            price=Decimal("10000.00"),
            stock=10
        )

        cls.product_hbb = Product.objects.create(
            manufacturer=cls.hbb,
            bearing_type=cls.bearing_type,
            article="7014-P5",
            name="Подшипник HBB 7014",
            inner_d=70,
            outer_d=110,
            width=20,
            precision_class="P5",
            price=Decimal("8000.00"),
            stock=5
        )

        cls.product_nsk = Product.objects.create(
            manufacturer=cls.nsk,
            bearing_type=cls.bearing_type,
            article="7014-P4",
            name="Подшипник NSK 7014",
            inner_d=70,
            outer_d=110,
            width=20,
            precision_class="P4",
            price=None,
            stock=0
        )

    def post_json(self, path, data):
        return self.client.post(
            f"/api/v1/{path}",
            data=json.dumps(data),
            content_type="application/json"
        )

    def checkout_data(self, product_id, quantity=2):
        return {
            "full_name": "Тестовый клиент",
            "organization": "Тестовая организация",
            "email": "customer@example.com",
            "phone": "+79990000000",
            "delivery_address": "Тестовый адрес",
            "comment": "",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": quantity
                }
            ]
        }

    # Каталог

    def test_catalog(self):
        response = self.client.get("/api/v1/products/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 3)

    def test_product_card(self):
        response = self.client.get(
            f"/api/v1/products/{self.product.pk}/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["article"],
            self.product.article
        )

    def test_article_search(self):
        response = self.client.get(
            "/api/v1/products/",
            {"search": "7014P4"}
        )

        self.assertEqual(response.json()["total"], 2)

    def test_multiple_manufacturers(self):
        response = self.client.get(
            "/api/v1/products/",
            {
                "manufacturer": [
                    self.fag.pk,
                    self.hbb.pk
                ]
            }
        )

        self.assertEqual(response.json()["total"], 2)

    def test_combined_filters(self):
        response = self.client.get(
            "/api/v1/products/",
            {
                "manufacturer": [
                    self.fag.pk,
                    self.hbb.pk
                ],
                "precision_class": "P4",
                "d": 70
            }
        )

        self.assertEqual(response.json()["total"], 1)

    def test_in_stock_filter(self):
        response = self.client.get(
            "/api/v1/products/",
            {"in_stock": "1"}
        )

        self.assertEqual(response.json()["total"], 2)

    # Регистрация и авторизация

    def test_registration(self):
        response = self.post_json(
            "account/register/",
            {
                "full_name": "Тестовый клиент",
                "email": "new@example.com",
                "password": "TestPassword2026!",
                "password_confirm": "TestPassword2026!"
            }
        )

        self.assertEqual(response.status_code, 201)

        customer = Customer.objects.get(
            email="new@example.com"
        )

        self.assertTrue(
            customer.check_password("TestPassword2026!")
        )

        self.assertNotEqual(
            customer.password,
            "TestPassword2026!"
        )

    def test_invalid_login(self):
        response = self.post_json(
            "account/login/",
            {
                "email": "unknown@example.com",
                "password": "incorrect"
            }
        )

        self.assertEqual(response.status_code, 401)

    # Корзина

    def test_cart_calculation(self):
        response = self.post_json(
            "cart/",
            {
                "items": [
                    {
                        "product_id": self.product.pk,
                        "quantity": 3
                    }
                ]
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            Decimal(response.json()["total"]),
            Decimal("30000.00")
        )

    def test_invalid_quantity(self):
        response = self.post_json(
            "cart/",
            {
                "items": [
                    {
                        "product_id": self.product.pk,
                        "quantity": -5
                    }
                ]
            }
        )

        self.assertEqual(response.status_code, 400)

    # Оформление заявок

    def test_guest_checkout(self):
        response = self.post_json(
            "orders/create/",
            self.checkout_data(self.product.pk)
        )

        self.assertEqual(response.status_code, 201)

        order = Order.objects.get()

        self.assertIsNone(order.customer)

        self.assertEqual(
            order.total_amount,
            Decimal("20000.00")
        )

        self.assertEqual(
            OrderItem.objects.get(order=order).quantity,
            2
        )

    def test_checkout_unknown_price(self):
        response = self.post_json(
            "orders/create/",
            self.checkout_data(self.product_nsk.pk)
        )

        self.assertEqual(response.status_code, 201)

        order = Order.objects.get()

        self.assertIsNone(order.total_amount)
        self.assertIsNone(
            OrderItem.objects.get(order=order).price
        )

    def test_server_price_calculation(self):
        data = self.checkout_data(self.product.pk)

        # Попытка подменить цену со стороны клиента

        data["total_amount"] = "1.00"
        data["items"][0]["price"] = "0.50"

        response = self.post_json(
            "orders/create/",
            data
        )

        self.assertEqual(response.status_code, 201)

        self.assertEqual(
            Order.objects.get().total_amount,
            Decimal("20000.00")
        )

    def test_checkout_does_not_change_stock(self):
        response = self.post_json(
            "orders/create/",
            self.checkout_data(self.product.pk)
        )

        self.assertEqual(response.status_code, 201)

        self.product.refresh_from_db()

        self.assertEqual(self.product.stock, 10)

    # История заявок

    def test_guest_cannot_access_order_history(self):
        response = self.client.get(
            "/api/v1/account/orders/"
        )

        self.assertEqual(response.status_code, 401)

    def test_customer_order_history(self):
        customer = Customer.objects.create_user(
            email="first@example.com",
            password="TestPassword2026!"
        )

        another_customer = Customer.objects.create_user(
            email="second@example.com",
            password="TestPassword2026!"
        )

        self.client.force_login(customer)

        response = self.post_json(
            "orders/create/",
            self.checkout_data(self.product.pk)
        )

        self.assertEqual(response.status_code, 201)

        response = self.client.get(
            "/api/v1/account/orders/"
        )

        self.assertEqual(len(response.json()["items"]), 1)

        # Другой пользователь не видит чужую заявку

        self.client.force_login(another_customer)

        response = self.client.get(
            "/api/v1/account/orders/"
        )

        self.assertEqual(len(response.json()["items"]), 0)

    # CSRF-защита

    def test_csrf_protection(self):
        client = Client(enforce_csrf_checks=True)

        response = client.post(
            "/api/v1/orders/create/",
            data=json.dumps(
                self.checkout_data(self.product.pk)
            ),
            content_type="application/json"
        )

        self.assertEqual(response.status_code, 403)

    def test_dimension_range(self):

        response = self.client.get(
            "/api/v1/products/",
            {
                "d_min": 65,
                "d_max": 75
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 3)


    def test_invalid_dimension_range(self):

        response = self.client.get(
            "/api/v1/products/",
            {
                "d_min": 80,
                "d_max": 60
            }
        )

        self.assertEqual(response.status_code, 400)


    def test_default_availability_sorting(self):

        response = self.client.get(
            "/api/v1/products/"
        )

        self.assertEqual(response.status_code, 200)

        products = response.json()["items"]

        self.assertEqual(products[0]["id"], self.product.pk)
        self.assertEqual(products[1]["id"], self.product_hbb.pk)
        self.assertEqual(products[2]["id"], self.product_nsk.pk)


    def test_catalog_page_size(self):

        Product.objects.bulk_create([
            Product(
                manufacturer=self.fag,
                bearing_type=self.bearing_type,
                article=f"TEST-{number}",
                name=f"Тестовый подшипник {number}",
                stock=1
            )
            for number in range(25)
        ])

        response = self.client.get(
            "/api/v1/products/"
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(len(data["items"]), 21)
        self.assertEqual(data["page_size"], 21)