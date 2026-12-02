from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import ProtectedError, Q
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


def _validated_status_filter(request):
    raw = (request.GET.get("status") or "").strip()
    if raw and raw not in Booking.Status.values:
        messages.warning(request, "Invalid status filter ignored.")
        return ""
    return raw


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

    raw_start = (request.GET.get("check_start") or "").strip()
    raw_end = (request.GET.get("check_end") or "").strip()
    availability_result = None
    if raw_start or raw_end:
        check_start = _parse_iso_date(raw_start)
        check_end = _parse_iso_date(raw_end)
        if not raw_start or not raw_end:
            availability_result = {"error": "Please select both start and end dates."}
        elif not check_start or not check_end:
            availability_result = {"error": "Invalid date format. Please use YYYY-MM-DD."}
        elif check_start < timezone.localdate():
            availability_result = {"error": "Start date cannot be in the past."}
        elif check_end < check_start:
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
            "check_start": raw_start,
            "check_end": raw_end,
        },
    )


@login_required
def storefront_detail(request, owner_pk):
    owner = get_object_or_404(
        User.objects.select_related("storefront"),
        pk=owner_pk,
        role=User.Role.OWNER,
    )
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
            with transaction.atomic():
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
    items = request.user.rental_items.select_related("category", "storefront").all()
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
            with transaction.atomic():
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
    if not _require_approved_owner(request):
        return redirect("dashboard_owner")
    item = get_object_or_404(RentalItem, pk=pk, owner=request.user)
    form = RentalItemForm(request.POST or None, request.FILES or None, instance=item)
    if request.method == "POST":
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, f'"{item.title}" updated successfully.')
            return redirect("my_items")
        messages.error(request, "Please fix the errors below.")
    return render(request, "rentals/item_form.html", {"form": form, "item": item, "is_edit": True})


@role_required(User.Role.OWNER)
def item_delete(request, pk):
    item = get_object_or_404(RentalItem, pk=pk, owner=request.user)
    if item.bookings.filter(status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED]).exists():
        messages.error(
            request,
            f'Cannot delete "{item.title}" while it has pending or confirmed bookings.',
        )
        return redirect("my_items")
    if item.bookings.exists():
        messages.error(
            request,
            f'Cannot delete "{item.title}" because it has past booking records. Mark it as inactive instead.',
        )
        return redirect("my_items")
    if request.method == "POST":
        title = item.title
        try:
            with transaction.atomic():
                item.delete()
        except ProtectedError:
            messages.error(
                request,
                f'Cannot delete "{title}" because existing bookings reference it.',
            )
            return redirect("my_items")
        messages.success(request, f'"{title}" has been deleted.')
        return redirect("my_items")
    return render(request, "rentals/item_confirm_delete.html", {"item": item})


