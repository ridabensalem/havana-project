from django.urls import include, path
from drf_spectacular.views import SpectacularJSONAPIView

from modules.access.urls import sign_in_urlpatterns
from modules.core.policies import PolicyPermission, Public


class ApiDescriptionView(SpectacularJSONAPIView):
    authentication_classes = ()
    permission_classes = (PolicyPermission,)
    policy = Public("Describes the API. The code is public too.")


urlpatterns = [
    path("api/v1/", include("modules.core.urls")),
    path("api/v1/", include("modules.access.urls")),
    path("api/v1/", include("modules.guests.urls")),
    path("api/v1/", include("modules.beds.urls")),
    path("api/v1/", include("modules.cases.urls")),
    path("api/v1/", include("modules.kitchen.urls")),
    path("api/v1/", include("modules.outreach.urls")),
    path("api/v1/", include("modules.volunteers.urls")),
    path("api/v1/", include("modules.donations.urls")),
    path("api/v1/", include("modules.records.urls")),
    path("api/v1/", include("modules.reports.urls")),
    path("api/v1/schema/", ApiDescriptionView.as_view()),
    path("_allauth/browser/v1/", include(sign_in_urlpatterns)),
]

handler404 = "modules.core.errors.not_found"
handler500 = "modules.core.errors.server_error"
