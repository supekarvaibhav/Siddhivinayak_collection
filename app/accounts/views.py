from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from .forms import SignupForm, LoginForm, ProfileForm, AddressForm
from .models import Address, Wishlist


from django_ratelimit.decorators import ratelimit

@ratelimit(key='ip', rate='5/h', method='POST', block=True)
def signup_view(request):
    """Register a new customer account."""
    if request.user.is_authenticated:
        return redirect('catalog:home')

    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend='accounts.backends.EmailBackend')
            messages.success(request, _('Welcome! Your account has been created.'))
            return redirect('catalog:home')
    else:
        form = SignupForm()
    return render(request, 'accounts/signup.html', {'form': form})


@ratelimit(key='ip', rate='10/m', method='POST', block=True)
def login_view(request):
    """Log in an existing user."""
    if request.user.is_authenticated:
        return redirect('catalog:home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, _('Welcome back!'))
            # Redirect to 'next' param safely
            next_url = request.GET.get('next', '')
            from django.utils.http import url_has_allowed_host_and_scheme
            if next_url and url_has_allowed_host_and_scheme(url=next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            
            # Auto-route admins to the admin dashboard
            if user.is_staff or user.is_superuser:
                return redirect('admin:index')
                
            return redirect('catalog:home')
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {'form': form})


@require_POST
def logout_view(request):
    """Log out the current user."""
    logout(request)
    messages.info(request, _('You have been logged out.'))
    return redirect('catalog:home')


@login_required
def profile_view(request):
    """View and edit profile."""
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, _('Profile updated successfully.'))
            return redirect('accounts:profile')
    else:
        form = ProfileForm(instance=request.user)

    addresses = request.user.addresses.all()
    return render(request, 'accounts/profile.html', {
        'form': form,
        'addresses': addresses,
    })


@login_required
def address_add(request):
    """Add a new shipping address."""
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, _('Address added successfully.'))
            return redirect('accounts:profile')
    else:
        form = AddressForm()
    return render(request, 'accounts/address_form.html', {'form': form, 'title': _('Add Address')})


@login_required
def address_edit(request, pk):
    """Edit an existing address."""
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, _('Address updated.'))
            return redirect('accounts:profile')
    else:
        form = AddressForm(instance=address)
    return render(request, 'accounts/address_form.html', {'form': form, 'title': _('Edit Address')})


@login_required
def address_delete(request, pk):
    """Delete an address."""
    address = get_object_or_404(Address, pk=pk, user=request.user)
    if request.method == 'POST':
        address.delete()
        messages.success(request, _('Address deleted.'))
    return redirect('accounts:profile')


@login_required
def wishlist_view(request):
    """Display the user's wishlist."""
    items = Wishlist.objects.filter(
        user=request.user
    ).select_related(
        'product__category'
    ).prefetch_related(
        'product__images',
        'product__variants',
    )
    return render(request, 'accounts/wishlist.html', {'products': [item.product for item in items]})


def _safe_next_path(request, fallback_url):
    """Extract a safe local path+query from HX-Current-URL or HTTP_REFERER."""
    from urllib.parse import urlparse
    from django.utils.http import url_has_allowed_host_and_scheme

    candidate = request.headers.get('HX-Current-URL') or request.META.get('HTTP_REFERER') or ''
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate, allowed_hosts={request.get_host()}
    ):
        parsed = urlparse(candidate)
        path = parsed.path or '/'
        if parsed.query:
            path = f'{path}?{parsed.query}'
        return path
    return fallback_url


@require_POST
def wishlist_toggle(request, product_id):
    """Add or remove a product from the wishlist. Returns HTMX-compatible icon HTML."""
    from urllib.parse import urlencode
    from django.http import HttpResponse, JsonResponse
    from django.urls import reverse
    from catalog.models import Product

    if not request.user.is_authenticated:
        next_path = _safe_next_path(request, reverse('catalog:home'))
        login_url = f"{reverse('accounts:login')}?{urlencode({'next': next_path})}"
        if request.headers.get('HX-Request'):
            response = HttpResponse(status=200)
            response['HX-Redirect'] = login_url
            return response
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(
                {'error': str(_('Please log in to manage your wishlist.')), 'login_url': login_url},
                status=401,
            )
        return redirect(login_url)

    product = get_object_or_404(Product, pk=product_id, is_active=True)

    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user, product=product
    )
    if not created:
        wishlist_item.delete()
        added = False
    else:
        added = True

    # For HTMX requests, swap only the heart icon inside the existing button
    if request.headers.get('HX-Request'):
        if request.POST.get('style') == 'card':
            icon_class = 'bi-heart-fill text-brand text-sm' if added else 'bi-heart text-[#3D2B33]/60 text-sm'
            return HttpResponse(
                f'<i class="bi {icon_class}" :class="{{ \'text-white\': wishlistHover }}"></i>'
            )
        icon_class = 'bi-heart-fill text-brand' if added else 'bi-heart text-[#3D2B33]/40 hover:text-brand'
        return HttpResponse(f'<i class="bi {icon_class}"></i>')

    # For legacy JSON (XHR) requests
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'added': added, 'product_id': product_id})

    messages.info(request, _('Removed from wishlist.') if not added else _('Added to wishlist!'))
    return redirect(request.META.get('HTTP_REFERER', 'catalog:home'))

