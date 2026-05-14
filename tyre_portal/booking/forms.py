from django import forms
from .models import Booking, TIME_SLOTS
from inventory.models import Service

class BookingForm(forms.ModelForm):

    class Meta:
        model = Booking
        fields = [
            'customer_name',
            'vehicle_number',
            'service',
            'booking_date',
            'time_slot'
        ]

        widgets = {
            'customer_name': forms.TextInput(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-3 py-2',
                'placeholder': 'Enter your name'
            }),
            'vehicle_number': forms.TextInput(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-3 py-2',
                'placeholder': 'Enter your vehicle no.'
            }),
            'service': forms.Select(attrs={'class': 'w-full p-2 border rounded'}),
            'booking_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'w-full p-2 border rounded'
            }),
            'time_slot': forms.Select(attrs={'class': 'w-full p-2 border rounded'}),
        }

    # ✅ MOVE INSIDE CLASS
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        date = self.data.get('booking_date') or self.initial.get('booking_date')

        if date:
            available_slots = []

            for slot, label in TIME_SLOTS:
                exists = Booking.objects.filter(
                    booking_date=date,
                    time_slot=slot,
                    status='Confirmed'
                ).exists()

                if not exists:
                    available_slots.append((slot, label))

            self.fields['time_slot'].choices = available_slots

