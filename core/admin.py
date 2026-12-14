from django.contrib import admin

from .models import FoodListing, FoodRequest
from .reports import donation_statistics


@admin.register(FoodListing)
class FoodListingAdmin(admin.ModelAdmin):
    """FB-35: lets staff monitor food listings and see donation totals."""

    list_display = (
        "title",
        "donor",
        "category",
        "quantity",
        "location",
        "collection_deadline",
        "status",
    )
    list_filter = ("status", "category", "collection_deadline")
    search_fields = ("title", "category", "location", "donor__username")
    list_select_related = ("donor",)
    ordering = ("-created_at",)

    def changelist_view(self, request, extra_context=None):
        # Add the donation report above the list of food listings.
        extra_context = extra_context or {}
        extra_context["donation_stats"] = donation_statistics()
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(FoodRequest)
class FoodRequestAdmin(admin.ModelAdmin):
    """FB-35: lets staff monitor food requests and their status."""

    list_display = (
        "food_listing",
        "recipient",
        "status",
        "created_at",
        "collected_at",
    )
    list_filter = ("status",)
    search_fields = ("food_listing__title", "recipient__username")
    list_select_related = ("food_listing", "recipient")
    ordering = ("-created_at",)
