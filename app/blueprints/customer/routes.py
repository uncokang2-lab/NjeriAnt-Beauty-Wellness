import os
import uuid
from datetime import datetime
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    request,
    flash,
    current_app
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models import (
    Appointment,
    Payment,
    User,
    Branch,
    Staff
)


customer_bp = Blueprint(
    "customer",
    __name__,
    url_prefix="/customer"
)


# =========================================================
# CUSTOMER SETTINGS
# =========================================================

SERVICE_MODES = {
    "In-Salon",
    "Home/Mobile"
}

REMINDER_CHANNELS = {
    "SMS",
    "WhatsApp",
    "Email"
}

ALLOWED_PROFILE_EXTENSIONS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
}

MAX_PROFILE_IMAGE_SIZE = 5 * 1024 * 1024


def customer_required():
    return current_user.is_authenticated and current_user.role == "customer"


def allowed_profile_image(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_PROFILE_EXTENSIONS
    )


# =========================================================
# CUSTOMER DASHBOARD
# =========================================================

@customer_bp.route("/dashboard")
@login_required
def dashboard():

    if not customer_required():
        flash(
            "You are not authorized to access the customer dashboard.",
            "danger"
        )
        return redirect(url_for("home"))

    all_appointments = Appointment.query.filter_by(
        customer_id=current_user.id
    ).order_by(
        Appointment.appointment_date.desc()
    ).all()

    today = datetime.now()

    upcoming_appointments = [
        appointment
        for appointment in all_appointments
        if appointment.status in ["Pending", "Approved"]
        and appointment.appointment_date >= today
    ]

    completed_appointments = [
        appointment
        for appointment in all_appointments
        if appointment.status == "Completed"
    ]

    total_bookings = len(all_appointments)

    upcoming_count = len(upcoming_appointments)

    completed_count = len(completed_appointments)

    pending_count = sum(
        1 for appointment in all_appointments
        if appointment.status == "Pending"
    )

    approved_count = sum(
        1 for appointment in all_appointments
        if appointment.status == "Approved"
    )

    rejected_count = sum(
        1 for appointment in all_appointments
        if appointment.status == "Rejected"
    )

    return render_template(
        "customer/dashboard.html",
        now=today,
        total_bookings=total_bookings,
        upcoming_count=upcoming_count,
        completed_count=completed_count,
        pending_count=pending_count,
        approved_count=approved_count,
        rejected_count=rejected_count,
        upcoming_appointments=upcoming_appointments,
        completed_appointments=completed_appointments,
        all_appointments=all_appointments
    )


# =========================================================
# CUSTOMER PAYMENTS
# =========================================================

@customer_bp.route("/payments")
@login_required
def payments():

    if not customer_required():
        flash(
            "You are not authorized to access payment records.",
            "danger"
        )
        return redirect(url_for("home"))

    payment_records = Payment.query.filter_by(
        customer_id=current_user.id
    ).order_by(
        Payment.created_at.desc()
    ).all()

    total_paid = sum(
        (
            payment.amount or 0
            for payment in payment_records
            if payment.status == "Completed"
        ),
        0
    )

    return render_template(
        "customer/payments.html",
        payments=payment_records,
        total_payments=len(payment_records),
        total_paid=total_paid
    )


# =========================================================
# CUSTOMER PROFILE
# =========================================================

@customer_bp.route(
    "/profile",
    methods=["GET", "POST"]
)
@login_required
def profile():

    if not customer_required():
        flash(
            "You are not authorized to access this profile.",
            "danger"
        )
        return redirect(url_for("home"))

    if request.method == "POST":

        full_name = request.form.get(
            "full_name", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        phone = request.form.get(
            "phone", ""
        ).strip()

        if not full_name or not email:
            flash(
                "Full name and email address are required.",
                "danger"
            )
            return redirect(url_for("customer.profile"))

        if "@" not in email or "." not in email:
            flash(
                "Please enter a valid email address.",
                "danger"
            )
            return redirect(url_for("customer.profile"))

        existing_user = User.query.filter(
            User.email == email,
            User.id != current_user.id
        ).first()

        if existing_user:
            flash(
                "That email address is already registered.",
                "danger"
            )
            return redirect(url_for("customer.profile"))

        try:
            current_user.full_name = full_name
            current_user.email = email
            current_user.phone = phone or None

            db.session.commit()

            flash(
                "Your personal information has been updated.",
                "success"
            )

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                "Customer profile update failed."
            )

            flash(
                "We could not update your profile. Please try again.",
                "danger"
            )

        return redirect(url_for("customer.profile"))

    branches = Branch.query.filter_by(
        is_active=True
    ).order_by(
        Branch.name.asc()
    ).all()

    staff_members = Staff.query.filter_by(
        is_available=True
    ).order_by(
        Staff.created_at.desc()
    ).all()

    return render_template(
        "customer/profile.html",
        user=current_user,
        branches=branches,
        staff_members=staff_members
    )


