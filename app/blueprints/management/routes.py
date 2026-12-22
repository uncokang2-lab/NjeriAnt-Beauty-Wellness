from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash
)

from flask_login import login_required, current_user

from app import db
from app.models import Appointment, Staff


management_bp = Blueprint(
    "management",
    __name__,
    url_prefix="/management"
)


def management_required():
    """Allow only administrators and staff."""

    if current_user.role not in ["staff", "admin"]:
        flash(
            "You are not authorized to access salon management.",
            "danger"
        )
        return False

    return True


def get_staff_profile():
    """Retrieve the logged-in staff member's profile."""

    return Staff.query.filter_by(
        user_id=current_user.id
    ).first()


def get_authorized_appointment(appointment_id):
    """Ensure staff can only access their assigned appointments."""

    appointment = Appointment.query.get_or_404(appointment_id)

    if current_user.role == "staff":
        staff = get_staff_profile()

        if not staff or appointment.staff_id != staff.id:
            flash(
                "You are not authorized to manage this appointment.",
                "danger"
            )
            return None

    return appointment


@management_bp.route("/appointments")
@login_required
def appointments():

    if not management_required():
        return redirect(url_for("home"))

    query = Appointment.query

    if current_user.role == "staff":

        staff = get_staff_profile()

        if not staff:
            flash(
                "Your staff profile has not been configured.",
                "warning"
            )
            appointments_list = []

        else:
            appointments_list = query.filter_by(
                staff_id=staff.id
            ).order_by(
                Appointment.appointment_date.asc()
            ).all()

    else:
        appointments_list = query.order_by(
            Appointment.appointment_date.asc()
        ).all()

    return render_template(
        "management/appointments.html",
        appointments=appointments_list
    )


@management_bp.route(
    "/appointments/<int:appointment_id>/approve",
    methods=["POST"]
)
@login_required
def approve_appointment(appointment_id):

    if current_user.role != "admin":
        flash(
            "Only administrators can approve appointments.",
            "danger"
        )
        return redirect(url_for("home"))

    appointment = get_authorized_appointment(appointment_id)

    if not appointment:
        return redirect(url_for("management.appointments"))

    if appointment.status != "Pending":
        flash(
            "Only pending appointments can be approved.",
            "warning"
        )
        return redirect(url_for("management.appointments"))

    appointment.status = "Approved"

    try:
        db.session.commit()

        flash(
            f"Appointment #{appointment.id} approved successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to approve appointment. Please try again.",
            "danger"
        )

    return redirect(url_for("management.appointments"))


@management_bp.route(
    "/appointments/<int:appointment_id>/reject",
    methods=["POST"]
)
@login_required
def reject_appointment(appointment_id):

    if current_user.role != "admin":
        flash(
            "Only administrators can reject appointments.",
            "danger"
        )
        return redirect(url_for("home"))

    appointment = get_authorized_appointment(appointment_id)

    if not appointment:
        return redirect(url_for("management.appointments"))

    if appointment.status != "Pending":
        flash(
            "Only pending appointments can be rejected.",
            "warning"
        )
        return redirect(url_for("management.appointments"))

    appointment.status = "Rejected"

    try:
        db.session.commit()

        flash(
            f"Appointment #{appointment.id} rejected.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to reject appointment. Please try again.",
            "danger"
        )

    return redirect(url_for("management.appointments"))


@management_bp.route(
    "/appointments/<int:appointment_id>/complete",
    methods=["POST"]
)
@login_required
def complete_appointment(appointment_id):

    if not management_required():
        return redirect(url_for("home"))

    appointment = get_authorized_appointment(appointment_id)

    if not appointment:
        return redirect(url_for("management.appointments"))

    if appointment.status != "Approved":
        flash(
            "Only approved appointments can be marked as completed.",
            "warning"
        )
        return redirect(url_for("management.appointments"))

    appointment.status = "Completed"

    try:
        db.session.commit()

        flash(
            f"Appointment #{appointment.id} marked as completed.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to update appointment. Please try again.",
            "danger"
        )

    return redirect(url_for("management.appointments"))