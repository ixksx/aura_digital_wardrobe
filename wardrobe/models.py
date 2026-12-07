from django.conf import settings
from django.db import models
from django.contrib.auth.models import User


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField('Аватар', upload_to='avatars/%Y/%m/', blank=True, null=True)
    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'

    def __str__(self):
        return f"Профиль {self.user.username}"


class ClothingItem(models.Model):
    CATEGORY_CHOICES = [
        ('', 'Выберите категорию'),
        ('accessories', 'Аксессуары'),
        ('outerwear', 'Верхняя одежда'),
        ('top', 'Верх'),
        ('bottom', 'Низ'),
        ('shoes', 'Обувь'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='clothes')
    title = models.CharField('Название', max_length=100, blank=True)
    brand = models.CharField('Бренд', max_length=100, blank=True)
    category = models.CharField('Категория', max_length=20, choices=CATEGORY_CHOICES, blank=True)
    color = models.CharField('Цвет', max_length=50, blank=True)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2, blank=True, null=True)
    image = models.ImageField('Фотография', upload_to='clothes/%Y/%m/', blank=True, null=True)
    created_at = models.DateTimeField('Дата добавления', auto_now_add=True)

    class Meta:
        verbose_name = 'Вещь'
        verbose_name_plural = 'Вещи'
        ordering = ['-created_at']

    def __str__(self):
        return self.title or 'Без названия'


class WearLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wear_logs')
    item = models.ForeignKey(ClothingItem, on_delete=models.CASCADE, related_name='wear_logs')
    worn_at = models.DateTimeField('Дата носки', auto_now_add=True)

    class Meta:
        verbose_name = 'Отметка надевания'
        verbose_name_plural = 'Отметки надевания'
        ordering = ['-worn_at']

    def __str__(self):
        return f'{self.item} — {self.worn_at:%d.%m.%Y %H:%M}'