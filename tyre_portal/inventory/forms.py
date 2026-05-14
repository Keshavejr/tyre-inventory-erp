from django import forms
from .models import Tyre, Vehicle
from .models import Customer, Service, Supplier, Purchase, Payment
from .models import Invoice, InvoiceItem
from django.forms import inlineformset_factory


class TyreForm(forms.ModelForm):
    class Meta:
        model = Tyre
        fields = ['brand', 'size', 'cost_price', 'selling_price', ]

class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = ['name', 'email', 'phone', 'address', 'customer_type']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full border rounded p-2'}),
            'email': forms.EmailInput(attrs={'class': 'w-full border rounded p-2'}),
            'phone': forms.TextInput(attrs={'class': 'w-full border rounded p-2'}),
            'address': forms.TextInput(attrs={'class': 'w-full border rounded p-2'}),
        }

class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ['vehicle_number']

class InvoiceItemForm(forms.ModelForm):
    class Meta:
        model = InvoiceItem
        fields = ['item_type', 'tyre', 'service', 'quantity', 'price']
        widgets = {
            'item_type': forms.Select(attrs={
                'class': 'w-full border rounded px-3 py-2'
            }),
            'tyre': forms.Select(attrs={
                'class': 'w-full border rounded px-3 py-2'
            }),
            'service': forms.Select(attrs={
                'class': 'w-full border rounded px-3 py-2'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'w-full border rounded px-3 py-2',
                'min': 1
            }),
            'price': forms.NumberInput(attrs={
            'class': 'w-full border rounded px-3 py-2',
            'step': '0.01',
            'readonly': 'readonly'
             })
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['tyre'].queryset = Tyre.objects.filter(is_active=True)
        self.fields['service'].queryset = Service.objects.all()

        self.fields['tyre'].required = False
        self.fields['service'].required = False

    def clean(self):
        cleaned_data = super().clean()

        item_type = cleaned_data.get('item_type')
        tyre = cleaned_data.get('tyre')
        service = cleaned_data.get('service')
        quantity = cleaned_data.get('quantity')

        # Ignore completely empty rows
        if not item_type and not tyre and not service and not quantity:
            return cleaned_data

        if item_type == 'tyre' and not tyre:
            raise forms.ValidationError("Please select a tyre.")

        if item_type == 'service' and not service:
            raise forms.ValidationError("Please select a service.")

        if tyre and service:
            raise forms.ValidationError("Select either tyre or service, not both.")

        return cleaned_data

InvoiceItemFormSet = inlineformset_factory(
    Invoice,
    InvoiceItem,
    fields=['item_type', 'tyre', 'service', 'quantity', 'price'],
    extra=0,
    can_delete=True
)

class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ['customer', 'vehicle']

        widgets = {
            "customer": forms.Select(attrs={
                "class": "w-64 border border-gray-300 rounded-lg px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none"
            }),
            "vehicle": forms.Select(attrs={
                "class": "w-64 border border-gray-300 rounded-lg px-3 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none"
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Keep all() so POST validation passes
        self.fields['vehicle'].queryset = Vehicle.objects.all()

        if 'customer' in self.data:
            try:
                customer_id = int(self.data.get('customer'))
                self.fields['vehicle'].queryset = Vehicle.objects.filter(customer_id=customer_id)
            except:
                pass

        elif self.instance.pk:
            self.fields['vehicle'].queryset = self.instance.customer.vehicles.all()


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ['name', 'phone', 'contact_person']

class PurchaseForm(forms.ModelForm):
    class Meta:
        model = Purchase
        fields = [
            'supplier',
            'tyre',
            'quantity',
            'cost_price',

        ]

        widgets = {
            'supplier': forms.Select(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none'
            }),
            'tyre': forms.Select(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none'
            }),
            'cost_price': forms.NumberInput(attrs={
                'class': 'w-full border border-gray-300 rounded-lg px-4 py-2 focus:ring-2 focus:ring-blue-500 focus:outline-none'
            }),
        }

class PaymentForm(forms.ModelForm):

    class Meta:
        model = Payment

        fields = [
            'amount',
            'payment_method'
        ]

        widgets = {
            'amount': forms.NumberInput(attrs={
                'class': 'w-full border rounded-lg p-2'
            }),

            'payment_method': forms.Select(attrs={
                'class': 'w-full border rounded-lg p-2'
            }),
        }

    def __init__(self, *args, **kwargs):
        self.invoice = kwargs.pop('invoice', None)
        super().__init__(*args, **kwargs)

    def clean_amount(self):

        amount = self.cleaned_data['amount']

        if amount <= 0:
            raise forms.ValidationError(
                "Payment amount must be greater than 0."
            )

        if self.invoice and amount > self.invoice.amount_due:
            raise forms.ValidationError(
                f"Amount cannot exceed due amount (₹ {self.invoice.amount_due})"
            )

        return amount