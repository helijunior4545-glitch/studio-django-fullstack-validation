from django.contrib import admin
from .models import Order, Product

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "owner", "price", "stock")
    search_fields = ("name", "sku")

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = lambda self, request: request.user.is_superuser
    has_change_permission = has_view_permission
    has_delete_permission = has_view_permission


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "owner", "quantity", "unit_price", "created_at")
    readonly_fields = ("owner", "product", "quantity", "unit_price", "created_at")
    has_add_permission = lambda self, request: False
    has_change_permission = lambda self, request, obj=None: False
    has_delete_permission = has_change_permission
    has_view_permission = lambda self, request, obj=None: request.user.is_superuser
    has_module_permission = lambda self, request: request.user.is_superuser
