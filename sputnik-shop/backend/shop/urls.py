from django.urls import path

from . import views
from . import account


urlpatterns = [
    path("products/", views.products_view),
    path("products/<int:pk>/", views.product_view),
    path("products/<int:pk>/analogs/", views.product_analogs_view),

    path("selection/parse/", views.parse_view),
    path("selection/match/", views.match_view),
    path("selection/references/", views.references_view),

    path("account/session/", account.session_view),
    path("account/register/", account.register_view),
    path("account/login/", account.login_view),
    path("account/logout/", account.logout_view),
    path("account/profile/", account.profile_view),
    path("account/orders/", account.orders_view),

    path("cart/", account.cart_view),
    path("orders/create/", account.checkout_view),
    path("account/orders/<int:pk>/repeat/", account.repeat_order_view),
]