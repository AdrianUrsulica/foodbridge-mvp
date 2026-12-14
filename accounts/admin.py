from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class FoodBridgeUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("FoodBridge", {"fields": ("role",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("FoodBridge", {"fields": ("email", "role")}),
    )

    # FB-35: show each user's role in the admin user list.
    list_display = (
        "username",
        "email",
        "role",
        "is_staff",
        "is_active",
        "date_joined",
    )
    list_filter = ("role", "is_staff", "is_active")
    search_fields = ("username", "email")
