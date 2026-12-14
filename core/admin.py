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

    # Completed donations are history records (see FB-38), so admins can
    # view them but not change or delete them.
    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.status == FoodListing.Status.COMPLETED:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.status == FoodListing.Status.COMPLETED:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        # Bulk delete would skip the per-donation check above.
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions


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

    # Requests are the record of who reserved and collected food, so the
    # admin can monitor them but not add, change or delete them.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
