from django.contrib.auth.base_user import (
    AbstractBaseUser,
    BaseUserManager,
)
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


# Производители

class Manufacturer(models.Model):
    code = models.CharField(
        max_length=20,
        unique=True,
    )

    name = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "manufacturers"
        ordering = ["code"]

    def __str__(self):
        return self.code


# Типы подшипников

class BearingType(models.Model):
    code = models.CharField(
        max_length=20,
        unique=True,
    )

    name_ru = models.CharField(
        max_length=150,
    )

    class Meta:
        db_table = "bearing_types"
        ordering = ["code"]

    def __str__(self):
        return self.name_ru


# Товары

class Product(models.Model):
    manufacturer = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
        related_name="products",
    )

    bearing_type = models.ForeignKey(
        BearingType,
        on_delete=models.PROTECT,
        related_name="products",
        null=True,
        blank=True,
    )

    knowledge_bearing_id = models.IntegerField(
        null=True,
        blank=True,
        db_index=True,
    )

    external_1c_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        unique=True,
    )

    article = models.CharField(max_length=150)
    name = models.CharField(max_length=255)

    description = models.TextField(
        null=True,
        blank=True,
    )

    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    stock = models.PositiveIntegerField(
        default=0,
    )

    # Габариты

    inner_d = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    outer_d = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    width = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    height = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    # Конструктивные характеристики

    precision_class = models.CharField(
        max_length=20,
        null=True,
        blank=True,
    )

    seal = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    cage = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    arrangement = models.CharField(
        max_length=20,
        null=True,
        blank=True,
    )

    preload = models.CharField(
        max_length=20,
        null=True,
        blank=True,
    )

    contact_angle_deg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )

    rolling_element = models.CharField(
        max_length=30,
        null=True,
        blank=True,
    )

    # Грузоподъёмность

    Cr_kN = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    C0r_kN = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    Ca_kN = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    C0a_kN = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    # Частота вращения

    speed_grease_rpm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    speed_oil_rpm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    speed_oil_air_rpm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    # Масса

    mass_kg = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products"

        ordering = ["article"]

        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "article"],
                name="shop_unique_product_article",
            ),
        ]

        indexes = [
            models.Index(fields=["article"]),

            models.Index(fields=[
                "bearing_type",
                "inner_d",
                "outer_d",
            ]),

            models.Index(fields=["price"]),
        ]

    def __str__(self):
        return f"{self.manufacturer.code} {self.article}"


# Изображения по типам подшипников

class ProductImage(models.Model):
    bearing_type = models.ForeignKey(
        BearingType,
        on_delete=models.CASCADE,
        related_name="images",
        db_column="product_type_id",
    )

    file_path = models.CharField(
        max_length=500,
    )

    is_main = models.BooleanField(
        default=False,
    )

    class Meta:
        db_table = "product_images"

        constraints = [
            models.UniqueConstraint(
                fields=["bearing_type"],
                condition=Q(is_main=True),
                name="shop_unique_main_type_image",
            ),
        ]

    def __str__(self):
        return self.file_path


# Управление учётными записями клиентов

class CustomerManager(BaseUserManager):

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Необходимо указать email")

        email = self.normalize_email(email).lower()

        user = self.model(
            email=email,
            **extra_fields,
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields["is_staff"] is not True:
            raise ValueError("Администратор должен иметь is_staff=True")

        if extra_fields["is_superuser"] is not True:
            raise ValueError("Администратор должен иметь is_superuser=True")

        return self.create_user(
            email,
            password,
            **extra_fields,
        )


# Клиенты

class Customer(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(
        max_length=254,
        unique=True,
    )

    password = models.CharField(
        max_length=255,
        db_column="password_hash",
    )

    full_name = models.CharField(
        max_length=200,
        null=True,
        blank=True,
    )

    organization = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    phone = models.CharField(
        max_length=30,
        null=True,
        blank=True,
    )

    address = models.CharField(
        max_length=500,
        null=True,
        blank=True,
    )

    amocrm_contact_id = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    is_staff = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    objects = CustomerManager()

    USERNAME_FIELD = "email"

    REQUIRED_FIELDS = []

    class Meta:
        db_table = "customers"

    def __str__(self):
        return self.email


# Заявки

class Order(models.Model):

    class Status(models.TextChoices):
        NEW = "new", "Новая"
        IN_PROGRESS = "in_progress", "В обработке"
        COMPLETED = "completed", "Выполнена"
        CANCELLED = "cancelled", "Отменена"

    class CRMStatus(models.TextChoices):
        PENDING = "pending", "Ожидает отправки"
        SENT = "sent", "Отправлена"
        ERROR = "error", "Ошибка отправки"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        related_name="orders",
        null=True,
        blank=True,
    )

    number = models.CharField(
        max_length=50,
        unique=True,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.NEW,
    )

    full_name = models.CharField(
        max_length=200,
    )

    organization = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    email = models.EmailField(
        max_length=254,
    )

    phone = models.CharField(
        max_length=30,
    )

    delivery_address = models.CharField(
        max_length=500,
        null=True,
        blank=True,
    )

    comment = models.TextField(
        null=True,
        blank=True,
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    amocrm_deal_id = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    amocrm_sync_status = models.CharField(
        max_length=30,
        choices=CRMStatus.choices,
        default=CRMStatus.PENDING,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "orders"

        ordering = ["-created_at"]

    def __str__(self):
        return self.number


# Позиции заявки

class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )

    price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        db_table = "order_items"

        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"],
                name="shop_unique_order_product",
            ),

            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="shop_positive_order_quantity",
            ),
        ]

    def __str__(self):
        return f"{self.order.number}: {self.product}"


# Журнал действий

class JournalEntry(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        related_name="journal_entries",
        null=True,
        blank=True,
    )

    action = models.CharField(
        max_length=100,
    )

    object_type = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    object_id = models.IntegerField(
        null=True,
        blank=True,
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "journal_entries"

        ordering = ["-created_at"]

    def __str__(self):
        return self.action