from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Q, FloatField
from .models import Invoice, InvoiceItem, Payment, Vehicle
from .forms import InvoiceForm, InvoiceItemForm, SupplierForm, PurchaseForm
from django.contrib import messages
from django.http import JsonResponse, HttpResponseBadRequest
from .models import  Service, Supplier, Purchase, StockAdjustment
from .forms import CustomerForm, VehicleForm
from .models import Customer, Vehicle
from .models import Tyre

from django.db.models import Sum, F, Count, Avg, DecimalField, ExpressionWrapper
from django.utils.timezone import now
from decimal import Decimal
from .forms import InvoiceItemFormSet
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from .models import Invoice
from django.core.paginator import Paginator
from django.db.models import Sum, F

from django.core.cache import cache
import json
from django.db.models.functions import ExtractMonth
from django.http import HttpResponse
from .models import Payment
from .forms import PaymentForm


cache.delete('sales_report')

@login_required
def tyre_list(request):
    tyres = Tyre.objects.all()
    return render(request, 'base.html', {'tyres': tyres})

@login_required
def inventory_list(request):
    query = request.GET.get('q', '')
    tyres = Tyre.objects.all()

    if query:
        tyres = tyres.filter(
            Q(brand__icontains=query) |
            Q(size__icontains=query)
        )

    return render(request, 'partials/inventory.html', {
        'tyres': tyres,
        'query': query
    })

