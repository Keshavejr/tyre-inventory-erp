from django.shortcuts import render, redirect, get_object_or_404
from .models import Booking
from .forms import BookingForm
from django.contrib import messages
from .models import TIME_SLOTS
from django.db.models import Count
from django.db import transaction
from inventory.models import Customer, Vehicle, Invoice, InvoiceItem


slots = TIME_SLOTS

def home(request):
    return render(request, 'booking/home.html')

def about(request):
    return render(request, 'booking/about.html')

def contact(request):
    return render(request, 'booking/contact.html')

def services(request):
    return render(request, 'booking/services.html')

def booking_list(request):
    bookings = Booking.objects.all().order_by('-booking_date')
    return render(request, 'inventory/booking_list.html', {'bookings': bookings})


from inventory.models import Customer, Vehicle

from django.core.exceptions import ValidationError

def add_booking(request):
    selected_date = request.GET.get('date', '')
    selected_slot = request.GET.get('slot', '')

    initial_data = {}
    if selected_date:
        initial_data['booking_date'] = selected_date
    if selected_slot:
        initial_data['time_slot'] = selected_slot

    if request.method == "POST":
        form = BookingForm(request.POST)

        if form.is_valid():
            booking = form.save(commit=False)
            booking.status = "Pending"

            try:
                booking.save()

                return render(request, 'booking/booking_success.html', {
                    'booking': booking
                })

            except ValidationError as e:
                form.add_error(None, e.message)

    else:
        form = BookingForm(initial=initial_data)

    return render(request, 'booking/add_booking.html', {
        'form': form,
        'selected_date': selected_date,
        'selected_slot': selected_slot,
    })

from inventory.models import Invoice

from inventory.models import Customer, Vehicle, Invoice

def convert_to_invoice(request, pk):
    booking = get_object_or_404(Booking, pk=pk)

    if booking.invoice:
        messages.info(request, "Invoice already exists.")
        return redirect('booking:booking_list')

    if booking.status != "Completed":
        messages.error(request, "Complete first!")
        return redirect('booking:booking_list')

    from inventory.models import Customer, Vehicle, Invoice

    with transaction.atomic():

        booking.refresh_from_db()

        if booking.invoice:
            messages.warning(request, "Invoice already created.")
            return redirect('booking:booking_list')

        # ✅ STEP 1: Detect customer type properly
        if booking.vehicle_number.upper().startswith("BG"):
            customer_type = "government"
        else:
            customer_type = "private"

        # ✅ STEP 2: Create / update customer
        customer_obj, created = Customer.objects.get_or_create(
            name=booking.customer_name.strip().title(),
            defaults={"customer_type": customer_type}
        )

        if not created and customer_obj.customer_type != customer_type:
            customer_obj.customer_type = customer_type
            customer_obj.save()

        # ✅ STEP 3: Vehicle
        vehicle_obj, _ = Vehicle.objects.get_or_create(
            vehicle_number=booking.vehicle_number,
            defaults={"customer": customer_obj}
        )

        # ✅ STEP 4: CREATE INVOICE (THIS IS CRITICAL)
        invoice = Invoice.objects.create(
            customer=customer_obj,
            vehicle=vehicle_obj,
            status=Invoice.Status.DRAFT,   # ✅ MUST use enum
            total_amount=0
        )

        service = booking.service

        # fallback if missing
        if not service:
            service = Service.objects.first()

        if service:
            item = InvoiceItem(
                invoice=invoice,
                item_type="service",
                service=service,
                quantity=1,
            )
            item.save()

            # update total
            invoice.total_amount = item.total_price
            invoice.save()
        # ✅ STEP 5: LINK booking → invoice
        booking.invoice = invoice
        booking.save()

    messages.success(request, "Converted to invoice successfully!")

    return redirect('invoice_detail', pk=invoice.id)



def update_booking_status(request, pk, status):
    if not request.user.is_staff:
        return redirect('booking:add_booking')

    booking = get_object_or_404(Booking, pk=pk)
    booking.status = status
    booking.save()

    return redirect('booking:booking_list')

from collections import Counter

def check_availability(request):
    selected_date = request.GET.get('date')

    slots = TIME_SLOTS
    slot_status = []   # ✅ initialize list

    booked_data = Booking.objects.filter(
        booking_date=selected_date,
        status__in=["Confirmed", "Completed"]
    ).values_list('time_slot', flat=True) if selected_date else []

    # Count bookings per slot
    slot_counts = Counter(booked_data)

    for value, label in slots:
        count = slot_counts.get(value, 0)

        status = "Booked" if count >= 1 else "Available"

        slot_status.append({
            "time": value,  # ✅ only value, not tuple
            "label": status,
        })

    context = {
        'slot_status': slot_status,
        'selected_date': selected_date,
    }

    return render(request, 'booking/availability.html', context)

from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone

from django.db import transaction

def generate_invoice_from_booking(request, booking_id):
    booking = Booking.objects.get(id=booking_id)

    # 🚫 Prevent duplicate invoice
    if booking.invoice:
        return redirect("invoice_detail", pk=booking.invoice.id)

    from inventory.models import Customer, Vehicle, Invoice, InvoiceItem

    with transaction.atomic():

        # ✅ Detect type
        if booking.vehicle_number.startswith("BG"):
            customer_type = "government"
        else:
            customer_type = "private"

        # ✅ Customer
        customer, created = Customer.objects.get_or_create(
            name=booking.customer_name.strip().title(),
            defaults={"customer_type": customer_type}
        )

        if not created and customer.customer_type != customer_type:
            customer.customer_type = customer_type
            customer.save()

        # ✅ Vehicle
        vehicle, _ = Vehicle.objects.get_or_create(
            vehicle_number=booking.vehicle_number,
            customer=customer
        )

        # ✅ Create invoice
        invoice = Invoice.objects.create(
            customer=customer,
            vehicle=vehicle,
            status=Invoice.Status.DRAFT
        )

        # 🔥 ADD THIS BLOCK (THIS IS YOUR MISSING PIECE)
        if booking.service:
            item = InvoiceItem(
                invoice=invoice,
                item_type="service",
                service=booking.service,
                quantity=1,
            )
            item.save()

            # update total
            invoice.total_amount = item.total_price
            invoice.save()

        # ✅ Link booking
        booking.invoice = invoice
        booking.status = "Completed"
        booking.save()

    return redirect("invoice_detail", pk=invoice.id)
def track_booking(request):
    booking = None
    query = request.GET.get('booking_id')

    if query:
        try:
            booking = Booking.objects.get(booking_id=query)
        except Booking.DoesNotExist:
            booking = None

    return render(request, 'booking/track_booking.html', {
        'booking': booking
    })

def confirm_booking_view(request, booking_id):
    with transaction.atomic():

        booking = get_object_or_404(Booking, id=booking_id)

        # already confirmed or rejected safety check
        if booking.status != 'PENDING':
            messages.error(request, "This booking is already processed.")
            return redirect('booking_list')

        # 1. confirm selected booking
        booking.status = 'CONFIRMED'
        booking.save()

        # 2. reject others in same slot
        Booking.objects.filter(
            booking_date=booking.booking_date,
            time_slot=booking.time_slot,
            status='PENDING'   # important filter
        ).exclude(
            id=booking.id
        ).update(status='REJECTED')

        messages.success(request, "Booking confirmed successfully.")
        return redirect('booking_list')