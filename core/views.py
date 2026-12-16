from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import User
from .forms import FoodListingForm
from .models import FoodListing, FoodRequest

@login_required
def food_listings(request):
    FoodListing.objects.filter(
        status=FoodListing.Status.AVAILABLE,
        collection_deadline__lte=timezone.now(),
    ).update(status=FoodListing.Status.EXPIRED)

    listings = FoodListing.objects.filter(
        status=FoodListing.Status.AVAILABLE,
        collection_deadline__gt=timezone.now(),
    ).order_by("collection_deadline")

        # FB-32: search by title and filter by category and location.
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    location = request.GET.get("location", "").strip()

    if search:
        listings = listings.filter(title__icontains=search)
    if category:
        listings = listings.filter(category__icontains=category)
    if location:
        listings = listings.filter(location__icontains=location)

    is_searching = bool(search or category or location)

    requested_listing_ids = set()

    if request.user.role == "RECIPIENT":
        requested_listing_ids = set(
            FoodRequest.objects.filter(
                recipient=request.user,
                status__in=[
                    FoodRequest.Status.PENDING,
                    FoodRequest.Status.ACCEPTED,
                ],
            ).values_list("food_listing_id", flat=True)
        )

    for listing in listings:
        listing.already_requested = (
            listing.id in requested_listing_ids
        )

    return render(
        request,
        "core/food_listings.html",
        {
            "listings": listings,
            "search": search,
            "category": category,
            "location": location,
            "is_searching": is_searching,
        },
    )

@login_required
def create_food_listing(request):
    # Only authenticated Donors can create listings.
    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can create food listings."
        )

    if request.method == "POST":
        form = FoodListingForm(request.POST)

        if form.is_valid():
            # Create listing without saving yet.
            listing = form.save(commit=False)

            # Automatically assign the logged-in Donor.
            listing.donor = request.user

            # Save the listing to the database.
            listing.save()

            messages.success(
                request,
                "Food listing created successfully!"
            )

            return redirect("food_listings")

    else:
        form = FoodListingForm()

    return render(
        request,
        "core/create_food_listing.html",
        {"form": form},
    )


def get_own_listing(request, pk):
    """Return the listing only if it belongs to the logged-in user.

    Anyone else (another Donor or a Recipient) gets a 404, so they
    cannot edit or delete it and cannot tell whether it exists.
    """
    return get_object_or_404(FoodListing, pk=pk, donor=request.user)


@login_required
def my_food_listings(request):
    # Only Donors have their own listings to manage.
    FoodListing.objects.filter(
        donor=request.user,
        status=FoodListing.Status.AVAILABLE,
        collection_deadline__lte=timezone.now(),
    ).update(status=FoodListing.Status.EXPIRED)

    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can manage food listings."
        )

    listings = FoodListing.objects.filter(
        donor=request.user
    ).order_by("collection_deadline")

    return render(
        request,
        "core/my_food_listings.html",
        {"listings": listings},
    )



@login_required
def edit_food_listing(request, pk):
    listing = get_own_listing(request, pk)
    original_title = listing.title

    
    # Do not allow unavailable or completed listings to be edited.
    if listing.status in (
        FoodListing.Status.UNAVAILABLE,
        FoodListing.Status.COMPLETED,
    ):
        raise PermissionDenied(
            "Unavailable or completed food listings cannot be edited."
        )

   
    if request.method == "POST":
        form = FoodListingForm(request.POST, instance=listing)

        if form.is_valid():
            # Reactivate an expired listing only after
            # the new deadline has passed validation.
            if (
                listing.status == FoodListing.Status.EXPIRED
                or listing.collection_deadline <= timezone.now()
            ):
                listing.status = FoodListing.Status.AVAILABLE

            form.save()

            messages.success(
                request,
                f'"{listing.title}" was updated.'
            )

            return redirect("my_food_listings")

    else:
        form = FoodListingForm(instance=listing)

    return render(
        request,
        "core/edit_food_listing.html",
        {"form": form, "listing_title": original_title},
    )