@login_required
def dashboard(request):
    today = timezone.now()

    # Monthly revenue
    month_revenue = Payment.objects.filter(
        paid_at__year=today.year,
        paid_at__month=today.month
    ).aggregate(
        total=Sum('amount')
    )['total'] or 0

    monthly_purchases = Purchase.objects.filter(
        date__year=today.year,
        date__month=today.month,
        payment_status="Paid"
    ).aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    tyres = Tyre.objects.all()

    total_stock = sum(
        tyre.current_stock for tyre in tyres
    )

    inventory_value = sum(
        tyre.current_stock * tyre.cost_price
        for tyre in tyres
    )

    low_stock = [tyre for tyre in tyres if tyre.current_stock < 5]

    invoices = Invoice.objects.all()

    pending_invoices = sum(
        1 for invoice in invoices
        if invoice.amount_due > 0 and invoice.status == Invoice.Status.COMPLETED
    )

    outstanding_amount = sum(
        invoice.amount_due for invoice in invoices
    )

    # PROFIT CALCULATION
    paid_items = InvoiceItem.objects.filter(
        invoice__payments__amount__gt=0
    ).distinct()

    profit_expression = ExpressionWrapper(
        (F("price") - F("cost_price")) * F("quantity"),
        output_field=DecimalField()
    )

    today_profit = paid_items.filter(
        invoice__invoice_date__date=today
    ).aggregate(
        total=Sum(profit_expression)
    )["total"] or 0

    monthly_profit = paid_items.filter(
        invoice__invoice_date__month=today.month,
        invoice__invoice_date__year=today.year
    ).aggregate(
        total=Sum(profit_expression)
    )["total"] or 0

    total_profit = paid_items.aggregate(
        total=Sum(profit_expression)
    )["total"] or 0

    pending_deliveries = Purchase.objects.filter(
        delivery_status="Pending"
    ).count()

    monthly_sales_data = []
    monthly_purchase_data = []
    month_labels = []

    months = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ]

    for month in range(1, 13):
        sales = Payment.objects.filter(
            paid_at__year=today.year,
            paid_at__month=month
        ).aggregate(
            total=Sum('amount')
        )['total'] or 0

        purchases = Purchase.objects.filter(
            date__year=today.year,
            date__month=month,
            delivery_status="Received",
            payment_status="Paid"
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0

        month_labels.append(months[month - 1])
        monthly_sales_data.append(float(sales))
        monthly_purchase_data.append(float(purchases))

    context = {
        'total_stock': total_stock,
        'inventory_value': inventory_value,
        'month_revenue': month_revenue,
        'pending_deliveries': pending_deliveries,
        'monthly_purchases': monthly_purchases,
        'pending_invoices': pending_invoices,
        'outstanding_amount': outstanding_amount,
        "today_profit": today_profit,
        "monthly_profit": monthly_profit,
        "total_profit": total_profit,
        "low_stock_tyres": low_stock,
        "low_stock_count": len(low_stock),
        'month_labels': json.dumps(month_labels),
        'monthly_sales_data': json.dumps(monthly_sales_data),
        'monthly_purchase_data': json.dumps(monthly_purchase_data),
    }

    return render(request, "dashboard.html", context)

@login_required
def add_tyre(request):
    if request.method == 'POST':
        brand = request.POST.get('brand')
        size = request.POST.get('size')
        cost_price = float(request.POST.get('cost_price', 0))
        selling_price = float(request.POST.get('selling_price', 0))

        Tyre.objects.create(
            brand=brand,
            size=size,
            cost_price=cost_price,
            selling_price=selling_price
        )

        return redirect('/inventory/inventory/')

    return render(request, 'partials/add_tyre.html')

@login_required
def edit_tyre(request, tyre_id):
    tyre = get_object_or_404(Tyre, id=tyre_id)
    if request.method == 'POST':
        tyre.brand = request.POST.get('brand')
        tyre.size = request.POST.get('size')
        tyre.cost_price = request.POST.get('cost_price')
        tyre.selling_price = request.POST.get('selling_price')
        tyre.save()
        return redirect('/inventory/')

@login_required
def delete_tyre(request, tyre_id):
    tyre = get_object_or_404(Tyre, id=tyre_id)
    if request.method == 'POST':
        tyre.delete()
        return redirect('/inventory/')


def adjust_stock(request, pk):
    tyre = get_object_or_404(Tyre, pk=pk)

    if request.method == "POST":
        quantity = int(request.POST.get("quantity"))
        reason = request.POST.get("reason")

        new_stock = tyre.stock + quantity

        # ❌ Prevent negative stock
        if new_stock < 0:
            messages.error(request, "Stock cannot go below 0!")
            return redirect("adjust_stock", pk=pk)

        # ✅ Update stock
        tyre.stock = new_stock
        tyre.save()

        # ✅ Save adjustment history
        StockAdjustment.objects.create(
            tyre=tyre,
            quantity=quantity,
            reason=reason
        )

        messages.success(request, "Stock adjusted successfully!")
        return redirect("/inventory/")

    return render(request, "adjust_stock.html", {"tyre": tyre})

@login_required
def inventory(request):
    return render(request, 'partials/inventory.html')

@login_required
def customers(request):
    customers = Customer.objects.all()
    return render(request, 'partials/customers.html', {'customers': customers})

@login_required
def reports(request):
    completed_invoices = Invoice.objects.filter(status="Completed")

    total_revenue = Payment.objects.aggregate(
        total=Sum("amount")
    )["total"] or 0

    total_tyres = Tyre.objects.count()

    tyres = Tyre.objects.all()
    total_stock = sum(tyre.current_stock for tyre in tyres)

    low_stock = [tyre for tyre in tyres if tyre.current_stock < 5]

    total_customers = Customer.objects.count()

    context = {
        "delivered_orders": completed_invoices.count(),
        "total_revenue": total_revenue,
        "total_tyres": total_tyres,
        "total_stock": total_stock,
        "low_stock": low_stock,
        "total_customers": total_customers,
    }

    return render(request, "partials/reports.html", context)


def load_section(request, section):
    try:
        return render(request, f"partials/{section}.html")
    except:
        raise Http404("Section not found")


# customer management

def add_customer(request):
    if request.method == "POST":
        form = CustomerForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("customers")
    else:
        form = CustomerForm()

    return render(request, "add_customer.html", {"form": form})


def edit_customer(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    if request.method == 'POST':
        form = CustomerForm(request.POST, instance=customer)
        if form.is_valid():
            form.save()
            return redirect('customers')
    else:
        form = CustomerForm(instance=customer)
    return render(request, 'edit_customer.html', {'form': form})


def delete_customer(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    customer.delete()
    return redirect('customers')


# supplier management
@login_required
def supplier_list(request):
    suppliers = Supplier.objects.all()
    return render(request, 'suppliers/supplier_list.html', {'suppliers': suppliers})


def add_supplier(request):
    form = SupplierForm(request.POST or None)
    if request.method == 'POST':
        Supplier.objects.create(
            name=request.POST['name'],
            phone=request.POST['phone'],
            address=request.POST.get('address')
        )
        return redirect('supplier_list')

    return render(request, 'suppliers/add_supplier.html')


def edit_supplier(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    form = SupplierForm(request.POST or None, instance=supplier)

    if form.is_valid():
        form.save()
        return redirect('supplier_list')

    return render(request, 'suppliers/add_supplier.html', {'form': form})


def delete_supplier(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    supplier.delete()
    return redirect('supplier_list')


# purchase management
@login_required
def purchase_list(request):
    purchases = Purchase.objects.all()
    return render(request, 'Purchase/purchase_list.html', {'purchases': purchases})


def add_purchase(request):
    form = PurchaseForm(request.POST or None)

    if form.is_valid():
        form.save()
        return redirect('purchase_list')

    return render(request, 'purchase/add_purchase.html', {'form': form})


def receive_purchase(request, pk):
    purchase = get_object_or_404(Purchase, pk=pk)

    if purchase.delivery_status != "Received":
        # ✅ Update tyre stock
        purchase.tyre.stock += purchase.quantity
        purchase.tyre.save()

        # Log the stock addition
        StockAdjustment.objects.create(
            tyre=purchase.tyre,
            quantity=purchase.quantity,  # positive = added
            reason=f"Received via Purchase {purchase.purchase_no}"
        )

        # Mark purchase as received
        purchase.delivery_status = "Received"
        purchase.save()
        messages.success(request, "Purchase received and stock updated.")

    else:
        messages.info(request, "Purchase already received.")

    return redirect('purchase_list')

def cancel_purchase(request, pk):
    purchase = get_object_or_404(Purchase, pk=pk)

    # Only allow cancel if still Pending
    if purchase.delivery_status == "Pending":
        purchase.delivery_status = "Cancelled"
        purchase.save()

    return redirect('purchase_list')


def mark_paid(request, pk):
    purchase = get_object_or_404(Purchase, pk=pk)
    purchase.payment_status = "Paid"
    purchase.save()
    return redirect('purchase_list')

@login_required
def purchase_list(request):
    status = request.GET.get('status')

    purchases = Purchase.objects.all()

    if status:
        purchases = purchases.filter(delivery_status=status)

    context = {
        'purchases': purchases
    }

    return render(request, 'purchase/purchase_list.html', context)


# invoice

def create_invoice(request):

    if request.method == "POST":
        form = InvoiceForm(request.POST)

        if form.is_valid():
            invoice = form.save()
            cache.delete('sales_report')
            cache.delete('customer_report')

            return redirect("invoice_detail", pk=invoice.id)

    else:
        form = InvoiceForm()

    return render(request, "invoices/create_invoice.html", {
        "form": form
    })



def invoice_detail(request, pk):
    invoice = Invoice.objects.select_related("customer").prefetch_related(
        "items__tyre",
        "items__service"
    ).get(pk=pk)
    items = invoice.items.all()

    if request.method == 'POST':
        form = InvoiceItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.invoice = invoice
            item.save()

            # Update total
            total = (
                    invoice.items.aggregate(
                        total=Sum(F("quantity") * F("price"))
                    )["total"] or 0
            )
            invoice.total_amount = total
            invoice.save()

            return redirect('invoice_list')
    else:
        form = InvoiceItemForm()

    return render(request, 'invoices/invoice_detail.html', {
        'invoice': invoice,
        'items': items,
        'form': form
    })

def add_invoice_item(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.status != "draft":
        return redirect('invoice_detail', pk=invoice.id)

    if request.method == "POST":
        form = InvoiceItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.invoice = invoice
            item.save()

            invoice.update_total()
            cache.delete('sales_report')
            cache.delete('customer_report')

            return redirect('invoice_detail', pk=invoice.id)
    else:
        form = InvoiceItemForm()

    return render(request, "invoices/add_item.html", {
        "form": form,
        "invoice": invoice
    })

@login_required
def invoice_list(request):
    query = request.GET.get('q')
    status = request.GET.get('status')

    invoices = (
        Invoice.objects
        .select_related("customer")
        .order_by("-invoice_date")
    )

    # SEARCH
    if query:
        invoices = invoices.filter(
            Q(invoice_number__icontains=query) |
            Q(customer__name__icontains=query)
        )

    # STATUS FILTER
    if status:
        invoices = invoices.filter(status=status)

    # PAGINATION (LAST STEP)
    paginator = Paginator(invoices, 20)
    page = request.GET.get("page")
    invoices = paginator.get_page(page)

    context = {
        'invoices': invoices,
        'query': query,
        'status': status,
    }

    return render(request, 'invoices/invoice_list.html', context)


from .forms import InvoiceForm, InvoiceItemFormSet



def edit_invoice(request, pk):

    invoice = get_object_or_404(Invoice, pk=pk)

    if request.method == "POST":
        form = InvoiceForm(request.POST, instance=invoice)

        if form.is_valid():
            form.save()
            return redirect("invoice_detail", pk=invoice.id)

    else:
        form = InvoiceForm(instance=invoice)

    return render(request, "invoices/edit_invoice.html", {
        "form": form,
        "invoice": invoice
    })
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from .models import Invoice

def mark_as_delivered(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.status in ["Completed", "Paid"]:
        messages.info(request, "Invoice already completed.")
        return redirect('invoice_detail', pk=pk)

    if not invoice.items.exists():
        messages.error(request, "Cannot deliver empty invoice.")
        return redirect('invoice_detail', pk=pk)

    # ✅ Check stock first
    for item in invoice.items.all():
        if item.item_type == 'tyre' and item.tyre:
            if item.tyre.stock < item.quantity:
                messages.error(request, f"Insufficient stock for {item.tyre}.")
                return redirect('invoice_detail', pk=pk)

    # ✅ Deduct stock and log adjustment
    for item in invoice.items.all():
        if item.item_type == 'tyre' and item.tyre:
            item.tyre.stock -= item.quantity
            item.tyre.save()

            # Log the sale in StockAdjustment
            StockAdjustment.objects.create(
                tyre=item.tyre,
                quantity=-item.quantity,  # negative = sold
                reason=f"Sold via Invoice #{invoice.id}"
            )

    # ✅ Mark invoice as completed
    invoice.status = Invoice.Status.COMPLETED
    invoice.stock_deducted = True
    invoice.save()
    
    cache.delete('customer_report')
    cache.delete('sales_report')
    messages.success(request, "Invoice marked as COMPLETED and stock deducted.")
    return redirect('invoice_detail', pk=pk)


def add_payment(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.status != "Completed":
        return redirect('invoice_detail', pk=pk)

    if request.method == "POST":
        amount = Decimal(request.POST.get('amount'))
        method = request.POST.get('method')

        Payment.objects.create(
            invoice=invoice,
            amount=amount,
            method=method
        )

        return redirect('invoice_detail', pk=pk)

    return render(request, 'invoices/add_payment.html', {'invoice': invoice})


def mark_as_sent(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.status == "draft":
        invoice.status = "completed"

        # Deduct stock only once
        if not invoice.stock_deducted:
            for item in invoice.items.all():
                item.tyre.quantity -= item.quantity
                item.tyre.save()
            invoice.stock_deducted = True

        invoice.save()
        messages.success(request, "Invoice marked as Delivered.")

    return redirect("invoice_detail", pk=pk)


def mark_as_paid(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.customer.customer_type == "government":
        if invoice.sign_status != "submitted":
            messages.error(request, "Invoice must be submitted before adding payment.")
            return redirect('invoice_detail', invoice.id)

    # 🚫 Prevent cancelled invoice payment
    if invoice.status == Invoice.Status.CANCELLED:
        messages.error(request, "Cancelled invoice cannot be paid.")
        return redirect("invoice_detail", pk=pk)

    due_amount = invoice.amount_due

    if due_amount <= Decimal("0.00"):
        messages.warning(request, "Invoice is already fully paid.")
        return redirect("invoice_detail", pk=pk)

    # Create full payment
    Payment.objects.create(
        invoice=invoice,
        amount=due_amount,
        method="Manual"
    )

    messages.success(request, f"Payment of ₹{due_amount} added successfully.")
    return redirect("invoice_detail", pk=pk)


def cancel_invoice(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.can_be_cancelled():
        invoice.status = "cancelled"
        messages.success(request, "Invoice marked as CANCELLED successfully.")
        invoice.save()

    return redirect("invoice_detail", pk=pk)

#report
def sales_report(request):

    cached_data = cache.get('sales_report')

    if not cached_data:

        today = now().date()

        # Today sales
        today_sales = (
            InvoiceItem.objects
            .filter(
                invoice__invoice_date__date=today,
                invoice__status="completed"
            )
            .aggregate(total=Sum(F('quantity') * F('price')))['total'] or 0
        )

        # Monthly sales
        monthly_sales = (
            InvoiceItem.objects
            .filter(
                invoice__invoice_date__month=today.month,
                invoice__status="completed"
            )
            .aggregate(total=Sum(F('quantity') * F('price')))['total'] or 0
        )

        invoices = (
            Invoice.objects
            .select_related('customer')
            .filter(status="completed")
            .order_by('-invoice_date')[:50]
        )

        cached_data = {
            'today_sales': today_sales,
            'monthly_sales': monthly_sales,
            'invoices': invoices
        }

        cache.set('sales_report', cached_data, 300)

    return render(request, 'reports/sales_report.html', cached_data)

from django.db.models import Sum, Count, Case, When, DecimalField

def customer_report(request):

    customers = cache.get('customer_report')

    if not customers:
        customers = (
            Invoice.objects
            .filter(status='completed')
            .values('customer__id', 'customer__name')
            .annotate(
                total_purchases=Count('id', distinct=True),
                tyre_spent=Sum(
                    Case(
                        When(items__item_type='tyre',
                             then=F('items__quantity') * F('items__price')),
                        default=0,
                        output_field=DecimalField()
                    )
                ),
                service_spent=Sum(
                    Case(
                        When(items__item_type='service',
                             then=F('items__quantity') * F('items__price')),
                        default=0,
                        output_field=DecimalField()
                    )
                ),
                total_spent=Sum(
                    F('items__quantity') * F('items__price'),
                    output_field=DecimalField()
                )
            )
            .order_by('-total_spent')
        )

        cache.set('customer_report', customers, 300)  # cache for 5 minutes

    return render(request, 'reports/customer_report.html', {'customers': customers})

def top_products_report(request):

    products = cache.get('top_products_report')

    if not products:
        products = (
            InvoiceItem.objects
            .filter(item_type='tyre', invoice__status='completed')
            .values('tyre__brand', 'tyre__size')
            .annotate(sold_qty=Sum('quantity'))
            .order_by('-sold_qty')[:10]
        )

        cache.set('top_products_report', products, 300)

    return render(request, 'reports/top_products_report.html', {'products': products})



from .services import (
    get_invoice_dataframe,
    predict_tyre_demand,
    predict_service_demand,
)

def predict(request):
    df = get_invoice_dataframe()

    tyre_preds = {}
    service_preds = {}

    if not df.empty:
        tyre_preds = predict_tyre_demand(df) or {}
        service_preds = predict_service_demand(df) or {}

    return JsonResponse({
        "tyres": tyre_preds,
        "services": service_preds
    })


def mark_invoice_signed(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)

    if request.method != "POST":
        return redirect("invoice_detail", pk=invoice.id)

    try:
        invoice.mark_as_signed()
        messages.success(request, "Invoice marked as Signed.")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("invoice_detail", pk=invoice.id)

def mark_invoice_submitted(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id)

    if request.method != "POST":
        return redirect("invoice_detail", pk=invoice.id)

    try:
        invoice.mark_as_submitted()
        messages.success(request, "Invoice marked as Submitted.")
    except Exception as e:
        messages.error(request, str(e))

    return redirect("invoice_detail", pk=invoice.id)

def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    vehicles = customer.vehicles.all()

    if request.method == 'POST':
        form = VehicleForm(request.POST)
        if form.is_valid():
            vehicle = form.save(commit=False)
            vehicle.customer = customer
            vehicle.save()
            messages.success(request, "Vehicle added successfully!")
            return redirect('customers')
    else:
        form = VehicleForm()

    return render(request, 'customer_detail.html', {
        'customer': customer,
        'vehicles': vehicles,
        'form': form
    })

def delete_vehicle(request, pk):
    vehicle = get_object_or_404(Vehicle, pk=pk)
    customer_id = vehicle.customer.id

    if request.method == 'POST':
        vehicle.delete()

    return redirect('customer_detail', pk=customer_id)

def load_vehicles(request):
    customer_id = request.GET.get('customer_id')
    vehicles = Vehicle.objects.filter(customer_id=customer_id)

    data = list(vehicles.values('id', 'vehicle_number'))
    return JsonResponse(data, safe=False)

def stock_history(request, pk):
    tyre = get_object_or_404(Tyre, pk=pk)
    adjustments = tyre.stockadjustment_set.all().order_by('-created_at')

    return render(request, 'partials/stock_history.html', {
        'tyre': tyre,
        'adjustments': adjustments
    })

@login_required
def record_payment(request, pk):

    invoice = get_object_or_404(
        Invoice,
        pk=pk
    )

    if request.method == "POST":

        form = PaymentForm(
            request.POST,
            invoice=invoice
        )

        if form.is_valid():
            payment = form.save(commit=False)
            payment.invoice = invoice
            payment.save()

            return redirect('invoice_detail', pk=invoice.pk)

    else:
        form = PaymentForm(invoice=invoice)

    return render(
        request,
        "invoices/record_payment.html",
        {
            "invoice": invoice,
            "form": form
        }
    )

@login_required
def toggle_gst(request, pk):

    invoice = get_object_or_404(Invoice, pk=pk)

    invoice.is_gst_applicable = not invoice.is_gst_applicable
    invoice.save()

    invoice.update_total()

    return redirect('invoice_detail', pk=invoice.pk)