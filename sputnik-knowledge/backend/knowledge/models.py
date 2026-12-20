from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db.models.functions import Upper


def normalized_expression(field):
    return Upper(
        models.Func(
            models.F(field),
            models.Value(r"\s+"),
            models.Value(""),
            models.Value("g"),
            function="REGEXP_REPLACE",
            output_field=models.CharField(),
        )
    )

class Manufacturer(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100, null=True, blank=True)
    country = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        db_table = "manufacturers"

    def __str__(self):
        return self.code


class BearingType(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)
    is_thrust = models.BooleanField(default=False)

    class Meta:
        db_table = "bearing_types"

    def __str__(self):
        return self.name_ru


class PrecisionClass(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=100, null=True, blank=True)
    rank = models.IntegerField()

    class Meta:
        db_table = "precision_classes"

    def __str__(self):
        return self.code


class SealType(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)

    class Meta:
        db_table = "seal_types"

    def __str__(self):
        return self.name_ru


class CageType(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)

    class Meta:
        db_table = "cage_types"

    def __str__(self):
        return self.name_ru


class Arrangement(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)
    set_size = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "arrangements"

    def __str__(self):
        return self.name_ru


class PreloadClass(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)

    class Meta:
        db_table = "preload_classes"

    def __str__(self):
        return self.name_ru


class RollingElementMaterial(models.Model):
    name_en = models.CharField(max_length=20, unique=True)
    name_ru = models.CharField(max_length=150)

    class Meta:
        db_table = "rolling_element_materials"

    def __str__(self):
        return self.name_ru



class StandardDimension(models.Model):
    type = models.ForeignKey(
        BearingType,
        on_delete=models.PROTECT,
    )

    base_number = models.CharField(max_length=50)
    series = models.CharField(max_length=20, default="", blank=True)

    inner_d = models.DecimalField(max_digits=12, decimal_places=4)
    outer_d = models.DecimalField(max_digits=12, decimal_places=4)

    width = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    height = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    class Meta:
        db_table = "standard_dimensions"

        constraints = [
            models.UniqueConstraint(
                fields=["type", "series", "base_number"],
                name="unique_standard_dimension",
            ),
        ]

        indexes = [
            models.Index(fields=["base_number"]),

            models.Index(
                normalized_expression("base_number"),
                name="idx_base_number_norm",
            ),

            models.Index(
                fields=["type", "inner_d", "outer_d", "width", "height"],
                name="idx_dimension_geometry",
            ),
        ]

    def __str__(self):
        return f"{self.base_number} ({self.type})"


class Bearing(models.Model):
    manufacturer = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
    )

    dimension = models.ForeignKey(
        StandardDimension,
        on_delete=models.PROTECT,
    )

    designation = models.CharField(max_length=150)

    precision_class = models.ForeignKey(
        PrecisionClass,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    seal = models.ForeignKey(
        SealType,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    cage = models.ForeignKey(
        CageType,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    arrangement = models.ForeignKey(
        Arrangement,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    preload = models.ForeignKey(
        PreloadClass,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    contact_angle_deg = models.DecimalField(
        max_digits=6, decimal_places=2,
        null=True, blank=True,
    )

    rolling_element_material = models.ForeignKey(
        RollingElementMaterial,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    Cr_kN = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    C0r_kN = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    Ca_kN = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    C0a_kN = models.DecimalField(
        max_digits=12, decimal_places=4,
        null=True, blank=True,
    )

    speed_grease_rpm = models.IntegerField(null=True, blank=True)
    speed_oil_rpm = models.IntegerField(null=True, blank=True)
    speed_oil_air_rpm = models.IntegerField(null=True, blank=True)

    mass_kg = models.DecimalField(
        max_digits=12, decimal_places=6,
        null=True, blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bearings"

        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "designation"],
                name="unique_manufacturer_designation",
            ),
        ]

        indexes = [
            models.Index(fields=["designation"]),

            models.Index(
                normalized_expression("designation"),
                name="idx_designation_norm",
            ),
        ]

    def __str__(self):
        return f"{self.manufacturer} {self.designation}"


class DesignationCode(models.Model):

    class Position(models.TextChoices):
        ANY = "any", "Любая позиция"
        PREFIX = "prefix", "До базового обозначения"
        SUFFIX = "suffix", "После базового обозначения"

    manufacturer = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
    )

    code = models.CharField(max_length=50)

    position = models.CharField(
        max_length=20,
        choices=Position.choices,
        default=Position.ANY,
    )

    target_column = models.CharField(max_length=50)
    target_value = models.CharField(max_length=100)
    meaning_ru = models.CharField(max_length=200)

    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "designation_codes"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "manufacturer",
                    "position",
                    "code",
                    "target_column",
                ],
                name="unique_designation_code",
            ),
        ]

    def __str__(self):
        return f"{self.manufacturer} {self.code}: {self.meaning_ru}"


class MissingArticle(models.Model):

    class RecognitionStatus(models.TextChoices):
        PARSED = "parsed", "Распознан"
        PARTIAL = "partial", "Частично распознан"
        UNRECOGNIZED = "unrecognized", "Не распознан"

    manufacturer = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
        null=True, blank=True,
    )

    article = models.CharField(max_length=150)

    recognition_status = models.CharField(
        max_length=20,
        choices=RecognitionStatus.choices,
    )

    hits = models.IntegerField(default=1)

    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "missing_articles"

        constraints = [
            models.UniqueConstraint(
                fields=["manufacturer", "article"],
                name="unique_missing_article",
                nulls_distinct=False,
            ),
        ]

        indexes = [
            models.Index(fields=["hits"]),
        ]

    def __str__(self):
        return self.article


class ExpertUserManager(BaseUserManager):

    def create_user(self, login, password=None, **extra_fields):
        if not login:
            raise ValueError("Необходимо указать логин")

        user = self.model(
            login=login,
            **extra_fields,
        )

        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(self, login, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Суперпользователь должен иметь is_staff=True")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Суперпользователь должен иметь is_superuser=True")

        return self.create_user(login, password, **extra_fields)


class ExpertUser(AbstractBaseUser, PermissionsMixin):
    login = models.CharField(max_length=100, unique=True)

    full_name = models.CharField(
        max_length=200,
        null=True, blank=True,
    )

    password = models.CharField(
        max_length=255,
        db_column="password_hash",
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = ExpertUserManager()

    USERNAME_FIELD = "login"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "expert_users"

    def __str__(self):
        return self.login

class ApiKey(models.Model):
    key_hash = models.CharField(max_length=255, unique=True)
    owner = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "api_keys"

    def __str__(self):
        return self.owner

class JournalEntry(models.Model):
    expert = models.ForeignKey(
        ExpertUser,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    api_key = models.ForeignKey(
        ApiKey,
        on_delete=models.SET_NULL,
        null=True, blank=True,
    )

    action = models.CharField(max_length=100)

    object_type = models.CharField(
        max_length=50,
        null=True, blank=True,
    )

    object_id = models.IntegerField(null=True, blank=True)

    changes = models.JSONField(null=True, blank=True)

    ip_address = models.CharField(
        max_length=45,
        null=True, blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "journal_entries"

    def __str__(self):
        return f"{self.action} — {self.created_at}"
