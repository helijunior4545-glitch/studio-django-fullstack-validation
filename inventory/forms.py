import io
from django import forms
from PIL import Image, ImageOps, UnidentifiedImageError
from .models import Order, Product


class ProductForm(forms.ModelForm):
    photo = forms.FileField(required=False, help_text="PNG, JPEG or WebP; up to 1 MB and 4 megapixels.")

    class Meta:
        model = Product
        fields = ["name", "sku", "price", "stock", "photo"]

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

    def clean_sku(self):
        sku = self.cleaned_data["sku"]
        if Product.objects.filter(owner=self.owner, sku=sku).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("SKU already exists.")
        return sku

    def clean_photo(self):
        upload = self.cleaned_data.get("photo")
        if not upload:
            return None
        if upload.size > 1024 * 1024:
            raise forms.ValidationError("Image exceeds 1 MB.")
        try:
            with Image.open(upload) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"} or image.width * image.height > 4_000_000:
                    raise ValueError()
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((512, 512))
                out = io.BytesIO()
                image.save(out, format="JPEG", quality=80)
                data = out.getvalue()
                if len(data) > 256 * 1024:
                    raise ValueError()
                return data
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
            raise forms.ValidationError("Invalid or oversized image.") from None

    def save(self, commit=True):
        product = super().save(commit=False)
        product.owner = self.owner
        if self.cleaned_data.get("photo") is not None:
            product.image = self.cleaned_data["photo"]
        if commit:
            product.save()
        return product


class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["product", "quantity"]

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.filter(owner=owner)