# =========================================================
# CUSTOMER PREFERENCES
# =========================================================

@customer_bp.route(
    "/profile/preferences",
    methods=["POST"]
)
@login_required
def update_preferences():

    if not customer_required():
        flash(
            "You are not authorized to update these preferences.",
            "danger"
        )
        return redirect(url_for("home"))

    try:

        # APPOINTMENT PREFERENCES

        if "preferred_service_mode" in request.form:

            service_mode = request.form.get(
                "preferred_service_mode", ""
            ).strip()

            if service_mode not in SERVICE_MODES:
                flash(
                    "Please select a valid appointment service mode.",
                    "danger"
                )
                return redirect(url_for("customer.profile"))

            current_user.preferred_service_mode = service_mode

        if "reminder_channel" in request.form:

            reminder_channel = request.form.get(
                "reminder_channel", ""
            ).strip()

            if reminder_channel not in REMINDER_CHANNELS:
                flash(
                    "Please select a valid reminder channel.",
                    "danger"
                )
                return redirect(url_for("customer.profile"))

            current_user.reminder_channel = reminder_channel

        # BRANCH PREFERENCE

        if "preferred_branch_id" in request.form:

            branch_value = request.form.get(
                "preferred_branch_id", ""
            ).strip()

            branch_id = int(branch_value) if branch_value else None

            if branch_id is not None:

                branch = Branch.query.filter_by(
                    id=branch_id,
                    is_active=True
                ).first()

                if not branch:
                    flash(
                        "The selected branch is unavailable.",
                        "danger"
                    )
                    return redirect(url_for("customer.profile"))

            current_user.preferred_branch_id = branch_id

        # STAFF PREFERENCE

        if "preferred_staff_id" in request.form:

            staff_value = request.form.get(
                "preferred_staff_id", ""
            ).strip()

            staff_id = int(staff_value) if staff_value else None

            if staff_id is not None:

                staff = Staff.query.filter_by(
                    id=staff_id,
                    is_available=True
                ).first()

                if not staff:
                    flash(
                        "The selected stylist or technician is unavailable.",
                        "danger"
                    )
                    return redirect(url_for("customer.profile"))

                if (
                    current_user.preferred_branch_id
                    and staff.branch_id != current_user.preferred_branch_id
                ):
                    flash(
                        "The selected stylist does not belong to your preferred branch.",
                        "danger"
                    )
                    return redirect(url_for("customer.profile"))

            current_user.preferred_staff_id = staff_id

        elif "preferred_branch_id" in request.form:

            existing_staff = current_user.preferred_staff

            if (
                existing_staff
                and current_user.preferred_branch_id
                and existing_staff.branch_id != current_user.preferred_branch_id
            ):
                current_user.preferred_staff_id = None

        # BEAUTY PROFILE

        beauty_fields = [
            "hair_type",
            "hair_preferences",
            "skin_preferences",
            "nail_preferences",
            "favourite_styles",
            "beauty_notes"
        ]

        for field in beauty_fields:

            if field in request.form:
                setattr(
                    current_user,
                    field,
                    request.form.get(field, "").strip() or None
                )

        # SAFETY INFORMATION

        safety_fields = [
            "allergies",
            "sensitivities"
        ]

        for field in safety_fields:

            if field in request.form:
                setattr(
                    current_user,
                    field,
                    request.form.get(field, "").strip() or None
                )

        # COMFORT AND ACCESSIBILITY

        comfort_fields = [
            "accessibility_notes",
            "comfort_preferences"
        ]

        for field in comfort_fields:

            if field in request.form:
                setattr(
                    current_user,
                    field,
                    request.form.get(field, "").strip() or None
                )

        db.session.commit()

        flash(
            "Your preferences have been saved successfully.",
            "success"
        )

    except ValueError:

        db.session.rollback()

        flash(
            "Please select valid branch and stylist options.",
            "danger"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Customer preferences update failed."
        )

        flash(
            "We could not save your preferences. Please try again.",
            "danger"
        )

    return redirect(url_for("customer.profile"))


# =========================================================
# CUSTOMER PROFILE PICTURE UPLOAD
# =========================================================

