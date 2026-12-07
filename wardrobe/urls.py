from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('add/', views.add_item, name='add_item'),
    path('edit/<int:item_id>/', views.edit_item, name='edit_item'),
    path('wear/<int:item_id>/', views.wear_item, name='wear_item'),
    path('unwear/<int:item_id>/', views.unwear_item, name='unwear_item'),
    path('delete/<int:item_id>/', views.delete_item, name='delete_item'),
    path('profile/', views.profile_view, name='profile'),
    path('register/', views.register_view, name='register'),
    path('login/', auth_views.LoginView.as_view(
        template_name='wardrobe/login.html',
        authentication_form=views.ValidatedLoginForm,
        redirect_authenticated_user=True,
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]