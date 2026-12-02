from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .decorators import role_required
from .forms import LoginForm, ProfileForm, RegistrationForm
from .models import User
from rentals.models import Booking, RentalItem

ROLE_DASHBOARD = {
    User.Role.ADMIN: "dashboard_admin",
    User.Role.OWNER: "dashboard_owner",
    User.Role.CUSTOMER: "dashboard_customer",
}


def forbidden(request, exception=None):
    return render(request, "403.html", status=403)


def not_found(request, exception=None):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
            if user.is_owner:
                messages.success(request, "Account created! Your business documents are pending admin review. You can log in now.")
            else:
                messages.success(request, "Account created successfully! Please log in.")
            return redirect("login")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/register.html", {"form": form})


class RoleLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f"Welcome back, {form.get_user().display_name}!")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Invalid username/email or password.")
        return super().form_invalid(form)


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("login")


@login_required
def dashboard(request):
    return redirect(ROLE_DASHBOARD.get(request.user.role, "profile"))


@role_required(User.Role.ADMIN)
def dashboard_admin(request):
    owners = User.objects.filter(role=User.Role.OWNER)
    ctx = {
        "pending": owners.filter(verification_status=User.Verification.PENDING).order_by("date_joined"),
        "count_owners": owners.count(),
        "count_customers": User.objects.filter(role=User.Role.CUSTOMER).count(),
        "count_pending": owners.filter(verification_status=User.Verification.PENDING).count(),
        "count_items": RentalItem.objects.filter(is_active=True).count(),
        "count_bookings": Booking.objects.count(),
        "recent_users": User.objects.exclude(role=User.Role.ADMIN).order_by("-date_joined")[:10],
        "recent_bookings": Booking.objects.select_related("item", "customer", "item__owner")[:10],
    }
    return render(request, "accounts/dashboard_admin.html", ctx)


@role_required(User.Role.OWNER)
def dashboard_owner(request):
    my_bookings_qs = Booking.objects.filter(item__owner=request.user)
    ctx = {
        "count_items": request.user.rental_items.count(),
        "count_pending_bookings": my_bookings_qs.filter(status=Booking.Status.PENDING).count(),
        "count_confirmed_bookings": my_bookings_qs.filter(status=Booking.Status.CONFIRMED).count(),
        "recent_bookings": my_bookings_qs.select_related("item", "customer")[:5],
    }
    return render(request, "accounts/dashboard_owner.html", ctx)


@role_required(User.Role.CUSTOMER)
def dashboard_customer(request):
    my_bookings_qs = request.user.bookings.select_related("item", "item__owner")
    ctx = {
        "count_bookings": my_bookings_qs.count(),
        "count_active_bookings": my_bookings_qs.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED]
        ).count(),
        "recent_bookings": my_bookings_qs[:5],
    }
    return render(request, "accounts/dashboard_customer.html", ctx)


@role_required(User.Role.ADMIN)
@require_POST
def verify_owner(request, pk, action):
    if action not in {"approve", "reject"}:
        raise Http404
    with transaction.atomic():
        owner = get_object_or_404(User.objects.select_for_update(), pk=pk, role=User.Role.OWNER)
        if action == "approve":
            owner.verification_status = User.Verification.APPROVED
            messages.success(request, f"{owner.business_name or owner.username} approved.")
        else:
            owner.verification_status = User.Verification.REJECTED
            messages.success(request, f"{owner.business_name or owner.username} rejected.")
        owner.save(update_fields=["verification_status"])
    return redirect("dashboard_admin")


@role_required(User.Role.ADMIN)
def verification_document(request, pk, kind):
    owner = get_object_or_404(User, pk=pk, role=User.Role.OWNER)
    f = {"id": owner.valid_id, "proof": owner.proof_of_ownership}.get(kind)
    if not f:
        raise Http404
    try:
        handle = f.open("rb")
    except (FileNotFoundError, OSError) as exc:
        raise Http404("Verification document not found.") from exc
    return FileResponse(handle, filename=f.name.rsplit("/", 1)[-1])


@login_required
def profile(request):
    return render(request, "accounts/profile.html", {"profile_user": request.user})


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_required
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    for f in form.fields.values():
        f.widget.attrs["class"] = "input"
    if request.method == "POST":
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Password changed successfully.")
            return redirect("profile")
        messages.error(request, "Please fix the errors below.")
    return render(request, "accounts/password_change.html", {"form": form})
