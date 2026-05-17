from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('<str:entity_type>/', views.entity_list, name='entity_list'),
    path('<str:entity_type>/create/', views.entity_create, name='entity_create'),
    path('<str:entity_type>/<int:pk>/edit/', views.entity_update, name='entity_update'),
    path('<str:entity_type>/<int:pk>/delete/', views.entity_delete, name='entity_delete'),
    path('solver/run/', views.run_solver, name='run_solver'),
    path('schedule/view/', views.schedule_view, name='schedule_view'),
]
