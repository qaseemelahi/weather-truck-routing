from django.urls import path

from routing.api import views

urlpatterns = [
    path("health", views.health),
    path("places", views.places),
    path("plan", views.plan),
]
