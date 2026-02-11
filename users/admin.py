from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser

class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('Role', {'fields': ('role',)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).exclude(role='STUDENT')

admin.site.register(CustomUser, CustomUserAdmin)
