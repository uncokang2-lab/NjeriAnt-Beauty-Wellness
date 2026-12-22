from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request
)

from flask_login import login_required, current_user

from app import db
from app.models import (
    User,
    Staff,
    Appointment,
    Branch,
    Product
)


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin"
)


# =========================================================
# ADMIN ACCESS CONTROL
# =========================================================

def admin_required():

    if current_user.role != "admin":
        flash(
            "You are not authorized to access this page.",
            "danger"
        )
        return False

    return True


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@admin_bp.route("/")
@login_required
def dashboard():

    if not admin_required():
        return redirect(url_for("home"))

    total_customers = User.query.filter_by(
        role="customer"
    ).count()

    total_staff = Staff.query.count()

    total_appointments = Appointment.query.count()

    pending_appointments = Appointment.query.filter_by(
        status="Pending"
    ).count()

    return render_template(
        "admin/dashboard.html",
        total_customers=total_customers,
        total_staff=total_staff,
        total_appointments=total_appointments,
        pending_appointments=pending_appointments
    )


# =========================================================
# CUSTOMER MANAGEMENT
# =========================================================

@admin_bp.route("/customers")
@login_required
def customers():

    if not admin_required():
        return redirect(url_for("home"))

    customers_list = User.query.filter_by(
        role="customer"
    ).order_by(
        User.created_at.desc()
    ).all()

    return render_template(
        "admin/customers.html",
        customers=customers_list
    )


# =========================================================
# STAFF MANAGEMENT
# =========================================================

@admin_bp.route("/staff", methods=["GET", "POST"])
@login_required
def staff():

    if not admin_required():
        return redirect(url_for("home"))

    branches = Branch.query.filter_by(
        is_active=True
    ).order_by(
        Branch.name.asc()
    ).all()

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

        password = request.form.get(
            "password", ""
        )

        position = request.form.get(
            "position", ""
        ).strip()

        branch_id = request.form.get(
            "branch_id", ""
        ).strip()

        bio = request.form.get(
            "bio", ""
        ).strip()

        if not all([
            full_name,
            email,
            password,
            position,
            branch_id
        ]):

            flash(
                "Please complete all required staff fields.",
                "danger"
            )

        elif len(password) < 8:

            flash(
                "Staff password must contain at least 8 characters.",
                "danger"
            )

        elif "@" not in email or "." not in email:

            flash(
                "Please provide a valid email address.",
                "danger"
            )

        else:

            try:
                selected_branch_id = int(branch_id)

            except ValueError:
                selected_branch_id = None

            if not selected_branch_id:

                flash(
                    "Please select a valid branch.",
                    "danger"
                )

            else:

                existing_user = User.query.filter_by(
                    email=email
                ).first()

                selected_branch = Branch.query.filter_by(
                    id=selected_branch_id,
                    is_active=True
                ).first()

                if existing_user:

                    flash(
                        "An account with this email already exists.",
                        "danger"
                    )

                elif not selected_branch:

                    flash(
                        "The selected branch is unavailable.",
                        "danger"
                    )

                else:

                    try:

                        new_user = User(
                            full_name=full_name,
                            email=email,
                            phone=phone or None,
                            role="staff",
                            is_active=True
                        )

                        new_user.set_password(password)

                        db.session.add(new_user)
                        db.session.flush()

                        new_staff = Staff(
                            user_id=new_user.id,
                            branch_id=selected_branch.id,
                            position=position,
                            bio=bio or None,
                            is_available=True
                        )

                        db.session.add(new_staff)
                        db.session.commit()

                        flash(
                            f"Staff member {full_name} registered successfully.",
                            "success"
                        )

                        return redirect(
                            url_for("admin.staff")
                        )

                    except Exception:

                        db.session.rollback()

                        flash(
                            "Unable to register staff member. Please try again.",
                            "danger"
                        )

    staff_members = Staff.query.order_by(
        Staff.created_at.desc()
    ).all()

    return render_template(
        "admin/staff.html",
        staff_members=staff_members,
        branches=branches
    )


# =========================================================
# PRODUCT MANAGEMENT
# =========================================================

@admin_bp.route("/products")
@login_required
def products():

    if not admin_required():
        return redirect(url_for("home"))

    products_list = Product.query.order_by(
        Product.created_at.desc()
    ).all()

    total_products = Product.query.count()

    active_products = Product.query.filter_by(
        is_active=True
    ).count()

    inactive_products = Product.query.filter_by(
        is_active=False
    ).count()

    return render_template(
        "admin/products.html",
        products=products_list,
        total_products=total_products,
        active_products=active_products,
        inactive_products=inactive_products
    )


# =========================================================
# ADD PRODUCT
# =========================================================