@login_required
def delete_food_listing(request, pk):
    listing = get_own_listing(request, pk)


    # Prevent completed donations from being deleted.
    if listing.status == FoodListing.Status.COMPLETED:
        raise PermissionDenied(
            "Completed donations cannot be deleted."
        )


    # A GET request only shows the confirmation page.
    # The listing is deleted only after the Donor confirms (POST).
    if request.method == "POST":
        title = listing.title
        listing.delete()

        messages.success(
            request,
            f'"{title}" was deleted.'
        )

        return redirect("my_food_listings")

    return render(
        request,
        "core/delete_food_listing.html",
        {"listing": listing},
    )

@login_required
def request_food_listing(request, listing_id):

    # Requests must be submitted using POST.
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Only Recipients can request food.
    if request.user.role != User.Role.RECIPIENT:
        raise PermissionDenied(
            "Only Recipients can request food listings."
        )

    listing = get_object_or_404(
        FoodListing,
        pk=listing_id,
    )

    # Prevent requesting an unavailable listing.
    if listing.status != FoodListing.Status.AVAILABLE:
        messages.error(
            request,
            "This food listing is no longer available."
        )
        return redirect("food_listings")

    # Prevent requesting expired food listings.
    if listing.collection_deadline <= timezone.now():
        messages.error(
            request,
            "The collection deadline has expired."
        )
        return redirect("food_listings")

    # Prevent duplicate active requests.
    if FoodRequest.objects.filter(
        recipient=request.user,
        food_listing=listing,
        status__in=[
            FoodRequest.Status.PENDING,
            FoodRequest.Status.ACCEPTED,
        ],
    ).exists():
        messages.error(
            request,
            "You have already requested this food listing."
        )
        return redirect("food_listings")

    try:
        with transaction.atomic():
            FoodRequest.objects.create(
                recipient=request.user,
                food_listing=listing,
                status=FoodRequest.Status.PENDING,
            )

    except IntegrityError:
        messages.error(
            request,
            "You already have an active request for this listing."
        )
        return redirect("food_listings")

    messages.success(
        request,
        "Food request submitted successfully!"
    )

    return redirect("food_listings")

@login_required
def received_food_requests(request):
    # Only Donors can see requests made on their listings.
    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can view received food requests."
        )

    # Only requests for this Donor's own listings, newest first.
    food_requests = (
        FoodRequest.objects.filter(
            food_listing__donor=request.user
        )
        .select_related("food_listing", "recipient")
        .order_by("-created_at", "-id")
    )

    return render(
        request,
        "core/received_food_requests.html",
        {"food_requests": food_requests},
    )

@login_required
def accept_food_request(request, pk):
    # Only POST requests are allowed.
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Only Donors can accept food requests.
    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can accept food requests."
        )

    # Find the request and verify listing ownership.
    food_request = get_object_or_404(
        FoodRequest,
        pk=pk,
        food_listing__donor=request.user,
    )

    listing = food_request.food_listing

    # Only pending requests can be accepted.
    if food_request.status != FoodRequest.Status.PENDING:
        raise PermissionDenied(
            "Only pending food requests can be accepted."
        )

    # Expired or unavailable listings cannot be accepted.
    if (
        listing.status != FoodListing.Status.AVAILABLE
        or listing.collection_deadline <= timezone.now()
    ):
        raise PermissionDenied(
            "This food listing is no longer available."
        )

    # Accept the selected request.
    food_request.status = FoodRequest.Status.ACCEPTED
    food_request.save(update_fields=["status", "updated_at"])

    # Make the listing unavailable for further requests.
    listing.status = FoodListing.Status.UNAVAILABLE
    listing.save(update_fields=["status", "updated_at"])

    # Reject other pending requests for this listing.
    FoodRequest.objects.filter(
        food_listing=listing,
        status=FoodRequest.Status.PENDING,
    ).exclude(pk=food_request.pk).update(
        status=FoodRequest.Status.REJECTED
    )

    messages.success(
        request,
        "Food request accepted successfully."
    )

    return redirect("received_food_requests")

