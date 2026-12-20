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
]