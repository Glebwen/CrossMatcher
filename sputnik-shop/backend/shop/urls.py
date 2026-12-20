from django.urls import path

from . import views


urlpatterns = [
    path("selection/parse/", views.parse_view),
    path("selection/match/", views.match_view),
    path("selection/references/", views.references_view),
]