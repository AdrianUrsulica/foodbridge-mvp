
from django.urls import path
from . import views

urlpatterns = [
    path("", views.food_listings, name="food_listings"),
    path("create/", views.create_food_listing, name="create_food_listing"),
    path("mine/", views.my_food_listings, name="my_food_listings"),
    path(
        "<int:pk>/edit/",
        views.edit_food_listing,
        name="edit_food_listing",
    ),
    path(
        "<int:pk>/delete/",
        views.delete_food_listing,
        name="delete_food_listing",
    ),

path(
    "<int:listing_id>/request/",
    views.request_food_listing,
    name="request_food_listing",
),
    path(
        "received-requests/",
        views.received_food_requests,
        name="received_food_requests",
    ),

path(
    "requests/<int:pk>/accept/",
    views.accept_food_request,
    name="accept_food_request",
),

path(
    "requests/<int:pk>/reject/",
    views.reject_food_request,
    name="reject_food_request",
),
]

