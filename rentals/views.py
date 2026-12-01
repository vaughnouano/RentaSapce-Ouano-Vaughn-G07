from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User

from .forms import BookingForm, RentalItemForm, StorefrontForm
from .models import Booking, Category, RentalItem, Storefront


def _require_approved_owner(request):
    if request.user.verification_status != User.Verification.APPROVED:
        messages.error(
            request,
            "Your business must be verified and approved by an admin before you can manage listings.",
        )
        return False
    return True


def _parse_iso_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@login_required
def browse_items(request):
    q = (request.GET.get("q") or "").strip()
    cat_slug = (request.GET.get("category") or "").strip()
    location = (request.GET.get("location") or "").strip()

    items = (
        RentalItem.objects.select_related("category", "owner", "storefront")
        .filter(is_active=True, owner__verification_status=User.Verification.APPROVED)
    )
    if q:
        items = items.filter(
            Q(title__icontains=q)
            | Q(description__icontains=q)
            | Q(owner__business_name__icontains=q)
            | Q(storefront__name__icontains=q)
        )
    if cat_slug:
        items = items.filter(category__slug=cat_slug)
    if location:
        items = items.filter(location__icontains=location)

    return render(
        request,
        "rentals/browse.html",
        {
            "items": items,
            "categories": Category.objects.all(),
            "q": q,
            "selected_category": cat_slug,
            "location": location,
        },
    )


@login_required
def item_detail(request, pk):
    item = get_object_or_404(
        RentalItem.objects.select_related("category", "owner", "storefront"),
        pk=pk,
    )
    is_own_or_admin = request.user == item.owner or request.user.is_admin_role
    if not is_own_or_admin and (
        not item.is_active or item.owner.verification_status != User.Verification.APPROVED
    ):
        raise Http404

    check_start = _parse_iso_date(request.GET.get("check_start"))
    check_end = _parse_iso_date(request.GET.get("check_end"))
    availability_result = None
    if check_start and check_end:
        if check_end < check_start:
            availability_result = {"error": "End date must be on or after start date."}
        else:
            avail = item.available_quantity_for_range(check_start, check_end)
            availability_result = {
                "start": check_start,
                "end": check_end,
                "available": avail,
            }

    booking_form = BookingForm(
        item=item,
        initial={"start_date": timezone.localdate(), "end_date": timezone.localdate(), "quantity": 1},
    )
    return render(
        request,
        "rentals/item_detail.html",
        {
            "item": item,
            "booking_form": booking_form,
            "upcoming_bookings": item.upcoming_bookings(),
            "availability_result": availability_result,
            "check_start": request.GET.get("check_start", ""),
            "check_end": request.GET.get("check_end", ""),
        },
    )


@login_required
def storefront_detail(request, owner_pk):
    owner = get_object_or_404(User, pk=owner_pk, role=User.Role.OWNER)
    if (
        owner.verification_status != User.Verification.APPROVED
        and request.user != owner
        and not request.user.is_admin_role
    ):
        raise Http404
    storefront = getattr(owner, "storefront", None)
    items = owner.rental_items.filter(is_active=True).select_related("category")
    return render(
        request,
        "rentals/storefront_detail.html",
        {"owner_user": owner, "storefront": storefront, "items": items},
    )


@role_required(User.Role.OWNER)
def storefront_edit(request):
    storefront = Storefront.objects.filter(owner=request.user).first()
    initial = {}
    if not storefront and request.user.business_name:
        initial["name"] = request.user.business_name
        initial["contact_phone"] = request.user.phone
    form = StorefrontForm(
        request.POST or None,
        request.FILES or None,
        instance=storefront,
        initial=initial,
    )
    if request.method == "POST":
        if form.is_valid():
            sf = form.save(commit=False)
            sf.owner = request.user
            sf.save()
            request.user.rental_items.filter(storefront__isnull=True).update(storefront=sf)
            messages.success(request, "Storefront saved successfully.")
            return redirect("storefront_detail", owner_pk=request.user.pk)
        messages.error(request, "Please fix the errors below.")
    return render(request, "rentals/storefront_form.html", {"form": form, "storefront": storefront})


@role_required(User.Role.OWNER)
def my_items(request):
    items = request.user.rental_items.select_related("category").all()
    return render(request, "rentals/my_items.html", {"items": items})


@role_required(User.Role.OWNER)
def item_create(request):
    if not _require_approved_owner(request):
        return redirect("dashboard_owner")
    storefront = getattr(request.user, "storefront", None)
    initial = {"location": storefront.location} if storefront else {}
    form = RentalItemForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST":
        if form.is_valid():
            item = form.save(commit=False)
            item.owner = request.user
            item.storefront = storefront
            item.save()
            messages.success(request, f'"{item.title}" has been added to your listings.')
            return redirect("my_items")
        messages.error(request, "Please fix the errors below.")
    return render(request, "rentals/item_form.html", {"form": form, "is_edit": False})


@role_required(User.Role.OWNER)
def item_edit(request, pk):
    item = get_object_or_404(RentalItem, pk=pk, owner=request.user)
    form = RentalItemForm(request.POST or None, request.FILES or None, instance=item)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, f'"{item.title}" updated successfully.')
            return redirect("my_items")
        messages.error(request, "Please fix the errors below.")
    return render(request, "rentals/item_form.html", {"form": form, "item": item, "is_edit": True})