@customer_bp.route(
    "/profile/upload-picture",
    methods=["POST"]
)
@login_required
def upload_profile_picture():

    if not customer_required():
        flash(
            "You are not authorized to update this profile.",
            "danger"
        )
        return redirect(url_for("home"))

    image = request.files.get("profile_image")

    if not image or not image.filename:
        flash(
            "Please choose an image first.",
            "warning"
        )
        return redirect(url_for("customer.profile"))

    original_filename = secure_filename(image.filename)

    if not allowed_profile_image(original_filename):
        flash(
            "Only JPG, JPEG, PNG and WEBP images are allowed.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    extension = original_filename.rsplit(".", 1)[1].lower()

    if not image.mimetype or not image.mimetype.startswith("image/"):
        flash(
            "The selected file does not appear to be an image.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    image_data = image.stream.read(
        MAX_PROFILE_IMAGE_SIZE + 1
    )

    if len(image_data) > MAX_PROFILE_IMAGE_SIZE:
        flash(
            "Your profile picture must be 5 MB or smaller.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    if not image_data:
        flash(
            "The selected image is empty.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    filename = f"{uuid.uuid4().hex}.{extension}"

    upload_folder = os.path.join(
        current_app.root_path,
        "static",
        "profile_pictures"
    )

    os.makedirs(
        upload_folder,
        exist_ok=True
    )

    file_path = os.path.join(
        upload_folder,
        filename
    )

    try:

        with open(file_path, "wb") as destination:
            destination.write(image_data)

        current_user.profile_image = filename

        db.session.commit()

        flash(
            "Your profile picture has been updated successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        current_app.logger.exception(
            "Profile picture upload failed."
        )

        flash(
            "We could not upload your profile picture. Please try again.",
            "danger"
        )

    return redirect(url_for("customer.profile"))

# =========================================================
# CUSTOMER PROFILE PICTURE REMOVAL
# =========================================================

@customer_bp.route(
    "/profile/remove-picture",
    methods=["POST"]
)
@login_required
def remove_profile_picture():

    if not customer_required():
        flash(
            "You are not authorized to update this profile.",
            "danger"
        )
        return redirect(url_for("home"))

    old_filename = current_user.profile_image

    if not old_filename:
        flash(
            "You do not have a profile picture to remove.",
            "warning"
        )
        return redirect(url_for("customer.profile"))

    try:

        # Remove the picture reference from the database
        current_user.profile_image = None

        db.session.commit()

        # Delete the old image from the uploads folder
        safe_filename = os.path.basename(old_filename)

        image_path = os.path.join(
            current_app.root_path,
            "static",
            "profile_pictures",
            safe_filename
        )

        if os.path.isfile(image_path):
            os.remove(image_path)

        flash(
            "Your profile picture has been removed successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Profile picture removal failed."
        )

        flash(
            "We could not remove your profile picture. Please try again.",
            "danger"
        )

    return redirect(url_for("customer.profile"))

# =========================================================
# CUSTOMER CHANGE PASSWORD
# =========================================================

@customer_bp.route(
    "/profile/change-password",
    methods=["POST"]
)
@login_required
def change_password():

    if not customer_required():
        flash(
            "You are not authorized to change this password.",
            "danger"
        )
        return redirect(url_for("home"))

    current_password = request.form.get(
        "current_password", ""
    )

    new_password = request.form.get(
        "new_password", ""
    )

    confirm_password = request.form.get(
        "confirm_password", ""
    )

    if not current_password or not new_password or not confirm_password:
        flash(
            "Please complete all password fields.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    if not current_user.check_password(current_password):
        flash(
            "Your current password is incorrect.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    if len(new_password) < 8:
        flash(
            "Your new password must contain at least 8 characters.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    if new_password != confirm_password:
        flash(
            "Your new passwords do not match.",
            "danger"
        )
        return redirect(url_for("customer.profile"))

    try:

        current_user.set_password(new_password)

        db.session.commit()

        flash(
            "Your password has been changed successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Customer password change failed."
        )

        flash(
            "We could not change your password. Please try again.",
            "danger"
        )

    return redirect(url_for("customer.profile"))
# =========================================================
# CUSTOMER CANCEL APPOINTMENT
# =========================================================

@customer_bp.route(
    "/appointments/<int:appointment_id>/cancel",
    methods=["POST"]
)
@login_required
def cancel_appointment(appointment_id):

    if not customer_required():
        flash(
            "You are not authorized to cancel appointments.",
            "danger"
        )
        return redirect(url_for("home"))

    appointment = Appointment.query.filter_by(
        id=appointment_id,
        customer_id=current_user.id
    ).first_or_404()

    if appointment.status not in ["Pending", "Approved"]:
        flash(
            "This appointment can no longer be cancelled.",
            "warning"
        )
        return redirect(url_for("customer.dashboard"))

    if appointment.appointment_date <= datetime.now():
        flash(
            "You cannot cancel an appointment whose scheduled time has passed.",
            "warning"
        )
        return redirect(url_for("customer.dashboard"))

    try:
        appointment.status = "Cancelled"

        db.session.commit()

        flash(
            "Your appointment has been cancelled successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Customer appointment cancellation failed."
        )

        flash(
            "We could not cancel your appointment. Please try again.",
            "danger"
        )

    return redirect(url_for("customer.dashboard"))