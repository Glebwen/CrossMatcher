from django.contrib import admin
from django.urls import path, include

from knowledge import expert_api


urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/v1/", include("knowledge.urls")),

    path("api/expert/session/", expert_api.session_view),
    path("api/expert/login/", expert_api.login_view),
    path("api/expert/logout/", expert_api.logout_view),
    path("api/expert/dashboard/", expert_api.dashboard_view),
    path("api/expert/references/", expert_api.references_view),
    path("api/expert/references/<slug:resource>/", expert_api.reference_view),
    path("api/expert/references/<slug:resource>/<int:pk>/", expert_api.reference_view),
    path("api/expert/dimensions/", expert_api.dimensions_view),
    path("api/expert/dimensions/<int:pk>/", expert_api.dimensions_view),
    path("api/expert/bearings/", expert_api.bearings_view),
    path("api/expert/bearings/<int:pk>/", expert_api.bearings_view),
    path("api/expert/rules/", expert_api.rules_view),
    path("api/expert/rules/<int:pk>/", expert_api.rules_view),
    path("api/expert/missing-articles/", expert_api.missing_articles_view),
    path("api/expert/missing-articles/<int:pk>/", expert_api.missing_articles_view),
]