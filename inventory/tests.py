import io
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase, override_settings
from PIL import Image
from .models import Product, Order


@override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class AcceptanceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="alice", password="test-only-password-123!")
        self.other = User.objects.create_user(username="bob", password="test-only-password-456!")
        self.product = Product.objects.create(owner=self.user, name="Widget", sku="A1", price="12.50", stock=3)
        self.foreign = Product.objects.create(owner=self.other, name="Foreign", sku="A1", price="1.00", stock=1)
        self.client.force_login(self.user)

    def test_health(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        response = self.client.get("/health/ready")
        self.assertEqual(response.status_code, 200 if connection.vendor == "postgresql" else 503)
        self.assertEqual(response.json()["postgresql_verified"], connection.vendor == "postgresql")

    def test_login_required(self):
        self.client.logout()
        for url in ("/", "/api/products/", "/api/orders/"):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_dashboard_and_api_scope(self):
        response = self.client.get("/")
        self.assertContains(response, "Widget")
        self.assertNotContains(response, "Foreign")
        self.assertEqual([p["id"] for p in self.client.get("/api/products/").json()["products"]], [self.product.pk])

    def test_crud(self):
        response = self.client.post("/products/new/", {"name": "New", "sku": "B1", "price": "2.00", "stock": 4})
        self.assertEqual(response.status_code, 302)
        obj = Product.objects.get(owner=self.user, sku="B1")
        self.assertEqual(self.client.post(f"/products/{obj.pk}/edit/", {"name": "Edited", "sku": "B1", "price": "3.00", "stock": 2}).status_code, 302)
        obj.refresh_from_db()
        self.assertEqual(obj.name, "Edited")
        self.assertEqual(self.client.post(f"/products/{obj.pk}/delete/").status_code, 302)
        self.assertFalse(Product.objects.filter(pk=obj.pk).exists())

    def test_other_owner_denied(self):
        for url in (f"/products/{self.foreign.pk}/edit/", f"/products/{self.foreign.pk}/photo/"):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(f"/products/{self.foreign.pk}/delete/").status_code, 404)
        response = self.client.post("/orders/new/", {"product": self.foreign.pk, "quantity": 1})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_order_and_snapshot(self):
        self.assertEqual(self.client.post("/orders/new/", {"product": self.product.pk, "quantity": 2}).status_code, 302)
        order = Order.objects.get()
        self.assertEqual(order.total, Decimal("25.00"))
        self.product.price = Decimal("20.00")
        self.product.save()
        self.assertEqual(self.client.post(f"/orders/{order.pk}/edit/", {"product": self.product.pk, "quantity": 3}).status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("37.50"))
        self.assertEqual(self.client.post(f"/products/{self.product.pk}/delete/").status_code, 409)
        self.assertEqual(self.client.post(f"/orders/{order.pk}/delete/").status_code, 302)

    def test_image(self):
        output = io.BytesIO()
        Image.new("RGB", (16, 16), "red").save(output, format="PNG")
        data = {"name": "Photo", "sku": "P1", "price": "1.00", "stock": 1,
                "photo": SimpleUploadedFile("a.png", output.getvalue(), content_type="image/png")}
        self.assertEqual(self.client.post("/products/new/", data).status_code, 302)
        obj = Product.objects.get(sku="P1")
        response = self.client.get(f"/products/{obj.pk}/photo/")
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertTrue(response.content.startswith(b"\xff\xd8"))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/products/{obj.pk}/photo/").status_code, 404)

    def test_invalid_image(self):
        response = self.client.post("/products/new/", {"name": "Bad", "sku": "BAD", "price": "1", "stock": 1, "photo": SimpleUploadedFile("a.png", b"not image")})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(sku="BAD").exists())

    def test_csrf_and_delete_method(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.get(f"/products/{self.product.pk}/delete/").status_code, 405)
        self.assertEqual(client.post(f"/products/{self.product.pk}/delete/").status_code, 403)

    def test_duplicate_and_negative(self):
        response = self.client.post("/products/new/", {"name": "Duplicate", "sku": "A1", "price": "1", "stock": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Product.objects.filter(owner=self.user).count(), 1)
        response = self.client.post("/products/new/", {"name": "Negative", "sku": "N1", "price": "-1", "stock": 1})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Product.objects.filter(sku="N1").exists())

    def test_admin_and_static(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        admin = get_user_model().objects.create_superuser(username="admin-test", password="test-only-admin-password!")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        from django.contrib.staticfiles import finders
        self.assertTrue(finders.find("inventory/app.css"))
        self.assertTrue(finders.find("admin/css/base.css"))
