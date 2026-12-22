from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

from flask import Blueprint, request, jsonify, current_app

from app import db
from app.models import Payment

from app.services.mpesa import (
    query_stk_push,
    normalize_mpesa_phone
)


payments_bp = Blueprint(
    "payments",
    __name__,
    url_prefix="/payments"
)


def acknowledge_mpesa():
    """Return the acknowledgement expected by Safaricom."""
    return jsonify({
        "ResultCode": 0,
        "ResultDesc": "Accepted"
    }), 200


@payments_bp.route("/callback", methods=["POST"])
def mpesa_callback():
    """Receive and independently verify M-Pesa STK Push callbacks."""

    try:
        data = request.get_json(silent=True) or {}

        callback = (
            data.get("Body", {})
            .get("stkCallback", {})
        )

        if not callback:
            current_app.logger.warning(
                "Invalid M-Pesa callback received."
            )
            return acknowledge_mpesa()

        checkout_id = callback.get("CheckoutRequestID")
        merchant_id = callback.get("MerchantRequestID")
        callback_result = callback.get("ResultCode")
        result_description = callback.get("ResultDesc", "")

        if not checkout_id or callback_result is None:
            current_app.logger.warning(
                "Incomplete M-Pesa callback received."
            )
            return acknowledge_mpesa()

        # Find the payment associated with this STK request.
        payment = Payment.query.filter_by(
            provider_checkout_request_id=checkout_id
        ).first()

        if payment is None:
            current_app.logger.warning(
                "No payment found for checkout ID: %s",
                checkout_id
            )
            return acknowledge_mpesa()

        if payment.status == "Completed":
            return acknowledge_mpesa()

        # Check the callback merchant ID against our saved request.
        if (
            payment.provider_merchant_request_id
            and merchant_id != payment.provider_merchant_request_id
        ):
            current_app.logger.error(
                "Merchant request ID mismatch for payment %s.",
                payment.id
            )
            return acknowledge_mpesa()

        # Independently ask Safaricom for the transaction result.
        try:
            verification = query_stk_push(checkout_id)

        except Exception:
            current_app.logger.exception(
                "Safaricom STK verification failed for payment %s.",
                payment.id
            )
            return acknowledge_mpesa()

        verified_checkout_id = verification.get(
            "CheckoutRequestID"
        )

        verified_merchant_id = verification.get(
            "MerchantRequestID"
        )

        verified_result = verification.get("ResultCode")

        # Do not trust a response for a different transaction.
        if str(verified_checkout_id) != str(checkout_id):
            current_app.logger.error(
                "Safaricom returned a different checkout ID."
            )
            return acknowledge_mpesa()

        if (
            payment.provider_merchant_request_id
            and str(verified_merchant_id)
            != str(payment.provider_merchant_request_id)
        ):
            current_app.logger.error(
                "Safaricom merchant ID verification failed."
            )
            return acknowledge_mpesa()

        # The callback and Safaricom query must agree.
        if (
            verified_result is None
            or str(verified_result) != str(callback_result)
        ):
            current_app.logger.warning(
                "Callback and Safaricom results do not match "
                "for payment %s.",
                payment.id
            )
            return acknowledge_mpesa()

        # Lock and reload the payment before changing its status.
        payment = Payment.query.filter_by(
            id=payment.id
        ).with_for_update().first()

        if payment is None or payment.status == "Completed":
            db.session.rollback()
            return acknowledge_mpesa()

        payment.provider_result_code = str(verified_result)
        payment.provider_result_description = str(
            verification.get("ResultDesc", result_description)
        )

        # A verified non-zero result means the payment failed.
        if str(verified_result) != "0":
            payment.status = "Failed"
            db.session.commit()

            current_app.logger.info(
                "M-Pesa payment %s failed: %s",
                payment.id,
                payment.provider_result_description
            )

            return acknowledge_mpesa()

        # A successful result must include callback transaction details.
        metadata = (
            callback.get("CallbackMetadata", {})
            .get("Item", [])
        )

        details = {
            item.get("Name"): item.get("Value")
            for item in metadata
            if isinstance(item, dict) and item.get("Name")
        }

        receipt = details.get("MpesaReceiptNumber")
        received_amount = details.get("Amount")
        received_phone = details.get("PhoneNumber")

        if (
            not receipt
            or received_amount is None
            or received_phone is None
        ):
            current_app.logger.error(
                "Payment %s is missing callback transaction details.",
                payment.id
            )
            db.session.rollback()
            return acknowledge_mpesa()

        # Verify the amount.
        try:
            actual_amount = Decimal(str(received_amount))
            expected_amount = Decimal(str(payment.amount))

        except (InvalidOperation, TypeError, ValueError):
            db.session.rollback()
            return acknowledge_mpesa()

        if actual_amount != expected_amount:
            current_app.logger.error(
                "Amount mismatch for payment %s.",
                payment.id
            )
            db.session.rollback()
            return acknowledge_mpesa()

        # Verify the phone number.
        try:
            actual_phone = normalize_mpesa_phone(received_phone)
            expected_phone = normalize_mpesa_phone(
                payment.payer_phone
            )

        except (ValueError, TypeError):
            db.session.rollback()
            return acknowledge_mpesa()

        if actual_phone != expected_phone:
            current_app.logger.error(
                "Phone number mismatch for payment %s.",
                payment.id
            )
            db.session.rollback()
            return acknowledge_mpesa()

        # Ensure the receipt has not already been used.
        existing_receipt = Payment.query.filter(
            Payment.provider_receipt_number == str(receipt),
            Payment.id != payment.id
        ).first()

        if existing_receipt:
            current_app.logger.error(
                "Duplicate M-Pesa receipt: %s",
                receipt
            )
            db.session.rollback()
            return acknowledge_mpesa()

        # Record the verified transaction.
        payment.provider_receipt_number = str(receipt)
        payment.payer_phone = actual_phone
        payment.status = "Completed"

        payment.paid_at = datetime.now(timezone.utc)
        payment.verified_at = datetime.now(timezone.utc)

        db.session.commit()

        current_app.logger.info(
            "Verified M-Pesa payment %s completed successfully.",
            payment.id
        )

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Error processing M-Pesa callback."
        )

    return acknowledge_mpesa()