from django.contrib.auth.decorators import login_required
from django.db import connection, IntegrityError, transaction, DatabaseError
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .forms import OrderForm, ProductForm
from .models import Order, Product


@require_GET
def live(request):
    return JsonResponse({"status": "ok"})


@require_GET
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            assert cursor.fetchone() == (1,)
        Product.objects.exists()
        Order.objects.exists()
        from django.contrib.auth import get_user_model
        get_user_model().objects.exists()
        ok = connection.vendor == "postgresql"
        return JsonResponse({"status": "ok" if ok else "local_only",
                             "postgresql_verified": ok, "schema_ready": True,
                             "version": "1.0.0"}, status=200 if ok else 503)
    except (DatabaseError, AssertionError):
        return JsonResponse({"status": "unavailable", "schema_ready": False}, status=503)


@login_required
@require_GET
def dashboard(request):
    products = Product.objects.filter(owner=request.user)
    orders = Order.objects.filter(owner=request.user).select_related("product")
    return render(request, "inventory/dashboard.html", {
        "products": products[:100], "orders": orders[:100],
        "product_count": products.count(), "order_count": orders.count(),
    })


@login_required
@require_http_methods(["GET", "POST"])
def product_edit(request, pk=None):
    product = get_object_or_404(Product, owner=request.user, pk=pk) if pk else None
    form = ProductForm(request.POST or None, request.FILES or None, instance=product, owner=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
            return redirect("dashboard")
        except IntegrityError:
            form.add_error("sku", "SKU already exists.")
    return render(request, "inventory/form.html", {"form": form, "heading": "Edit product" if pk else "New product"})


@login_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, owner=request.user, pk=pk)
    try:
        product.delete()
    except ProtectedError:
        return HttpResponse("Delete related orders first.", status=409)
    return redirect("dashboard")


@login_required
@require_GET
def photo(request, pk):
    product = get_object_or_404(Product, owner=request.user, pk=pk)
    if not product.image:
        raise Http404()
    response = HttpResponse(bytes(product.image), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_http_methods(["GET", "POST"])
def order_edit(request, pk=None):
    order = get_object_or_404(Order, owner=request.user, pk=pk) if pk else None
    old_product = order.product_id if order else None
    form = OrderForm(request.POST or None, instance=order, owner=request.user)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.owner = request.user
            product = get_object_or_404(Product.objects.select_for_update(), pk=obj.product_id, owner=request.user)
            if not pk or old_product != product.pk:
                obj.unit_price = product.price
            obj.save()
        return redirect("dashboard")
    return render(request, "inventory/form.html", {"form": form, "heading": "Edit order" if pk else "New order"})


@login_required
@require_POST
def order_delete(request, pk):
    get_object_or_404(Order, owner=request.user, pk=pk).delete()
    return redirect("dashboard")


@login_required
@require_GET
def api_products(request):
    data = list(Product.objects.filter(owner=request.user).values("id", "name", "sku", "price", "stock")[:100])
    return JsonResponse({"products": data})


@login_required
@require_GET
def api_orders(request):
    data = list(Order.objects.filter(owner=request.user).values("id", "product_id", "quantity", "unit_price")[:100])
    return JsonResponse({"orders": data})
