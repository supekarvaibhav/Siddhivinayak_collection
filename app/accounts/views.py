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


@login_required
@require_POST
def wishlist_toggle(request, product_id):
    """Add or remove a product from the wishlist. Returns HTMX-compatible HTML button."""
    from catalog.models import Product
    from django.template.loader import render_to_string
    from django.http import HttpResponse

    product = get_object_or_404(Product, pk=product_id, is_active=True)

    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user, product=product
    )
    if not created:
        wishlist_item.delete()
        added = False
    else:
        added = True

    # For HTMX requests, return the swapped wishlist button HTML
    if request.headers.get('HX-Request'):
        icon = 'bi-heart-fill' if added else 'bi-heart'
        text_color = 'text-brand' if added else ''
        html = f'''<button class="absolute top-3 right-3 btn btn-circle btn-sm bg-base-100/80 hover:bg-brand hover:text-white hover:border-brand shadow-sm backdrop-blur border-none z-10 transition-colors"
                hx-post="{request.build_absolute_uri()}"
                hx-swap="outerHTML"
                hx-target="this">
            <i class="bi {icon} {text_color}"></i>
        </button>'''
        return HttpResponse(html)

    # For legacy JSON (XHR) requests
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from django.http import JsonResponse
        return JsonResponse({'added': added, 'product_id': product_id})

    messages.info(request, _('Removed from wishlist.') if not added else _('Added to wishlist!'))
    return redirect(request.META.get('HTTP_REFERER', 'catalog:home'))

