import re
from django import forms
from django.contrib.auth.models import User
from .models import ClothingItem, UserProfile
from django import forms
from .models import ClothingItem

USERNAME_RE = re.compile(r'^[A-Za-z0-9]{3,200}$')
EMAIL_RE = re.compile(r'^[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
PASSWORD_RE = re.compile(r'^[A-Za-z0-9!@#$%^&*()_+\-=\[\]{};:\'",.<>/?\\|`~]{6,50}$')


class ClothingItemForm(forms.ModelForm):
    class Meta:
        model = ClothingItem
        fields = ['title', 'brand', 'color', 'category', 'price', 'image']
        widgets = {
            'image': forms.FileInput(attrs={'accept': 'image/*'}),
        }

class ClothingItemForm(forms.ModelForm):
    class Meta:
        model = ClothingItem
        fields = ['title', 'brand', 'category', 'color', 'price', 'image']
        labels = {
            'title': 'Название',
            'brand': 'Бренд',
            'category': 'Категория',
            'color': 'Цвет',
            'price': 'Цена',
            'image': 'Фотография',
        }


class RegisterForm(forms.ModelForm):
    email = forms.CharField(
        label='Электронная почта',
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'user123@example.com'})
    )
    password = forms.CharField(
        label='Пароль',
        min_length=6,
        max_length=50,
        required=False,
        widget=forms.PasswordInput(attrs={'placeholder': 'Минимум 6 символов'})
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password']
        labels = {
            'username': 'Имя пользователя',
            'email': 'Электронная почта',
            'password': 'Пароль',
        }
        widgets = {
            'username': forms.TextInput(attrs={'maxlength': 200, 'required': False, 'placeholder': 'Например: AuraUser1'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = False

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            raise forms.ValidationError('Это поле обязательно для заполнения.')
        if len(username) < 3 or len(username) > 200:
            raise forms.ValidationError('Имя пользователя должно быть от 3 до 200 символов.')
        if not USERNAME_RE.match(username):
            raise forms.ValidationError('Используйте только латинские буквы и цифры.')
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('Пользователь с таким именем уже существует.')
        return username

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip()
        if not email:
            raise forms.ValidationError('Это поле обязательно для заполнения.')
        if len(email) > 200:
            raise forms.ValidationError('Email не должен превышать 200 символов.')
        if '@' not in email:
            raise forms.ValidationError('Email должен содержать символ «@».')
        if not EMAIL_RE.match(email):
            raise forms.ValidationError('Email может содержать только латиницу, цифры, «@» и точку.')
        return email

    def clean_password(self):
        password = self.cleaned_data.get('password') or ''
        if not password:
            raise forms.ValidationError('Это поле обязательно для заполнения.')
        if len(password) < 6 or len(password) > 50:
            raise forms.ValidationError('Пароль должен содержать от 6 до 50 символов.')
        if not PASSWORD_RE.match(password):
            raise forms.ValidationError('Используйте только латиницу, цифры и специальные символы.')
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            UserProfile.objects.get_or_create(user=user)
        return user


class ProfileForm(forms.ModelForm):
    username = forms.CharField(
        label='Имя пользователя',
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'maxlength': 200})
    )
    email = forms.CharField(
        label='Электронная почта',
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'maxlength': 200})
    )
    avatar = forms.ImageField(
        label='Изменить аватар',
        required=False,
        widget=forms.FileInput(attrs={'accept': 'image/*'})
    )

    class Meta:
        model = UserProfile
        fields = ['avatar']
        labels = {
            'avatar': 'Изменить аватар',
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['username'].initial = self.user.username
            self.fields['email'].initial = self.user.email

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            return self.user.username if self.user else ''
        if len(username) < 3 or len(username) > 200 or not USERNAME_RE.match(username):
            raise forms.ValidationError('Имя пользователя: 3–200 символов, только латиница и цифры.')
        if self.user and User.objects.filter(username__iexact=username).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('Это имя пользователя уже занято.')
        return username

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip()
        if not email:
            return ''
        if len(email) > 200 or '@' not in email or not EMAIL_RE.match(email):
            raise forms.ValidationError('Email: до 200 символов, латиница, цифры и символ «@».')
        return email