from django.urls import include, path

urlpatterns = [
    path("", include("toegang.urls")),
    path("", include("sponsors.urls")),
]