@role_required(User.Role.OWNER)
def item_delete(request, pk):
    item = get_object_or_404(RentalItem, pk=pk, owner=request.user)
    has_active_bookings = item.bookings.filter(
        status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED]
    ).exists()
    if has_active_bookings:
        messages.error(
            request,
            f'Cannot delete "{item.title}" while it has pending or confirmed bookings.',
        )
        return redirect("my_items")
    if request.method == "POST":
        title = item.title
        item.delete()
        messages.success(request, f'"{title}" has been deleted.')
        return redirect("my_items")
    return render(request, "rentals/item_confirm_delete.html", {"item": item})


@role_required(User.Role.CUSTOMER)
def booking_create(request, item_pk):
    item = get_object_or_404(
        RentalItem.objects.select_related("category", "owner", "storefront"),
        pk=item_pk,
        is_active=True,
        owner__verification_status=User.Verification.APPROVED,
    )
    if request.method != "POST":
        return redirect("item_detail", pk=item.pk)

    form = BookingForm(request.POST, item=item)
    if form.is_valid():
        with transaction.atomic():
            booking = form.save(commit=False)
            booking.item = item
            booking.customer = request.user
            booking.total_price = booking.compute_total_price()
            booking.save()
        messages.success(
            request,
            f"Reservation submitted for {item.title}! Total: ₱{booking.total_price:,.2f} ({booking.rental_days} day(s)).",
        )
        return redirect("booking_detail", pk=booking.pk)

    messages.error(request, "Could not complete reservation. Please fix the errors below.")
    return render(
        request,
        "rentals/item_detail.html",
        {
            "item": item,
            "booking_form": form,
            "upcoming_bookings": item.upcoming_bookings(),
            "availability_result": None,
            "check_start": "",
            "check_end": "",
        },
    )


@role_required(User.Role.CUSTOMER)
def my_bookings(request):
    status_filter = (request.GET.get("status") or "").strip()
    bookings = request.user.bookings.select_related("item", "item__owner", "item__storefront")
    if status_filter:
        bookings = bookings.filter(status=status_filter)
    return render(
        request,
        "rentals/my_bookings.html",
        {
            "bookings": bookings,
            "status_filter": status_filter,
            "status_choices": Booking.Status.choices,
        },
    )


@login_required
def booking_detail(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related("item", "item__owner", "item__storefront", "customer"),
        pk=pk,
    )
    allowed = (
        request.user == booking.customer
        or request.user == booking.item.owner
        or request.user.is_admin_role
    )
    if not allowed:
        raise PermissionDenied
    return render(request, "rentals/booking_detail.html", {"booking": booking})


@role_required(User.Role.CUSTOMER)
def booking_edit(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    if booking.status != Booking.Status.PENDING:
        messages.error(request, "Only pending reservations can be edited.")
        return redirect("booking_detail", pk=booking.pk)

    form = BookingForm(request.POST or None, instance=booking, item=booking.item)
    if request.method == "POST":
        if form.is_valid():
            updated = form.save(commit=False)
            updated.total_price = updated.compute_total_price()
            updated.save()
            messages.success(request, f"Reservation #{booking.pk} updated. New total: ₱{updated.total_price:,.2f}.")
            return redirect("booking_detail", pk=booking.pk)
        messages.error(request, "Please fix the errors below.")
    return render(request, "rentals/booking_form.html", {"form": form, "booking": booking})


@role_required(User.Role.CUSTOMER)
def booking_delete(request, pk):
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    if booking.status != Booking.Status.PENDING:
        messages.error(request, "Only pending reservations can be cancelled.")
        return redirect("booking_detail", pk=booking.pk)
    if request.method == "POST":
        booking_id = booking.pk
        booking.delete()
        messages.success(request, f"Reservation #{booking_id} has been cancelled and removed.")
        return redirect("my_bookings")
    return render(request, "rentals/booking_confirm_delete.html", {"booking": booking})


@role_required(User.Role.OWNER)
def owner_bookings(request):
    status_filter = (request.GET.get("status") or "").strip()
    bookings = Booking.objects.filter(item__owner=request.user).select_related("item", "customer")
    if status_filter:
        bookings = bookings.filter(status=status_filter)
    return render(
        request,
        "rentals/owner_bookings.html",
        {
            "bookings": bookings,
            "status_filter": status_filter,
            "status_choices": Booking.Status.choices,
        },
    )


@role_required(User.Role.OWNER)
@require_POST
def booking_update_status(request, pk, action):
    booking = get_object_or_404(Booking, pk=pk, item__owner=request.user)
    transitions = {
        "confirm": (Booking.Status.PENDING, Booking.Status.CONFIRMED, "Reservation confirmed."),
        "reject": (Booking.Status.PENDING, Booking.Status.REJECTED, "Reservation rejected."),
        "complete": (Booking.Status.CONFIRMED, Booking.Status.COMPLETED, "Reservation marked as completed."),
        "cancel": (Booking.Status.CONFIRMED, Booking.Status.CANCELLED, "Reservation cancelled."),
    }
    if action not in transitions:
        raise Http404
    expected_from, target_status, msg = transitions[action]
    if booking.status != expected_from:
        messages.error(request, f"Cannot {action} a reservation that is {booking.get_status_display()}.")
        return redirect("owner_bookings")
    booking.status = target_status
    booking.save(update_fields=["status", "updated_at"])
    messages.success(request, msg)
    next_url = request.POST.get("next") or "owner_bookings"
    if next_url == "detail":
        return redirect("booking_detail", pk=booking.pk)
    return redirect("owner_bookings")
