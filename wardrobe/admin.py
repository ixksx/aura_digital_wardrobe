from django.contrib import admin
from .models import ClothingItem, WearLog, UserProfile


@admin.register(ClothingItem)
class ClothingItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'brand', 'category', 'color', 'price', 'user', 'created_at')
    list_filter = ('category', 'created_at')
    search_fields = ('title', 'brand', 'color', 'user__username')


@admin.register(WearLog)
class WearLogAdmin(admin.ModelAdmin):
    list_display = ('item', 'user', 'worn_at')
    list_filter = ('worn_at',)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user',)