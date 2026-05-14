from django.db import models
from inventory.models import Customer, Vehicle, Service, Invoice
from django.core.exceptions import ValidationError
from django.db import transaction
# ✅ MOVE HERE (outside class)
TIME_SLOTS = [
    ("09:00 AM", "09:00 AM"),
    ("10:00 AM", "10:00 AM"),
    ("11:00 AM", "11:00 AM"),
    ("1:00 PM", "1:00 PM"),
    ("02:00 PM", "02:00 PM"),
    ("03:00 PM", "03:00 PM"),
    ("04:00 PM", "04:00 PM"),
    ("05:00 PM", "05:00 PM"),
]


class Booking(models.Model):
    booking_id = models.CharField(max_length=20, unique=True, blank=True)
    customer_name = models.CharField(max_length=100)
    vehicle_number = models.CharField(max_length=50)
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True)
    booking_date = models.DateField()

    # ✅ link choices here
    time_slot = models.CharField(
        max_length=20,
        choices=TIME_SLOTS
    )

    invoice = models.OneToOneField(
        Invoice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Confirmed', 'Confirmed'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')

    notes = models.TextField(blank=True, null=True)

    def clean(self):
        if Booking.objects.filter(
            booking_date=self.booking_date,
            time_slot=self.time_slot,
            status='Confirmed'   # 🔥 FIXED
        ).exclude(id=self.id).exists():
            raise ValidationError("This slot is already booked.")

    def save(self, *args, **kwargs):
        self.full_clean()

        if not self.booking_id:
            with transaction.atomic():
                counter, _ = BookingCounter.objects.select_for_update().get_or_create(id=1)
                counter.value += 1
                counter.save()

                self.booking_id = f"BK-{counter.value:04d}"

        super().save(*args, **kwargs)

        if self.status == 'Confirmed':
            Booking.objects.filter(
                booking_date=self.booking_date,
                time_slot=self.time_slot
            ).exclude(id=self.id).update(status='Cancelled')

    def __str__(self):
        return f"{self.customer_name} - {self.booking_id}"

class BookingCounter(models.Model):
    value = models.IntegerField(default=0)