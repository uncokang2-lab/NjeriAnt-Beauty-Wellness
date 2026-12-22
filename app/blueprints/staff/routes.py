from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from app.models import Staff, Appointment


staff_bp = Blueprint(
    "staff",
    __name__,
    url_prefix="/staff"
)


@staff_bp.route("/dashboard")
@login_required
def dashboard():

    if current_user.role != "staff":
        flash("You are not authorized to access the staff dashboard.", "danger")
        return redirect(url_for("home"))

    staff_member = Staff.query.filter_by(
        user_id=current_user.id
    ).first()

    if not staff_member:
        flash("Your staff profile has not been configured.", "warning")
        return redirect(url_for("home"))

    appointments = Appointment.query.filter_by(
        staff_id=staff_member.id
    ).order_by(
        Appointment.appointment_date.asc()
    ).all()

    now = datetime.now()

    upcoming_appointments = [
        appointment for appointment in appointments
        if appointment.appointment_date >= now
        and appointment.status in ["Pending", "Approved"]
    ]

    total_appointments = len(appointments)

    upcoming_count = len(upcoming_appointments)

    pending_count = sum(
        1 for appointment in appointments
        if appointment.status == "Pending"
    )

    completed_count = sum(
        1 for appointment in appointments
        if appointment.status == "Completed"
    )

    return render_template(
        "staff/dashboard.html",
        staff_member=staff_member,
        appointments=appointments,
        upcoming_appointments=upcoming_appointments,
        total_appointments=total_appointments,
        upcoming_count=upcoming_count,
        pending_count=pending_count,
        completed_count=completed_count
    )