@admin_bp.route("/products/add", methods=["GET", "POST"])
@login_required
def add_product():

    if not admin_required():
        return redirect(url_for("home"))

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        sku = request.form.get(
            "sku", ""
        ).strip().upper()

        category = request.form.get(
            "category", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        cost_price_input = request.form.get(
            "cost_price", ""
        ).strip()

        selling_price_input = request.form.get(
            "selling_price", ""
        ).strip()

        if not all([
            name,
            sku,
            category,
            cost_price_input,
            selling_price_input
        ]):

            flash(
                "Please complete all required product fields.",
                "danger"
            )

        elif len(sku) > 50:

            flash(
                "SKU cannot exceed 50 characters.",
                "danger"
            )

        else:

            try:

                cost_price = Decimal(
                    cost_price_input
                ).quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                selling_price = Decimal(
                    selling_price_input
                ).quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                if (
                    not cost_price.is_finite()
                    or not selling_price.is_finite()
                ):
                    raise InvalidOperation

                if cost_price < 0 or selling_price <= 0:

                    flash(
                        "Cost price cannot be negative and selling price must be greater than zero.",
                        "danger"
                    )

                    return render_template(
                        "admin/product_form.html",
                        product=None
                    )

                existing_product = Product.query.filter_by(
                    sku=sku
                ).first()

                if existing_product:

                    flash(
                        "A product with this SKU already exists.",
                        "danger"
                    )

                else:

                    new_product = Product(
                        name=name,
                        sku=sku,
                        category=category,
                        description=description or None,
                        cost_price=cost_price,
                        selling_price=selling_price,
                        is_active=True
                    )

                    try:

                        db.session.add(new_product)
                        db.session.commit()

                        flash(
                            f"{name} added successfully.",
                            "success"
                        )

                        return redirect(
                            url_for("admin.products")
                        )

                    except Exception:

                        db.session.rollback()

                        flash(
                            "Unable to save the product. Please try again.",
                            "danger"
                        )

            except (InvalidOperation, ValueError):

                flash(
                    "Please enter valid prices.",
                    "danger"
                )

    return render_template(
        "admin/product_form.html",
        product=None
    )


# =========================================================
# EDIT PRODUCT
# =========================================================

@admin_bp.route(
    "/products/<int:product_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_product(product_id):

    if not admin_required():
        return redirect(url_for("home"))

    product = Product.query.get_or_404(product_id)

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        sku = request.form.get(
            "sku", ""
        ).strip().upper()

        category = request.form.get(
            "category", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        cost_price_input = request.form.get(
            "cost_price", ""
        ).strip()

        selling_price_input = request.form.get(
            "selling_price", ""
        ).strip()

        if not all([
            name,
            sku,
            category,
            cost_price_input,
            selling_price_input
        ]):

            flash(
                "Please complete all required product fields.",
                "danger"
            )

        elif len(sku) > 50:

            flash(
                "SKU cannot exceed 50 characters.",
                "danger"
            )

        else:

            try:

                cost_price = Decimal(
                    cost_price_input
                ).quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                selling_price = Decimal(
                    selling_price_input
                ).quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )

                if (
                    not cost_price.is_finite()
                    or not selling_price.is_finite()
                ):
                    raise InvalidOperation

                if cost_price < 0 or selling_price <= 0:

                    flash(
                        "Cost price cannot be negative and selling price must be greater than zero.",
                        "danger"
                    )

                else:

                    existing_product = Product.query.filter(
                        Product.sku == sku,
                        Product.id != product.id
                    ).first()

                    if existing_product:

                        flash(
                            "Another product already uses this SKU.",
                            "danger"
                        )

                    else:

                        product.name = name
                        product.sku = sku
                        product.category = category
                        product.description = description or None
                        product.cost_price = cost_price
                        product.selling_price = selling_price

                        try:

                            db.session.commit()

                            flash(
                                "Product updated successfully.",
                                "success"
                            )

                            return redirect(
                                url_for("admin.products")
                            )

                        except Exception:

                            db.session.rollback()

                            flash(
                                "Unable to update the product.",
                                "danger"
                            )

            except (InvalidOperation, ValueError):

                flash(
                    "Please enter valid prices.",
                    "danger"
                )

    return render_template(
        "admin/product_form.html",
        product=product
    )


# =========================================================
# ACTIVATE / DEACTIVATE PRODUCT
# =========================================================

@admin_bp.route(
    "/products/<int:product_id>/toggle",
    methods=["POST"]
)
@login_required
def toggle_product(product_id):

    if not admin_required():
        return redirect(url_for("home"))

    product = Product.query.get_or_404(product_id)

    product.is_active = not product.is_active

    try:

        db.session.commit()

        if product.is_active:

            flash(
                f"{product.name} has been activated.",
                "success"
            )

        else:

            flash(
                f"{product.name} has been deactivated.",
                "info"
            )

    except Exception:

        db.session.rollback()

        flash(
            "Unable to change product status.",
            "danger"
        )

    return redirect(
        url_for("admin.products")
    )