@login_required
def reject_food_request(request, pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can reject food requests."
        )

    food_request = get_object_or_404(
        FoodRequest,
        pk=pk,
        food_listing__donor=request.user,
    )

    if food_request.status != FoodRequest.Status.PENDING:
        messages.error(
            request,
            "Only pending requests can be rejected."
        )
        return redirect("received_food_requests")

    food_request.status = FoodRequest.Status.REJECTED
    food_request.save(update_fields=["status", "updated_at"])

    messages.success(
        request,
        "Food request rejected successfully."
    )

    return redirect("received_food_requests")

@login_required
def my_food_requests(request):
    # Only authenticated Recipients can access this page.
    if request.user.role != "RECIPIENT":
        raise PermissionDenied(
            "Only Recipients can view their food requests."
        )

    # Retrieve only requests belonging to the logged-in Recipient.
    food_requests = (
        FoodRequest.objects.filter(
            recipient=request.user
        )
        .select_related(
            "food_listing",
            "food_listing__donor",
        )
        .order_by("-created_at", "-id")
    )

    return render(
        request,
        "core/my_food_requests.html",
        {
            "food_requests": food_requests,
            "now": timezone.now(),
        },
    )

@login_required
def confirm_food_collection(request, request_id):

    # Only POST requests are allowed.
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Only Recipients can confirm collection.
    if request.user.role != "RECIPIENT":
        raise PermissionDenied(
            "Only Recipients can confirm food collection."
        )

    with transaction.atomic():

        food_request = get_object_or_404(
            FoodRequest.objects.select_related(
                "food_listing"
            ).select_for_update(),
            pk=request_id,
            recipient=request.user,
        )

        # Only accepted requests can be confirmed.
        if food_request.status != FoodRequest.Status.ACCEPTED:
            messages.error(
                request,
                "Only accepted food requests can be confirmed as collected."
            )
            return redirect("my_food_requests")

        # Prevent duplicate collection confirmations.
        if food_request.collected_at is not None:
            messages.error(
                request,
                "Collection has already been confirmed."
            )
            return redirect("my_food_requests")

        # Collection must happen before the deadline.
        if food_request.food_listing.collection_deadline <= timezone.now():
            messages.error(
                request,
                "The collection deadline has expired."
            )
            return redirect("my_food_requests")

        # Record collection confirmation timestamp.
        food_request.collected_at = timezone.now()
        food_request.save(
            update_fields=["collected_at", "updated_at"]
        )

    messages.success(
        request,
        "Food collection confirmed successfully!"
    )

    return redirect("my_food_requests")

@login_required
def donor_collection_confirmations(request):

    # Only Donors can view collection confirmations.
    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can view collection confirmations."
        )

    # Show only confirmed collections for this Donor's listings.
    confirmed_requests = (
        FoodRequest.objects.filter(
            food_listing__donor=request.user,
            status=FoodRequest.Status.ACCEPTED,
            collected_at__isnull=False,
        )
        .select_related(
            "recipient",
            "food_listing",
        )
        .order_by("-collected_at", "-id")
    )

    return render(
        request,
        "core/donor_collection_confirmations.html",
        {
            "confirmed_requests": confirmed_requests,
        },
    )


