from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .django_views import AsyncGreetingView, GreetingView, greeting, greeting_async
from .dmr_views import AsyncGreetingController, GreetingController
from .drf_views import (
    GreetingAPIView,
    GreetingViewSet,
    greeting as create_author_drf,
)
from .ninja_views import ninja_api as ninja_api


drf_router = SimpleRouter()
drf_router.register("greeting", GreetingViewSet, basename="drf-greeting-viewset")

urlpatterns = [
    path("django/sync/fbv/greeting/", greeting, name="fbv_greeting"),
    path("django/async/fbv/greeting/", greeting_async, name="fbv_greeting_async"),
    path("django/sync/cbv/greeting/", GreetingView.as_view(), name="cbv_greeting"),
    path("django/async/cbv/greeting/", AsyncGreetingView.as_view(), name="cbv_greeting_async"),
    path("drf/sync/fbv/greeting/", create_author_drf, name="drf_fbv_greeting"),
    path("drf/sync/cbv/greeting/", GreetingAPIView.as_view(), name="drf_cbv_greeting"),
    path("drf/sync/viewset/", include(drf_router.urls)),
    path("dmr/sync/greeting/", GreetingController.as_view(), name="dmr_sync_greeting"),
    path("dmr/async/greeting/", AsyncGreetingController.as_view(), name="dmr_async_greeting"),
    path("ninja/", ninja_api.urls),
]
