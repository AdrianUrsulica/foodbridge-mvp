"""FB-35: basic donation reporting for administrators."""
from django.db.models import Q
from django.utils import timezone

from .models import FoodListing


def donation_statistics():
    """Count food listings by donation status.

    The counts are worked out from the current database records, so an
    AVAILABLE listing whose collection deadline has already passed is
    counted as expired even if its status has not been updated yet.
    """
    now = timezone.now()
    listings = FoodListing.objects.all()

    return {
        "total": listings.count(),
        # Still open for requests.
        "available": listings.filter(
            status=FoodListing.Status.AVAILABLE,
            collection_deadline__gt=now,
        ).count(),
        # A request was accepted, so the food is reserved for a recipient.
        "reserved": listings.filter(
            status=FoodListing.Status.UNAVAILABLE,
        ).count(),
        # Collection confirmed and the donation marked as completed.
        "collected": listings.filter(
            status=FoodListing.Status.COMPLETED,
        ).count(),
        # Deadline passed before anyone reserved it.
        "expired": listings.filter(
            Q(status=FoodListing.Status.EXPIRED)
            | Q(
                status=FoodListing.Status.AVAILABLE,
                collection_deadline__lte=now,
            )
        ).count(),
    }