@role_required(User.Role.CUSTOMER)
@require_POST
def booking_create(request, item_pk):
    item = get_object_or_404(
        RentalItem.objects.select_related("category", "owner", "storefront"),
        pk=item_pk,
        is_active=True,
        owner__verification_status=User.Verification.APPROVED,
    )
    form = BookingForm(request.POST, item=item)
    if form.is_valid():
        with transaction.atomic():
            locked_item = RentalItem.objects.select_for_update().select_related("owner").get(pk=item.pk)
            if not locked_item.is_active or locked_item.owner.verification_status != User.Verification.APPROVED:
                messages.error(request, "This rental item is no longer available for booking.")
                return redirect("browse_items")
            available = locked_item.available_quantity_for_range(
                form.cleaned_data["start_date"],
                form.cleaned_data["end_date"],
            )
            if form.cleaned_data["quantity"] > available:
                form.add_error(
                    None,
                    f"Only {available} unit(s) available from {form.cleaned_data['start_date']} "
                    f"to {form.cleaned_data['end_date']}. Please choose different dates or fewer units.",
                )
            else:
                booking = form.save(commit=False)
                booking.item = locked_item
                booking.customer = request.user
                booking.total_price = booking.compute_total_price()
                booking.save()
                messages.success(
                    request,
                    f"Reservation submitted for {locked_item.title}! Total: ₱{booking.total_price:,.2f} ({booking.rental_days} day(s)).",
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
    status_filter = _validated_status_filter(request)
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
    booking = get_object_or_404(
        Booking.objects.select_related("item", "item__owner"),
        pk=pk,
        customer=request.user,
    )
    if booking.status != Booking.Status.PENDING:
        messages.error(request, "Only pending reservations can be edited.")
        return redirect("booking_detail", pk=booking.pk)
    if not booking.item.is_active or booking.item.owner.verification_status != User.Verification.APPROVED:
        messages.error(request, "This listing is no longer active and cannot be modified.")
        return redirect("booking_detail", pk=booking.pk)

    form = BookingForm(request.POST or None, instance=booking, item=booking.item)
    if request.method == "POST":
        if form.is_valid():
            with transaction.atomic():
                locked_item = RentalItem.objects.select_for_update().get(pk=booking.item_id)
                locked_booking = Booking.objects.select_for_update().get(pk=booking.pk, customer=request.user)
                if locked_booking.status != Booking.Status.PENDING:
                    messages.error(request, "Only pending reservations can be edited.")
                    return redirect("booking_detail", pk=booking.pk)
                available = locked_item.available_quantity_for_range(
                    form.cleaned_data["start_date"],
                    form.cleaned_data["end_date"],
                    exclude_booking_pk=locked_booking.pk,
                )
                if form.cleaned_data["quantity"] > available:
                    form.add_error(
                        None,
                        f"Only {available} unit(s) available from {form.cleaned_data['start_date']} "
                        f"to {form.cleaned_data['end_date']}. Please choose different dates or fewer units.",
                    )
                else:
                    updated = form.save(commit=False)
                    updated.total_price = updated.compute_total_price()
                    updated.save()
                    messages.success(
                        request,
                        f"Reservation #{booking.pk} updated. New total: ₱{updated.total_price:,.2f}.",
                    )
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
        with transaction.atomic():
            locked = Booking.objects.select_for_update().get(pk=booking.pk, customer=request.user)
            if locked.status != Booking.Status.PENDING:
                messages.error(request, "Only pending reservations can be cancelled.")
                return redirect("booking_detail", pk=booking.pk)
            booking_id = locked.pk
            locked.delete()
        messages.success(request, f"Reservation #{booking_id} has been cancelled and removed.")
        return redirect("my_bookings")
    return render(request, "rentals/booking_confirm_delete.html", {"booking": booking})


@role_required(User.Role.OWNER)
def owner_bookings(request):
    status_filter = _validated_status_filter(request)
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
    transitions = {
        "confirm": (Booking.Status.PENDING, Booking.Status.CONFIRMED, "Reservation confirmed."),
        "reject": (Booking.Status.PENDING, Booking.Status.REJECTED, "Reservation rejected."),
        "complete": (Booking.Status.CONFIRMED, Booking.Status.COMPLETED, "Reservation marked as completed."),
        "cancel": (Booking.Status.CONFIRMED, Booking.Status.CANCELLED, "Reservation cancelled."),
    }
    if action not in transitions:
        raise Http404
    expected_from, target_status, msg = transitions[action]

    with transaction.atomic():
        booking = get_object_or_404(
            Booking.objects.select_for_update().select_related("item"),
            pk=pk,
            item__owner=request.user,
        )
        if booking.status != expected_from:
            messages.error(request, f"Cannot {action} a reservation that is {booking.get_status_display()}.")
            return redirect("owner_bookings")
        if action == "confirm":
            item = RentalItem.objects.select_for_update().get(pk=booking.item_id)
            available = item.available_quantity_for_range(
                booking.start_date,
                booking.end_date,
                exclude_booking_pk=booking.pk,
            )
            if booking.quantity > available:
                messages.error(
                    request,
                    f"Cannot confirm reservation #{booking.pk}: only {available} unit(s) available for those dates.",
                )
                return redirect("owner_bookings")
        booking.status = target_status
        booking.save(update_fields=["status", "updated_at"])

    messages.success(request, msg)
    next_url = request.POST.get("next") or "owner_bookings"
    if next_url == "detail":
        return redirect("booking_detail", pk=booking.pk)
    return redirect("owner_bookings")
