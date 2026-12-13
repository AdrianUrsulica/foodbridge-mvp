from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .forms import RegisterForm
from .models import User
from core.models import FoodListing, FoodRequest
from django.utils import timezone


def register_view(request):
    if request.user.is_authenticated:
        return redirect("role_home")
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("role_home")
    else:
        form = RegisterForm()
    return render(request, "accounts/register.html", {"form": form})


@login_required
def role_home(request):
    if request.user.role == User.Role.DONOR:
        return redirect("donor_home")
    if request.user.role == User.Role.RECIPIENT:
        return redirect("recipient_home")
    return redirect("login")



@login_required
def donor_home(request):
    if request.user.role != User.Role.DONOR:
        return redirect("recipient_home")

    listings = FoodListing.objects.filter(
        donor=request.user
    )

    context = {
        "active_listings_count": listings.filter(
            status=FoodListing.Status.AVAILABLE,
            collection_deadline__gt=timezone.now(),
        ).count(),

        "pending_requests_count": FoodRequest.objects.filter(
            food_listing__donor=request.user,
            status=FoodRequest.Status.PENDING,
        ).count(),

        "completed_donations_count": listings.filter(
            status=FoodListing.Status.COMPLETED,
        ).count(),

        "upcoming_collections": FoodRequest.objects.filter(
            food_listing__donor=request.user,
            status=FoodRequest.Status.ACCEPTED,
            collected_at__isnull=True,
            food_listing__collection_deadline__gt=timezone.now(),
        ).select_related(
            "food_listing", "recipient"
        ).order_by(
            "food_listing__collection_deadline"
        ),

    }

    return render(request, "accounts/donor_home.html", context)




@login_required
def recipient_home(request):
    if request.user.role != User.Role.RECIPIENT:
        return redirect("donor_home")

    requests = FoodRequest.objects.filter(
        recipient=request.user
    )

    context = {
        "submitted_requests_count": requests.count(),

        "accepted_requests_count": requests.filter(
            status=FoodRequest.Status.ACCEPTED,
        ).count(),

        "completed_collections_count": requests.filter(
            status=FoodRequest.Status.ACCEPTED,
            collected_at__isnull=False,
        ).count(),

        "upcoming_collections": requests.filter(
            status=FoodRequest.Status.ACCEPTED,
            collected_at__isnull=True,
            food_listing__collection_deadline__gt=timezone.now(),
        ).select_related(
            "food_listing"
        ).order_by(
            "food_listing__collection_deadline"
        ),
    }

    return render(
        request,
        "accounts/recipient_home.html",
        context,
    )
