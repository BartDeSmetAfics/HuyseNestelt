from django.urls import path

from . import views

urlpatterns = [
    path("inloggen/", views.inloggen, name="inloggen"),
    path("uitloggen/", views.uitloggen, name="uitloggen"),
    path("beveiliging/", views.beveiligingspagina, name="beveiliging"),
    path("beveiliging/deblokkeer/<int:pk>/", views.deblokkeer, name="deblokkeer"),
    path("health/", views.health, name="health"),
    path("robots.txt", views.robots, name="robots"),
]
