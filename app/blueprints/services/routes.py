from flask import Blueprint, render_template
from app.models import Service


services_bp = Blueprint(
    "services",
    __name__,
    url_prefix="/services"
)


@services_bp.route("/")
def list_services():

    services = Service.query.filter_by(
        is_active=True
    ).order_by(
        Service.category,
        Service.name
    ).all()

    return render_template(
        "services/list.html",
        services=services
    )


@services_bp.route("/<int:service_id>")
def service_detail(service_id):

    service = Service.query.filter_by(
        id=service_id,
        is_active=True
    ).first_or_404()

    return render_template(
        "services/detail.html",
        service=service
    )