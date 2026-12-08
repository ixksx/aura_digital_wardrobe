import os
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth import login, authenticate
from django.views.decorators.http import require_POST
from django.db.models import Q, Count
from .models import ClothingItem, WearLog, UserProfile
from .forms import ClothingItemForm, RegisterForm, ProfileForm
from django.http import JsonResponse

PAYBACK_THRESHOLD = Decimal('100.00')


def _round_money(value):
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _enrich_item_metrics(item):
    wear_count = getattr(item, 'wear_count', None)
    if wear_count is None:
        wear_count = item.wear_logs.count()

    cost_per_wear = None
    wear_status = 'none'

    if item.price is not None and wear_count > 0:
        raw_cpw = Decimal(item.price) / Decimal(wear_count)
        cost_per_wear = _round_money(raw_cpw)
        wear_status = 'good' if cost_per_wear <= PAYBACK_THRESHOLD else 'expensive'

    item.wear_count_display = wear_count
    item.cost_per_wear = cost_per_wear
    item.wear_status = wear_status
    return item


class ValidatedLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Имя пользователя'
        self.fields['password'].label = 'Пароль'
        for field in self.fields.values():
            field.required = False

    def confirm_login_allowed(self, user):
        return None

    def clean(self):
        username = (self.data.get('username') or '').strip()
        password = self.data.get('password') or ''
        self.cleaned_data['username'] = username
        self.cleaned_data['password'] = password

        has_errors = False
        if not username:
            self.add_error('username', 'Это поле обязательно для заполнения.')
            has_errors = True
        if not password:
            self.add_error('password', 'Это поле обязательно для заполнения.')
            has_errors = True

        if has_errors:
            return self.cleaned_data

        user_obj = User.objects.filter(username=username).first()
        if user_obj is None:
            self.add_error('username', 'Пользователь с таким именем не существует.')
            return self.cleaned_data

        authenticated_user = authenticate(self.request, username=username, password=password)
        if authenticated_user is None:
            self.add_error('password', 'Пароль не соответствует имени пользователя.')
            return self.cleaned_data

        UserProfile.objects.get_or_create(user=authenticated_user)
        self.user_cache = authenticated_user
        return self.cleaned_data


def register_view(request):
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('index')
    else:
        form = RegisterForm()
    return render(request, 'wardrobe/register.html', {'form': form})


def index(request):
    valid_categories = [
        (code, label) for code, label in ClothingItem.CATEGORY_CHOICES if code
    ]

    if not request.user.is_authenticated:
        return render(request, 'wardrobe/index.html', {
            'categories': valid_categories,
            'items': [],
        })

    items_qs = ClothingItem.objects.filter(user=request.user).annotate(
        wear_count=Count('wear_logs')
    )

    category = request.GET.get('category', '').strip()
    if category in dict(valid_categories):
        items_qs = items_qs.filter(category=category)
    else:
        category = ''

    query = request.GET.get('q', '').strip()
    if query:
        items_qs = items_qs.filter(
            Q(title__icontains=query)
            | Q(brand__icontains=query)
            | Q(color__icontains=query)
        )

    sort = request.GET.get('sort', '-created_at').strip()
    allowed_sorts = [
        'title', '-title',
        'brand', '-brand',
        'price', '-price',
        'created_at', '-created_at',
    ]
    if sort not in allowed_sorts:
        sort = '-created_at'
    items_qs = items_qs.order_by(sort)

    paginator = Paginator(items_qs, 15)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    page_items = [_enrich_item_metrics(item) for item in page_obj.object_list]

    context = {
        'items': page_items,
        'page_obj': page_obj,
        'categories': valid_categories,
        'current_category': category,
        'current_query': query,
        'current_sort': sort,
    }
    return render(request, 'wardrobe/index.html', context)


@login_required
def add_item(request):
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.user = request.user
            item.save()
            return redirect('index')
    else:
        form = ClothingItemForm()
    return render(request, 'wardrobe/add_item.html', {'form': form})


@login_required
def edit_item(request, item_id):
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            return redirect('index')
    else:
        form = ClothingItemForm(instance=item)
    return render(request, 'wardrobe/edit_item.html', {'form': form, 'item': item})


@login_required
@require_POST
def wear_item(request, item_id):
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    WearLog.objects.create(user=request.user, item=item)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        enriched = _enrich_item_metrics(item)
        return JsonResponse({
            'ok': True,
            'item_id': item.id,
            'wear_count': enriched.wear_count_display,
            'cost_per_wear': str(enriched.cost_per_wear) if enriched.cost_per_wear is not None else None,
            'wear_status': enriched.wear_status,
        })

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/'
    return redirect(next_url)
@login_required
@require_POST
def unwear_item(request, item_id):
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    last_log = item.wear_logs.order_by('-worn_at', '-id').first()
    if last_log:
        last_log.delete()

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        enriched = _enrich_item_metrics(item)
        return JsonResponse({
            'ok': True,
            'item_id': item.id,
            'wear_count': enriched.wear_count_display,
            'cost_per_wear': str(enriched.cost_per_wear) if enriched.cost_per_wear is not None else None,
            'wear_status': enriched.wear_status,
        })

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/'
    return redirect(next_url)


