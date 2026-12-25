from django.urls import include, path
from drf_spectacular.views import SpectacularJSONAPIView
from rest_framework.permissions import AllowAny

urlpatterns = [
    path("api/v1/", include("modules.core.urls")),
    path("api/v1/schema/", SpectacularJSONAPIView.as_view(permission_classes=[AllowAny])),
]

handler404 = "modules.core.errors.not_found"
handler500 = "modules.core.errors.server_error"
