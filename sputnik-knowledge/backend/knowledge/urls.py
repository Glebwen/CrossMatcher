from django.urls import path

from .views import (
    ParseView,
    MatchView,
    BearingListView,
    BearingDetailView,
    BearingAnalogsView,
    ReferencesView,
)


urlpatterns = [
    path("parse/", ParseView.as_view()),

    path("match/", MatchView.as_view()),

    path("bearings/", BearingListView.as_view()),

    path(
        "bearings/<int:pk>/",
        BearingDetailView.as_view(),
    ),

    path(
        "bearings/<int:pk>/analogs/",
        BearingAnalogsView.as_view(),
    ),

    path("references/", ReferencesView.as_view()),
]