@login_required
@require_POST
def unwear_item(request, item_id):
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    last_log = item.wear_logs.order_by('-worn_at', '-id').first()
    if last_log:
        last_log.delete()
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/'
    return redirect(next_url)


@login_required
@require_POST
def delete_item(request, item_id):
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    if item.image and os.path.isfile(item.image.path):
        os.remove(item.image.path)
    item.delete()
    return redirect('index')


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile, user=request.user)
        if form.is_valid():
            new_username = form.cleaned_data.get('username')
            new_email = form.cleaned_data.get('email')
            if new_username:
                request.user.username = new_username
            if new_email is not None:
                request.user.email = new_email
            request.user.save()
            if form.cleaned_data.get('avatar'):
                profile.avatar = form.cleaned_data['avatar']
                profile.save()
            return redirect('profile')
    else:
        form = ProfileForm(instance=profile, user=request.user)

    all_items = list(
        ClothingItem.objects.filter(user=request.user).annotate(wear_count=Count('wear_logs'))
    )
    enriched_items = [_enrich_item_metrics(item) for item in all_items]

    total_wardrobe_cost = _round_money(sum(
        (Decimal(item.price) for item in enriched_items if item.price is not None),
        Decimal('0.00')
    ))

    cpw_values = [item.cost_per_wear for item in enriched_items if item.cost_per_wear is not None]
    avg_cost_per_wear = (
        _round_money(sum(cpw_values, Decimal('0.00')) / Decimal(len(cpw_values)))
        if cpw_values else None
    )

    one_day_ago = timezone.now() - timedelta(days=1)
    day_counts_map = dict(
        WearLog.objects.filter(user=request.user, worn_at__gte=one_day_ago)
        .values_list('item_id')
        .annotate(c=Count('id'))
    )

    most_worn_1d = []
    not_worn_1d = []
    for item in enriched_items:
        c_1d = day_counts_map.get(item.id, 0)
        item.worn_1d_count = c_1d
        if c_1d > 0:
            most_worn_1d.append(item)
        else:
            not_worn_1d.append(item)

    most_worn_1d.sort(key=lambda x: (-x.worn_1d_count, x.title or ''))
    not_worn_1d.sort(key=lambda x: (x.title or ''))

    total_items_count = len(enriched_items)
    worn_items_total_count = sum(1 for item in enriched_items if item.wear_count_display > 0)
    active_percent = (
        int(round((worn_items_total_count / total_items_count) * 100))
        if total_items_count > 0 else 0
    )

    chart_palette = [
        '#4C071A',
        '#39393F',
        '#6B6B6B',
        '#8E243D',
        '#9A9A9F',
        '#C4C4C8',
    ]

    category_order = [
        (code, label) for code, label in ClothingItem.CATEGORY_CHOICES if code
    ] + [('uncategorized', 'Без категории')]

    counts_by_cat = {code: 0 for code, _ in category_order}
    for item in enriched_items:
        cat_key = item.category if item.category in counts_by_cat else 'uncategorized'
        counts_by_cat[cat_key] += 1

    circumference = 2 * 3.14159265 * 64
    chart_total = sum(counts_by_cat.values())
    running_offset = 0.0
    category_chart_segments = []

    for idx, (code, label) in enumerate(category_order):
        count = counts_by_cat[code]
        seg_len = (count / chart_total) * circumference if chart_total > 0 else 0.0
        color = chart_palette[idx % len(chart_palette)]
        category_chart_segments.append({
            'code': code,
            'label': label,
            'count': count,
            'color': color,
            'dash_len': round(seg_len, 2),
            'dash_offset': round(-running_offset, 2),
        })
        running_offset += seg_len

    if chart_total == 0:
        dominant_msg = 'В гардеробе пока нет вещей'
    else:
        max_count = max(counts_by_cat.values())
        leaders = [
            label.lower()
            for code, label in category_order
            if counts_by_cat[code] == max_count
        ]
        if len(leaders) == 1:
            dominant_msg = f'Больше всего вещей в категории: {leaders[0]} ({max_count} шт.)'
        else:
            dominant_msg = f'Больше всего вещей в категориях: {", ".join(leaders)} (по {max_count} шт.)'

    context = {
        'profile': profile,
        'form': form,
        'items_with_metrics': enriched_items,
        'total_wardrobe_cost': total_wardrobe_cost,
        'avg_cost_per_wear': avg_cost_per_wear,
        'active_percent': active_percent,
        'worn_items_total_count': worn_items_total_count,
        'total_items_count': total_items_count,
        'most_worn_1d': most_worn_1d,
        'not_worn_1d': not_worn_1d,
        'dominant_msg': dominant_msg,
        'circumference': round(circumference, 2),
        'category_chart_segments': category_chart_segments,
    }
    return render(request, 'wardrobe/profile.html', context)