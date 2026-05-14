from django.db import models
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db.models import Sum, F
from decimal import Decimal
from django.db.models.functions import Coalesce
from decimal import Decimal


class Tyre(models.Model):
    sku = models.CharField(max_length=50, unique=True, db_index=True)
    brand = models.CharField(max_length=100)
    size = models.CharField(max_length=50)
    cost_price = models.FloatField(default=0)
    selling_price = models.FloatField(default=0)
    quantity = models.IntegerField(default=0)
    stock = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):

        if not self.sku:

            brand_code = self.brand[:3].upper()

            size_code = self.size.replace("/", "").replace(" ", "")

            last_tyre = Tyre.objects.order_by('id').last()

            if last_tyre and last_tyre.sku:
                last_number = int(last_tyre.sku.split("-")[-1])
                new_number = last_number + 1
            else:
                new_number = 1

            self.sku = f"{brand_code}-{size_code}-{new_number:03d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.brand} - {self.size}"

    @property
    def total_purchased(self):
        return self.purchase_set.filter(
            delivery_status="Received"
        ).aggregate(
            total=Coalesce(Sum("quantity"), 0)
        )["total"]

    @property
    def total_sold(self):
        return self.invoiceitem_set.filter(
            invoice__status=Invoice.Status.COMPLETED
        ).aggregate(
            total=Coalesce(Sum("quantity"), 0)
        )["total"]

    @property
    def total_adjustment(self):
        return self.stockadjustment_set.aggregate(
            total=Coalesce(Sum("quantity"), 0)
        )["total"]

    @property
    def current_stock(self):
        return self.stock


STATUS_CHOICES = (
    (1, "Pending"),
    (2, "Delivered"),
    (0, "Cancelled"),
)

class StockAdjustment(models.Model):
    tyre = models.ForeignKey(Tyre, on_delete=models.CASCADE)
    quantity = models.IntegerField()  # can be + or -
    reason = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.tyre} ({self.quantity})"


# customer management

