from django.contrib import admin
from .models import AccountInfo

# Displays user information on Admin panel:
# Username | Account Type | City | State
@admin.register(AccountInfo)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'city', 'state')
    list_filter = ('type',)
    search_fields = ('user__username',)