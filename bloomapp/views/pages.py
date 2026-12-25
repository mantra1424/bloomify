"""Home page, static pages, contact form, newsletter and health check."""

import json
from functools import cache
from pathlib import Path

from django.core.validators import validate_email
from django.db import connection
from django.db.models import Avg, Count
from django.forms import ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe

from bloomapp.forms import ContactForm
from bloomapp.models import Category, NewsletterSubscriber, Product, Wishlist
from bloomapp.services import cache as catalog_cache
from bloomapp.services import pricing


def home(request):
    sections = catalog_cache.cached('home', _home_sections)
    return render(
        request,
        'bloomapp/index.html',
        {
            **sections,
            'wishlist_ids': _wishlist_ids(request.user),
            'hero_image': 'bloomapp/demo/products/pink-garden-delight.jpg',
            'hero_image_small': 'bloomapp/demo/hero-480.jpg',  # same photo, 480px, for phones
        },
    )


def _home_sections():
    """The home page's catalog data: the same for every visitor, so it is cached."""
    available = Product.objects.filter(status='available').select_related('category')

    # Each occasion tile shows a photo: its featured product's, else its newest product's.
    tile_image = {}
    for product in available.order_by('-is_featured', '-created_at'):
        tile_image.setdefault(product.category_id, product.get_image)
    occasions = [
        {'category': cat, 'image': tile_image.get(cat.id)}
        for cat in Category.objects.filter(status='available').order_by('name')
        if cat.id in tile_image
    ]

    # Bestsellers: most ordered, then featured, then newest.
    bestsellers = list(
        available.annotate(
            order_count=Count('orderitem', distinct=True),
            review_count=Count('reviews', distinct=True),
            rating_avg=Avg('reviews__rating'),
        ).order_by('-order_count', '-is_featured', '-created_at')[:4]
    )
    return {'occasions': occasions, 'bestsellers': bestsellers}


def _wishlist_ids(user):
    if not user.is_authenticated:
        return set()
    return set(Wishlist.objects.filter(user=user).values_list('product_id', flat=True))


CONTACT_TOPICS = ['An order', 'Custom bouquet', 'Delivery', 'Returns and refunds', 'Something else']


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect(f'{reverse("contact")}?sent=1')  # a refresh won't send it twice
    else:
        form = ContactForm()
    context = {'form': form, 'topics': CONTACT_TOPICS, 'sent': request.GET.get('sent') == '1'}
    return render(request, 'bloomapp/contact.html', context)


def faq_view(request):
    """FAQ answers use the live delivery and pricing settings, so they never go out of date."""
    return render(
        request,
        'bloomapp/faq.html',
        {
            'cities': list(pricing.DELIVERY_CITIES.values()),
            'time_charges': pricing.TIME_CHARGES,
            'discount_above': pricing.DELIVERY_DISCOUNT_ABOVE,
            'discount': pricing.DELIVERY_DISCOUNT,
            'card_price': pricing.BOUQUET_MESSAGE_CARD_PRICE,
        },
    )


def returns_view(request):
    return render(request, 'bloomapp/returns.html')


@cache
def _photo_credits():
    path = Path(__file__).resolve().parent.parent / 'data' / 'photo_credits.json'
    return json.loads(path.read_text(encoding='utf-8'))


def photo_credits_view(request):
    """Attribution for the free-licensed demo product photos (required by CC BY licences)."""
    return render(request, 'bloomapp/photo_credits.html', {'credits': _photo_credits()})


@require_POST
def newsletter_subscribe(request):
    email = request.POST.get('email', '').strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({'ok': False, 'message': 'Invalid email address.'}, status=400)
    _, created = NewsletterSubscriber.objects.get_or_create(email=email)
    if created:
        return JsonResponse({'ok': True, 'message': 'You’re subscribed. Thank you.'})
    return JsonResponse({'ok': True, 'message': "You're already subscribed!"})


@require_safe  # uptime monitors send HEAD requests
def livez(request):
    """Render's health check: the app is running. Never touches the database (see render.yaml)."""
    return JsonResponse({'status': 'ok'})


def healthz(request):
    """Used by Render/Docker to check the app and database are up, and which cache is in use."""
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except Exception:
        return JsonResponse({'status': 'error', 'database': 'unreachable'}, status=503)
    # A cache outage only makes pages slower, so it is reported but doesn't fail the check.
    return JsonResponse({'status': 'ok', 'cache': catalog_cache.cache_status()})
