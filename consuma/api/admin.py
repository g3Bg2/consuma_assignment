from django.contrib import admin

# Register your models here.
from .models import RequestRecord

@admin.register(RequestRecord)
class RequestRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'mode', 'status', 'created_at', 'updated_at')
    list_filter = ('mode', 'status', 'created_at')
    search_fields = ('id', 'callback_url')
