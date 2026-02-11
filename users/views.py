from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

# Using built-in views, but wrapping them in urls.py is easier. 
# We don't necessarily need views.py if we use CBVs in urls.py
