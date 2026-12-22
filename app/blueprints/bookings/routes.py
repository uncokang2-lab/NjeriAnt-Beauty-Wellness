import secrets

from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    session
)

from flask_login import login_required, current_user

from app import db
from app.models import Service, Appointment, Staff, User, Payment

from app.services.mpesa import (
    initiate_stk_push,
    normalize_mpesa_phone
)



bookings_bp = Blueprint(
    "bookings",
    __name__,
    url_prefix="/bookings"
)


@bookings_bp.route("/new/<int:service_id>", methods=["GET", "POST"])
@login_required
def create_booking(service_id):

    if current_user.role != "customer":
        flash("Only customers can book appointments.", "danger")
        return redirect(url_for("home"))

    service = Service.query.filter_by(
        id=service_id,
        is_active=True
    ).first_or_404()

    token_key = f"booking_token_{service.id}"

    if token_key not in session:
        session[token_key] = secrets.token_urlsafe(32)

    booking_token = session[token_key]

    today = date.today().isoformat()

    staff_members = Staff.query.join(
        User, Staff.user_id == User.id
    ).filter(
        Staff.branch_id == service.branch_id,
        Staff.is_available.is_(True),
        User.is_active.is_(True)
    ).order_by(User.full_name.asc()).all()

    if request.method == "POST":

        submitted_token = request.form.get(
            "booking_token", ""
        ).strip()

        # Check whether this submission already created a payment.
        if submitted_token:
            existing_payment = Payment.query.filter_by(
                transaction_reference=submitted_token
            ).first()

            if existing_payment:
                session.pop(token_key, None)

                flash(
                    "This booking has already been submitted. "
                    "Please check your dashboard.",
                    "info"
                )

                return redirect(url_for("customer.dashboard"))

        if not submitted_token or submitted_token != booking_token:
            flash(
                "Your booking form has expired. Please try again.",
                "warning"
            )

            return redirect(
                url_for(
                    "bookings.create_booking",
                    service_id=service.id
                )
            )

        appointment_date = request.form.get(
            "appointment_date", ""
        ).strip()

        appointment_time = request.form.get(
            "appointment_time", ""
        ).strip()

        staff_id = request.form.get(
            "staff_id", ""
        ).strip()

        notes = request.form.get("notes", "").strip()

        payment_type = request.form.get(
            "payment_type", "Deposit"
        ).strip()

        payer_phone = request.form.get(
            "payer_phone", ""
        ).strip()

        if not appointment_date or not appointment_time:
            flash(
                "Please select your appointment date and time.",
                "danger"
            )

        elif payment_type not in ["Deposit", "Full Payment"]:
            flash("Please select a valid payment option.", "danger")

        else:
            try:
                booking_datetime = datetime.strptime(
                    f"{appointment_date} {appointment_time}",
                    "%Y-%m-%d %H:%M"
                )

                if booking_datetime <= datetime.now():
                    flash(
                        "Please choose a future appointment date and time.",
                        "danger"
                    )

                else:
                    # Validate the M-Pesa phone number.
                    normalized_phone = normalize_mpesa_phone(
                        payer_phone
                    )

                    # Calculate payment amounts on the server.
                    service_price = Decimal(str(service.price))

                    total_amount = service_price.quantize(
                        Decimal("1"),
                        rounding=ROUND_HALF_UP
                    )

                    if payment_type == "Deposit":
                        payment_amount = (
                            service_price * Decimal("0.30")
                        ).quantize(
                            Decimal("1"),
                            rounding=ROUND_HALF_UP
                        )
                    else:
                        payment_amount = total_amount

                    if payment_amount < 1:
                        flash(
                            "The payment amount must be at least KSh 1.",
                            "danger"
                        )

                    else:
                        end_time = booking_datetime + timedelta(
                            minutes=service.duration_minutes
                        )

                        # Prevent customer double-booking.
                        customer_conflict = Appointment.query.filter(
                            Appointment.customer_id == current_user.id,
                            Appointment.status.notin_(
                                ["Cancelled", "Canceled", "Rejected"]
                            ),
                            Appointment.appointment_date < end_time,
                            Appointment.end_time > booking_datetime
                        ).first()

                        if customer_conflict:
                            flash(
                                "You already have an appointment during "
                                "that time. Please choose another time.",
                                "warning"
                            )

                        else:
                            selected_staff = None

                            # Customer selected a specific worker.
                            if staff_id:
                                try:
                                    selected_staff_id = int(staff_id)
                                except ValueError:
                                    selected_staff_id = None

                                selected_staff = next(
                                    (
                                        member for member in staff_members
                                        if member.id == selected_staff_id
                                    ),
                                    None
                                )

                                if not selected_staff:
                                    flash(
                                        "The selected stylist is unavailable. "
                                        "Please choose another worker.",
                                        "danger"
                                    )

                                else:
                                    staff_conflict = Appointment.query.filter(
                                        Appointment.staff_id == selected_staff.id,
                                        Appointment.status.notin_(
                                            ["Cancelled", "Canceled", "Rejected"]
                                        ),
                                        Appointment.appointment_date < end_time,
                                        Appointment.end_time > booking_datetime
                                    ).first()

                                    if staff_conflict:
                                        selected_staff = None

                                        flash(
                                            "This stylist already has an "
                                            "appointment at that time. "
                                            "Please choose another worker.",
                                            "warning"
                                        )

                            # Customer selected Any Available Stylist.
                            else:
                                for member in staff_members:

                                    staff_conflict = Appointment.query.filter(
                                        Appointment.staff_id == member.id,
                                        Appointment.status.notin_(
                                            ["Cancelled", "Canceled", "Rejected"]
                                        ),
                                        Appointment.appointment_date < end_time,
                                        Appointment.end_time > booking_datetime
                                    ).first()

                                    if not staff_conflict:
                                        selected_staff = member
                                        break

                                if not selected_staff:
                                    flash(
                                        "No available stylist was found "
                                        "for that time. Please choose "
                                        "another time.",
                                        "warning"
                                    )

                            # Create appointment and payment records.
                            if selected_staff:

                                try:
                                    appointment = Appointment(
                                        customer_id=current_user.id,
                                        branch_id=service.branch_id,
                                        service_id=service.id,
                                        service_price=service.price,
                                        staff_id=selected_staff.id,
                                        appointment_date=booking_datetime,
                                        end_time=end_time,
                                        status="Pending",
                                        notes=notes or None
                                    )

                                    db.session.add(appointment)
                                    db.session.flush()

                                    payment = Payment(
                                        transaction_reference=booking_token,
                                        appointment_id=appointment.id,
                                        customer_id=current_user.id,
                                        branch_id=service.branch_id,
                                        amount=payment_amount,
                                        payment_method="M-Pesa",
                                        payment_type=payment_type,
                                        status="Pending",
                                        payer_phone=normalized_phone,
                                        notes="Awaiting M-Pesa STK Push."
                                    )

                                    db.session.add(payment)
                                    db.session.commit()

                                except Exception:
                                    db.session.rollback()

                                    flash(
                                        "We could not save your booking. "
                                        "Please try again.",
                                        "danger"
                                    )

                                    return redirect(
                                        url_for(
                                            "bookings.create_booking",
                                            service_id=service.id
                                        )
                                    )

                                # Initiate STK Push after saving the records.
                                try:
                                    stk_response = initiate_stk_push(
                                        phone=normalized_phone,
                                        amount=int(payment_amount),
                                        account_reference=f"NA{payment.id}",
                                        transaction_description="NjeriAnt Booking"
                                    )

                                    response_code = str(
                                        stk_response.get("ResponseCode", "")
                                    )

                                    checkout_id = stk_response.get(
                                        "CheckoutRequestID"
                                    )

                                    merchant_id = stk_response.get(
                                        "MerchantRequestID"
                                    )

                                    if (
                                        response_code == "0"
                                        and checkout_id
                                        and merchant_id
                                    ):
                                        payment.provider_checkout_request_id = (
                                            checkout_id
                                        )

                                        payment.provider_merchant_request_id = (
                                            merchant_id
                                        )

                                        payment.provider_result_description = (
                                            stk_response.get(
                                                "CustomerMessage",
                                                "STK Push sent successfully."
                                            )
                                        )

                                        db.session.commit()

                                        session.pop(token_key, None)

                                        flash(
                                            "Your booking has been saved. "
                                            "Check your phone and enter your "
                                            "M-Pesa PIN to complete payment.",
                                            "success"
                                        )

                                    else:
                                        payment.status = "Failed"

                                        payment.provider_result_description = (
                                            stk_response.get(
                                                "errorMessage",
                                                stk_response.get(
                                                    "ResponseDescription",
                                                    "Safaricom rejected the "
                                                    "STK Push request."
                                                )
                                            )
                                        )

                                        db.session.commit()

                                        flash(
                                            "The M-Pesa request was rejected. "
                                            "Your appointment is saved, but "
                                            "payment has not been completed.",
                                            "danger"
                                        )

                                except Exception:
                                    db.session.rollback()

                                    payment = db.session.get(
                                        Payment, payment.id
                                    )

                                    if payment:
                                        payment.provider_result_description = (
                                            "The STK Push request could not be "
                                            "confirmed. Payment status remains "
                                            "Pending until verified."
                                        )
                                        db.session.commit()

                                    flash(
                                        "We could not confirm the M-Pesa "
                                        "request. Check your phone and payment "
                                        "status before trying again.",
                                        "warning"
                                    )

                                return redirect(
                                    url_for("customer.dashboard")
                                )

            except ValueError as error:
                flash(str(error), "danger")

    return render_template(
        "bookings/create.html",
        service=service,
        today=today,
        staff_members=staff_members,
        booking_token=booking_token
    )