class Customer(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=15)
    address = models.CharField(blank=True, null=True)
    CUSTOMER_TYPE_CHOICES = [
        ('private', 'Private'),
        ('government', 'Government'),
    ]

    customer_type = models.CharField(
        max_length=20,
        choices= CUSTOMER_TYPE_CHOICES
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Vehicle(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='vehicles')
    vehicle_number = models.CharField(max_length=20)

    def __str__(self):
        return self.vehicle_number


# service management
def clean(self):
    if self.item_type == 'tyre' and not self.tyre:
        raise ValidationError("Tyre must be selected.")
    if self.item_type == 'service' and not self.service:
        raise ValidationError("Service must be selected.")
    if self.tyre and self.service:
        raise ValidationError("Select either Tyre or Service, not both.")


class Service(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.name


# supplier management

class Supplier(models.Model):
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=100, blank=True, null=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


# purchase management
class Purchase(models.Model):
    purchase_no = models.CharField(max_length=20, unique=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
    tyre = models.ForeignKey(Tyre, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    cost_price = models.DecimalField(max_digits=10, decimal_places=2)

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Received", "Received"),
        ("Cancelled", "Cancelled"),
    ]

    delivery_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Pending"
    )

    PAYMENT_STATUS = [
        ('Unpaid', 'Unpaid'),
        ('Partial', 'Partial'),
        ('Paid', 'Paid'),
    ]

    payment_status = models.CharField(
        max_length=10,
        choices=PAYMENT_STATUS,
        default="Unpaid"
    )

    date = models.DateField(default=timezone.now)

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )

    def save(self, *args, **kwargs):

        if not self.purchase_no:
            year = timezone.now().year
            last_purchase = Purchase.objects.filter(
                purchase_no__startswith=f"PUR-{year}"
            ).order_by('-id').first()

            if last_purchase:
                last_number = int(last_purchase.purchase_no.split('-')[-1])
                new_number = last_number + 1
            else:
                new_number = 1

            self.purchase_no = f"PUR-{year}-{str(new_number).zfill(3)}"

        self.total_amount = self.quantity * self.cost_price

        super().save(*args, **kwargs)


# invoice

class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class SignStatus(models.TextChoices):
        UNSIGNED = "unsigned", "Unsigned"
        SIGNED = "signed", "Signed"
        SUBMITTED = "submitted", "Submitted"

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index = True
    )

    sign_status = models.CharField(
        max_length=20,
        choices=SignStatus.choices,
        default=SignStatus.UNSIGNED,
        db_index=True
    )

    signed_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    def mark_as_signed(self):
        if self.status != self.Status.COMPLETED:
            raise ValueError("Only completed invoices can be signed")

        self.sign_status = self.SignStatus.SIGNED
        self.signed_at = timezone.now()
        self.save()

    def mark_as_submitted(self):
        if self.sign_status != self.SignStatus.SIGNED:
            raise ValueError("Only signed invoices can be submitted")

        self.sign_status = self.SignStatus.SUBMITTED
        self.submitted_at = timezone.now()
        self.save()

    invoice_number = models.CharField(max_length=20, unique=True, db_index=True, blank=True)

    def save(self, *args, **kwargs):

        if not self.invoice_number:

            last_invoice = Invoice.objects.exclude(
                invoice_number__isnull=True
            ).exclude(
                invoice_number=""
            ).order_by('-id').first()

            if last_invoice:
                try:
                    last_number = int(last_invoice.invoice_number.split('-')[-1])
                except ValueError:
                    last_number = 0
            else:
                last_number = 0

            new_number = last_number + 1
            self.invoice_number = f"INV-{new_number:04d}"

        super().save(*args, **kwargs)

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, db_index=True)
    vehicle = models.ForeignKey('Vehicle', on_delete=models.CASCADE, null=True, blank=True)
    invoice_date = models.DateTimeField(default=timezone.now, db_index=True)
    stock_deducted = models.BooleanField(default=False)

    def can_be_cancelled(self):
        return self.status != "Cancelled"

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    @property
    def amount_paid(self):
        return sum(
            (payment.amount for payment in self.payments.all()),
            Decimal("0.00")
        )

    @property
    def amount_due(self):
        return self.total_amount - self.amount_paid

    def update_total(self):

        subtotal = self.items.aggregate(
            total=Sum(F("quantity") * F("price"))
        )["total"] or Decimal("0.00")

        gst_amount = Decimal("0.00")

        if self.is_gst_applicable:
            gst_amount = subtotal * (
                    self.gst_percentage / Decimal("100")
            )

        grand_total = subtotal + gst_amount

        self.subtotal = subtotal
        self.gst_amount = gst_amount
        self.total_amount = grand_total

        self.save(update_fields=[
            "subtotal",
            "gst_amount",
            "total_amount"
        ])

    @property
    def payment_status(self):
        if self.amount_paid == 0:
            return "Unpaid"
        elif self.amount_paid >= self.total_amount:
            return "Paid"
        else:
            return "Partial"

    gst_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=5.00
    )

    gst_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    subtotal = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    is_gst_applicable = models.BooleanField(
        default=False
    )

class Payment(models.Model):

    PAYMENT_METHODS = [
        ("Cash", "Cash"),
        ("Card", "Card"),
        ("mBoB", "mBoB"),
        ("Bank Transfer", "Bank Transfer"),
    ]

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS
    )

    paid_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.amount}"


class InvoiceItem(models.Model):

    ITEM_TYPE_CHOICES = (
        ('tyre', 'Tyre'),
        ('service', 'Service'),
    )

    invoice = models.ForeignKey(
        Invoice,
        related_name='items',
        on_delete=models.CASCADE,
        db_index=True
    )

    item_type = models.CharField(
        max_length=10,
        choices=ITEM_TYPE_CHOICES,
        default='tyre',
        db_index=True
    )

    tyre = models.ForeignKey(Tyre, on_delete=models.SET_NULL, null=True, blank=True)
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True)

    quantity = models.PositiveIntegerField(default=1)

    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    @property
    def total_price(self):
        return (self.price or 0) * (self.quantity or 0)

    @property
    def profit(self):
        if self.cost_price and self.price:
            return (self.price - self.cost_price) * (self.quantity or 0)
        return 0

    def save(self, *args, **kwargs):

        if self.item_type == "tyre" and self.tyre:
            self.price = self.tyre.selling_price
            self.cost_price = self.tyre.cost_price

        elif self.item_type == "service" and self.service:
            self.price = self.service.price
            self.cost_price = 0

        super().save(*args, **kwargs)