@login_required
def complete_donation(request, pk):
    # Completing a donation must be done with POST.
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Only Donors can complete donations.
    if request.user.role != User.Role.DONOR:
        raise PermissionDenied(
            "Only Donors can complete donations."
        )

    # Donors can only complete their own listings.
    listing = get_object_or_404(
        FoodListing,
        pk=pk,
        donor=request.user,
    )

    # A donation can only be completed once.
    if listing.status == FoodListing.Status.COMPLETED:
        messages.error(
            request,
            "This donation is already completed."
        )
        return redirect("my_food_listings")

    # The accepted request must have a confirmed collection.
    has_confirmed_collection = listing.requests.filter(
        status=FoodRequest.Status.ACCEPTED,
        collected_at__isnull=False,
    ).exists()

    if not has_confirmed_collection:
        messages.error(
            request,
            "This donation has no confirmed collection yet."
        )
        return redirect("my_food_listings")

    listing.status = FoodListing.Status.COMPLETED
    listing.completed_at = timezone.now()
    listing.save(
        update_fields=["status", "completed_at", "updated_at"]
    )

    messages.success(
        request,
        "Donation marked as completed."
    )
    return redirect("my_food_listings")


@login_required
def donation_history(request):
    """Display completed donations for the logged-in user."""

    if request.user.role == User.Role.DONOR:
        donations = (
            FoodRequest.objects.filter(
                food_listing__donor=request.user,
                food_listing__status=FoodListing.Status.COMPLETED,
                status=FoodRequest.Status.ACCEPTED,
                collected_at__isnull=False,
            )
            .select_related("food_listing", "recipient")
            .order_by("-food_listing__completed_at", "-id")
        )

    elif request.user.role == User.Role.RECIPIENT:
        donations = (
            FoodRequest.objects.filter(
                recipient=request.user,
                food_listing__status=FoodListing.Status.COMPLETED,
                status=FoodRequest.Status.ACCEPTED,
                collected_at__isnull=False,
            )
            .select_related("food_listing", "food_listing__donor")
            .order_by("-food_listing__completed_at", "-id")
        )

    else:
        raise PermissionDenied(
            "Only Donors and Recipients can view donation history."
        )

    return render(
        request,
        "core/donation_history.html",
        {"donations": donations},
    )

@login_required
def cancel_food_request(request, request_id):
    # Only POST requests are allowed.
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    # Only Recipients can cancel their requests.
    if request.user.role != User.Role.RECIPIENT:
        raise PermissionDenied(
            "Only Recipients can cancel food requests."
        )

    with transaction.atomic():
        food_request = get_object_or_404(
            FoodRequest.objects.select_for_update(),
            pk=request_id,
            recipient=request.user,
        )

        listing = get_object_or_404(
            FoodListing.objects.select_for_update(),
            pk=food_request.food_listing_id,
        )

        # Only Pending or Accepted requests can be cancelled.
        if food_request.status not in (
            FoodRequest.Status.PENDING,
            FoodRequest.Status.ACCEPTED,
        ):
            messages.error(
                request,
                "This food request cannot be cancelled."
            )
            return redirect("my_food_requests")

        # Collected requests cannot be cancelled.
        if food_request.collected_at is not None:
            messages.error(
                request,
                "Collected food requests cannot be cancelled."
            )
            return redirect("my_food_requests")

        # FB-38: Protect completed donations from cancellation,
        # even when the collection timestamp is missing.
        if (
            listing.status == FoodListing.Status.COMPLETED
            or listing.completed_at is not None
        ):
            messages.error(
                request,
                "Requests associated with completed donations cannot be cancelled."
            )
            return redirect("my_food_requests")

        was_accepted = (
            food_request.status == FoodRequest.Status.ACCEPTED
        )

        # Update the request status.
        food_request.status = FoodRequest.Status.CANCELLED
        food_request.save(
            update_fields=["status", "updated_at"]
        )

        # Reopen the listing only if the deadline has not expired
        # and the donation has not been completed.
        if (
            was_accepted
            and listing.status == FoodListing.Status.UNAVAILABLE
            and listing.collection_deadline > timezone.now()
            and listing.completed_at is None
        ):
            listing.status = FoodListing.Status.AVAILABLE
            listing.save(
                update_fields=["status", "updated_at"]
            )

    messages.success(
        request,
        "Food request cancelled successfully."
    )

    return redirect("my_food_requests")
