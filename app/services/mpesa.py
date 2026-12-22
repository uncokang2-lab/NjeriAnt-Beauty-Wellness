import base64
from datetime import datetime

import requests
from flask import current_app


def get_mpesa_base_url():
    """Return the Daraja API URL for the selected environment."""
    environment = current_app.config.get(
        "MPESA_ENVIRONMENT", "sandbox"
    ).lower()

    if environment == "production":
        return "https://api.safaricom.co.ke"

    return "https://sandbox.safaricom.co.ke"


def get_access_token():
    """Obtain an OAuth access token from Safaricom Daraja."""
    consumer_key = current_app.config.get("MPESA_CONSUMER_KEY")
    consumer_secret = current_app.config.get("MPESA_CONSUMER_SECRET")

    if not consumer_key or not consumer_secret:
        raise ValueError(
            "M-Pesa Consumer Key and Consumer Secret are not configured."
        )

    url = (
        f"{get_mpesa_base_url()}"
        "/oauth/v1/generate?grant_type=client_credentials"
    )

    response = requests.get(
        url,
        auth=(consumer_key, consumer_secret),
        timeout=30
    )

    response.raise_for_status()

    data = response.json()
    access_token = data.get("access_token")

    if not access_token:
        raise ValueError("Safaricom did not return an access token.")

    return access_token


def normalize_mpesa_phone(phone):
    """Convert a Kenyan phone number into 254XXXXXXXXX format."""
    phone = str(phone).strip().replace(" ", "").replace("-", "")

    if phone.startswith("+254"):
        phone = phone[1:]
    elif phone.startswith("0"):
        phone = "254" + phone[1:]
    elif phone.startswith("7") or phone.startswith("1"):
        phone = "254" + phone

    if (
        len(phone) != 12
        or not phone.startswith("254")
        or not phone.isdigit()
    ):
        raise ValueError(
            "Enter a valid Kenyan M-Pesa phone number."
        )

    return phone


def generate_stk_password(shortcode, passkey, timestamp):
    """Generate the password required by Daraja STK endpoints."""
    password_string = f"{shortcode}{passkey}{timestamp}"

    return base64.b64encode(
        password_string.encode("utf-8")
    ).decode("utf-8")


def initiate_stk_push(
    phone,
    amount,
    account_reference,
    transaction_description="NjeriAnt Payment"
):
    """Send an M-Pesa STK Push request to a customer's phone."""

    shortcode = current_app.config.get("MPESA_SHORTCODE")
    passkey = current_app.config.get("MPESA_PASSKEY")
    callback_url = current_app.config.get("MPESA_CALLBACK_URL")

    if not shortcode or not passkey or not callback_url:
        raise ValueError(
            "M-Pesa shortcode, passkey and callback URL must be configured."
        )

    phone = normalize_mpesa_phone(phone)
    amount = int(amount)

    if amount < 1:
        raise ValueError("Payment amount must be at least KSh 1.")

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    password = generate_stk_password(
        shortcode,
        passkey,
        timestamp
    )

    access_token = get_access_token()

    url = (
        f"{get_mpesa_base_url()}"
        "/mpesa/stkpush/v1/processrequest"
    )

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone,
        "PartyB": shortcode,
        "PhoneNumber": phone,
        "CallBackURL": callback_url,
        "AccountReference": str(account_reference)[:12],
        "TransactionDesc": str(transaction_description)[:13]
    }

    response = requests.post(
        url,
        json=payload,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


def query_stk_push(checkout_request_id):
    """
    Ask Safaricom for the status of an existing STK Push transaction.

    A ResultCode of 0 means the queried transaction succeeded.
    It must still be matched against the correct local payment record.
    """

    shortcode = current_app.config.get("MPESA_SHORTCODE")
    passkey = current_app.config.get("MPESA_PASSKEY")

    if not shortcode or not passkey:
        raise ValueError(
            "M-Pesa shortcode and passkey must be configured."
        )

    if not checkout_request_id:
        raise ValueError("Checkout request ID is required.")

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    password = generate_stk_password(
        shortcode,
        passkey,
        timestamp
    )

    access_token = get_access_token()

    url = (
        f"{get_mpesa_base_url()}"
        "/mpesa/stkpushquery/v1/query"
    )

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "CheckoutRequestID": str(checkout_request_id)
    }

    response = requests.post(
        url,
        json=payload,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    return response.json()