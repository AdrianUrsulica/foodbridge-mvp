from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Q


class FoodListing(models.Model):

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        UNAVAILABLE = "unavailable", "Unavailable"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    donor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_listings"
    )

    title = models.CharField(max_length=200)

    category = models.CharField(max_length=100)

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    location = models.CharField(max_length=255)

    collection_deadline = models.DateTimeField()

    description = models.TextField(
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    def clean(self):
        super().clean()


        if self.title and not self.title.strip():
            raise ValidationError({
                "title": "Food listing title cannot contain only whitespace."
            })


        if self.donor_id is not None and self.donor.role != "DONOR":
            raise ValidationError({
                "donor": "Only users with the Donor role can own food listings."
            })

        if self.collection_deadline and self.collection_deadline <= timezone.now():
            raise ValidationError({
                "collection_deadline": "Collection deadline must be in the future."
            })


    def __str__(self):
        return self.title

    def __str__(self):
        return self.title


class FoodRequest(models.Model):

    collected_at = models.DateTimeField(
        null=True,
        blank=True,
        default=None,
    )

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_requests",
    )

    food_listing = models.ForeignKey(
        FoodListing,
        on_delete=models.CASCADE,
        related_name="requests",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "food_listing"],
                condition=Q(
                    status__in=["pending", "accepted"]
                ),
                name="unique_active_food_request",
            ),
        ]

    def __str__(self):
        return (
            f"{self.recipient.username} - "
            f"{self.food_listing.title} "
            f"({self.get_status_display()})"
        )
