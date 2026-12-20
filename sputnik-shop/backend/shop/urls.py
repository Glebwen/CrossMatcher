from django.urls import path

from . import views


urlpatterns = [
    path("products/", views.products_view),
    path("products/<int:pk>/", views.product_view),
    path("products/<int:pk>/analogs/", views.product_analogs_view),

    path("selection/parse/", views.parse_view),
    path("selection/match/", views.match_view),
    path("selection/references/", views.references_view),
]