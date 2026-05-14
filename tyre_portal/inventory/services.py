import pandas as pd
from .models import InvoiceItem
from datetime import timedelta
from django.utils import timezone

def get_invoice_dataframe():
    data = []
    items = InvoiceItem.objects.select_related('invoice', 'tyre', 'service').all()

    for item in items:
        data.append({
            'date': item.invoice.invoice_date,
            'tyre': f"{item.tyre.brand} {item.tyre.size}" if item.tyre else None,
            'service': item.service.name if item.service else None,
            'quantity': item.quantity
        })

    df = pd.DataFrame(data)

    # ✅ Ensure columns always exist (important safety)
    for col in ['date', 'tyre', 'service', 'quantity']:
        if col not in df.columns:
            df[col] = None

    return df

def predict_tyre_demand(df):
    print("COLUMNS:", df.columns)
    predictions = {}

    df['date'] = pd.to_datetime(df['date'])
    df_tyres = df[df['tyre'].notnull()].copy()

    last_14_days = timezone.now() - timedelta(days=14)
    df_tyres = df_tyres[df_tyres['date'] >= pd.to_datetime(last_14_days)]

    for tyre in df_tyres['tyre'].unique():
        tyre_data = df_tyres[df_tyres['tyre'] == tyre]
        total_sales = tyre_data['quantity'].sum()

        avg_per_day = total_sales / 14 if total_sales > 0 else 0
        prediction = avg_per_day * 7

        # ✅ safety buffer
        prediction *= 1.1

        # ✅ minimum protection
        prediction = max(prediction, total_sales * 0.6)

        predictions[tyre] = int(round(prediction))

    return predictions


def predict_service_demand(df):
    predictions = {}

    df['date'] = pd.to_datetime(df['date'])
    df_services = df[df['service'].notnull()].copy()

    last_14_days = timezone.now() - timedelta(days=14)
    df_services = df_services[df_services['date'] >= pd.to_datetime(last_14_days)]

    for service in df_services['service'].unique():
        service_data = df_services[df_services['service'] == service]

        total_services = service_data['quantity'].sum()

        avg_per_day = total_services / 14 if total_services > 0 else 0
        prediction = avg_per_day * 7

        last_7_days = timezone.now() - timedelta(days=7)
        recent_services = service_data[service_data['date'] >= pd.to_datetime(last_7_days)]['quantity'].sum()

        # apply boost ONLY if recent demand is high
        if recent_services > (total_services / 2):
            prediction *= 1.1

        predictions [service]= int(round(prediction))

    return predictions

