from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.models import User

from .forms import RentalItemForm, StorefrontForm
from .models import Category, RentalItem, Storefront


def _require_approved_owner(request):
    if request.user.verification_status != User.Verification.APPROVED:
        messages.error(
            request,
            "Your business must be verified and approved by an admin before you can manage listings.",
        )
        return False
    return True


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

    return render(request, "rentals/item_detail.html", {"item": item})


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
            # Link any existing unlinked items to this storefront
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
    if request.method == "POST":
        title = item.title
        item.delete()
        messages.success(request, f'"{title}" has been deleted.')
        return redirect("my_items")
    return render(request, "rentals/item_confirm_delete.html", {"item": item})
