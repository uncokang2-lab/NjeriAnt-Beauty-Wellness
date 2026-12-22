from app import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone


# =========================================================
# BRANCH
# =========================================================

class Branch(db.Model):
    __tablename__ = "branches"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    branch_code = db.Column(db.String(20), unique=True, nullable=False)
    address = db.Column(db.String(255))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(150))
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def __repr__(self):
        return f"<Branch {self.name}>"


# =========================================================
# USER
# =========================================================

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), unique=True, nullable=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(30), default="customer", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    profile_image = db.Column(
        db.String(255),
        nullable=True
    )

    # CUSTOMER APPOINTMENT PREFERENCES

    preferred_branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=True
    )

    preferred_staff_id = db.Column(
        db.Integer,
        db.ForeignKey("staff.id"),
        nullable=True
    )

    preferred_service_mode = db.Column(
        db.String(30),
        nullable=True,
        default="In-Salon"
    )

    reminder_channel = db.Column(
        db.String(30),
        nullable=True,
        default="SMS"
    )

    # HAIR AND BEAUTY PROFILE

    hair_type = db.Column(db.String(100), nullable=True)
    hair_preferences = db.Column(db.Text, nullable=True)

    skin_preferences = db.Column(db.Text, nullable=True)
    nail_preferences = db.Column(db.Text, nullable=True)

    favourite_styles = db.Column(db.Text, nullable=True)
    beauty_notes = db.Column(db.Text, nullable=True)

    # CUSTOMER SAFETY

    allergies = db.Column(db.Text, nullable=True)
    sensitivities = db.Column(db.Text, nullable=True)

    # ACCESSIBILITY AND COMFORT

    accessibility_notes = db.Column(db.Text, nullable=True)
    comfort_preferences = db.Column(db.Text, nullable=True)

    # CUSTOMER PROFILE RELATIONSHIPS

    preferred_branch = db.relationship(
        "Branch",
        foreign_keys=[preferred_branch_id]
    )

    preferred_staff = db.relationship(
        "Staff",
        foreign_keys=[preferred_staff_id]
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email}>"


# =========================================================
# STAFF
# =========================================================

class Staff(db.Model):
    __tablename__ = "staff"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    position = db.Column(
        db.String(100),
        nullable=False,
        default="Beauty Specialist"
    )

    bio = db.Column(db.Text)
    is_available = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user = db.relationship(
    "User",
    foreign_keys=[user_id],
    backref=db.backref("staff_profile", uselist=False)
)

    branch = db.relationship(
        "Branch",
        backref="staff_members"
    )

    def __repr__(self):
        return f"<Staff {self.user.full_name}>"


# =========================================================
# SERVICE
# =========================================================

class Service(db.Model):
    __tablename__ = "services"

    id = db.Column(db.Integer, primary_key=True)

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    branch = db.relationship(
        "Branch",
        backref="services"
    )

    def __repr__(self):
        return f"<Service {self.name}>"


 #=========================================================
# APPOINTMENT
# =========================================================

class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    service_id = db.Column(
        db.Integer,
        db.ForeignKey("services.id"),
        nullable=False
    )
    service_price = db.Column(
    db.Numeric(10, 2),
    nullable=True
)

    staff_id = db.Column(
        db.Integer,
        db.ForeignKey("staff.id"),
        nullable=True
    )

    appointment_date = db.Column(
        db.DateTime(timezone=True),
        nullable=False
    )

    end_time = db.Column(
        db.DateTime(timezone=True),
        nullable=False
    )

    status = db.Column(
        db.String(30),
        default="Pending",
        nullable=False
    )

    notes = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    customer = db.relationship(
        "User",
        backref="appointments"
    )

    branch = db.relationship(
        "Branch",
        backref="appointments"
    )

    service = db.relationship(
        "Service",
        backref="appointments"
    )

    staff = db.relationship(
        "Staff",
        backref="appointments"
    )

    def __repr__(self):
        return f"<Appointment {self.id} - {self.status}>"

# =========================================================
# PAYMENT
# =========================================================

class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)

    appointment_id = db.Column(
        db.Integer,
        db.ForeignKey("appointments.id"),
        nullable=False
    )

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    # Amount for this individual transaction
    amount = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    # Payment method: M-Pesa, Cash, Card, etc.
    payment_method = db.Column(
        db.String(30),
        nullable=False,
        default="Pending"
    )

    # Deposit, Full Payment or Balance
    payment_type = db.Column(
        db.String(30),
        nullable=False,
        default="Full Payment"
    )

    # Pending, Completed, Failed, Cancelled or Refunded
    status = db.Column(
        db.String(30),
        nullable=False,
        default="Pending"
    )

    # Existing transaction reference retained for compatibility
    transaction_reference = db.Column(
        db.String(120),
        unique=True,
        nullable=True
    )

    # M-Pesa / payment provider information
    payer_phone = db.Column(
        db.String(20),
        nullable=True
    )

    provider_checkout_request_id = db.Column(
        db.String(120),
        unique=True,
        nullable=True
    )

    provider_merchant_request_id = db.Column(
        db.String(120),
        nullable=True
    )

    provider_receipt_number = db.Column(
        db.String(120),
        unique=True,
        nullable=True
    )

    provider_result_code = db.Column(
        db.String(30),
        nullable=True
    )

    provider_result_description = db.Column(
        db.Text,
        nullable=True
    )

    # Payment verification and timestamps
    verified_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    paid_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    notes = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    appointment = db.relationship(
        "Appointment",
        backref="payments"
    )

    customer = db.relationship(
        "User",
        backref="payments"
    )

    branch = db.relationship(
        "Branch",
        backref="payments"
    )

    def __repr__(self):
        return f"<Payment {self.id} - {self.amount} - {self.status}>"


# =========================================================
# PRODUCT
# =========================================================

class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(150), nullable=False)

    sku = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)

    cost_price = db.Column(
        db.Numeric(10, 2),
        nullable=False,
        default=0
    )

    selling_price = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def __repr__(self):
        return f"<Product {self.name}>"


# =========================================================
# INVENTORY
# =========================================================

class Inventory(db.Model):
    __tablename__ = "inventory"

    id = db.Column(db.Integer, primary_key=True)

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    low_stock_threshold = db.Column(
        db.Integer,
        nullable=False,
        default=5
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "branch_id",
            "product_id",
            name="unique_branch_product_stock"
        ),
    )

    branch = db.relationship(
        "Branch",
        backref="inventory_items"
    )

    product = db.relationship(
        "Product",
        backref="branch_stock"
    )

    @property
    def is_low_stock(self):
        return self.quantity <= self.low_stock_threshold

    def __repr__(self):
        return f"<Inventory Product={self.product_id} Qty={self.quantity}>"

# =========================================================
# STOCK MOVEMENT HISTORY
# =========================================================

class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True)

    branch_id = db.Column(
        db.Integer,
        db.ForeignKey("branches.id"),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    movement_type = db.Column(
        db.String(30),
        nullable=False
    )

    previous_quantity = db.Column(
        db.Integer,
        nullable=False
    )

    quantity_changed = db.Column(
        db.Integer,
        nullable=False
    )

    new_quantity = db.Column(
        db.Integer,
        nullable=False
    )

    notes = db.Column(db.Text)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    branch = db.relationship("Branch")
    product = db.relationship("Product")
    user = db.relationship("User")

    def __repr__(self):
        return (
            f"<StockMovement Product={self.product_id} "
            f"Type={self.movement_type} "
            f"Change={self.quantity_changed}>"
        )