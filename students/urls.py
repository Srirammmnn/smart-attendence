from django.urls import path
from . import views

urlpatterns = [
    path('register/', views.register_student, name='register_student'),
    path('delete/<int:student_id>/', views.delete_student, name='delete_student'),
]
