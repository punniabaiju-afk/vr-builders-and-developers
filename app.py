import os
from functools import wraps
from uuid import uuid4

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename


app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv( 
     "SECRET_KEY",
     "local-development-key"
)

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "sqlite:///vr_builders.db"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path,
    "static",
    "uploads",
)

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    "jpg",
    "jpeg",
    "png",
    "webp",
}

db = SQLAlchemy(app)


class Property(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    title = db.Column(
        db.String(160),
        nullable=False,
    )

    category = db.Column(
        db.String(80),
        nullable=False,
    )

    status = db.Column(
        db.String(80),
        nullable=False,
    )

    location = db.Column(
        db.String(160),
        nullable=False,
    )

    price = db.Column(
        db.String(100),
        nullable=False,
    )

    price_numeric = db.Column(
    db.Integer,
    default=0,
)

    bedrooms = db.Column(
        db.String(30),
        default="",
    )

    bathrooms = db.Column(
        db.String(30),
        default="",
    )

    area = db.Column(
        db.String(50),
        default="",
    )

    plot_size = db.Column(
        db.String(50),
        default="",
    )

    loan_available = db.Column(
        db.String(160),
        default="",
    )

    map_query = db.Column(
        db.String(250),
        default="",
    )

    description = db.Column(
        db.Text,
        default="",
    )

    image_names = db.Column(
        db.Text,
        default="",
    )

    image_labels = db.Column(
        db.Text,
        default="",
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
    )

class Enquiry(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    name = db.Column(
        db.String(120),
        nullable=False,
    )

    email = db.Column(
        db.String(160),
        default="",
    )

    phone = db.Column(
        db.String(40),
        nullable=False,
    )

    requirement = db.Column(
        db.String(200),
        default="",
    )

    message = db.Column(
        db.Text,
        default="",
    )

    status = db.Column(
        db.String(40),
        default="New",
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
    )

def allowed_file(filename):
    if not filename or "." not in filename:
        return False

    extension = filename.rsplit(
        ".",
        1,
    )[1].lower()

    return extension in ALLOWED_EXTENSIONS


def admin_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))

        return view_function(*args, **kwargs)

    return wrapped_view


def save_uploaded_images(image_groups):
    saved_images = []

    os.makedirs(
        app.config["UPLOAD_FOLDER"],
        exist_ok=True,
    )

    for label, image_files in image_groups:
        for image in image_files:
            if not image or not image.filename:
                continue

            if not allowed_file(image.filename):
                continue

            safe_name = secure_filename(
                image.filename
            )

            extension = safe_name.rsplit(
                ".",
                1,
            )[1].lower()

            unique_name = (
                f"{label}-{uuid4().hex}.{extension}"
            )

            save_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                unique_name,
            )

            image.save(save_path)

            saved_images.append(
                f"{label}|{unique_name}"
            )

    return saved_images


@app.route("/")
def home():
    search_text = request.args.get(
        "search",
        "",
    ).strip()

    category = request.args.get(
        "category",
        "",
    ).strip()

    status = request.args.get(
        "status",
        "",
    ).strip()

    max_budget = request.args.get(
        "max_budget",
        "",
    ).strip()

    query = Property.query

    if search_text:
        search_pattern = f"%{search_text}%"

        query = query.filter(
            db.or_(
                Property.title.ilike(
                    search_pattern
                ),
                Property.location.ilike(
                    search_pattern
                ),
                Property.category.ilike(
                    search_pattern
                ),
            )
        )

    if category:
        query = query.filter(
            Property.category == category
        )

    if status:
        query = query.filter(
            Property.status == status
        )

    if max_budget.isdigit():
        query = query.filter(
            Property.price_numeric <= int(max_budget)
        )

    properties = query.order_by(
        Property.created_at.desc()
    ).all()

    return render_template(
        "index.html",
        properties=properties,
        search_text=search_text,
        selected_category=category,
        selected_status=status,
        selected_budget=max_budget,
    )


@app.route("/contact", methods=["POST"])
def contact():
    name = request.form.get(
        "name",
        "",
    ).strip()

    email = request.form.get(
        "email",
        "",
    ).strip()

    phone = request.form.get(
        "phone",
        "",
    ).strip()

    requirement = request.form.get(
        "requirement",
        "",
    ).strip()

    message = request.form.get(
        "message",
        "",
    ).strip()

    if not name or not phone:
        flash(
            "Name and phone number are required."
        )

        return redirect(
            url_for("home")
        )

    enquiry = Enquiry(
        name=name,
        email=email,
        phone=phone,
        requirement=requirement,
        message=message,
    )

    db.session.add(enquiry)
    db.session.commit()

    flash(
        "Thank you. We will contact you soon."
    )

    return redirect(
        url_for(
            "home",
            submitted="1",
        )
    )

@app.route(
    "/admin/login",
    methods=["GET", "POST"],
)
def admin_login():
    if request.method == "POST":
        username = request.form.get(
            "username",
            "",
        ).strip()

        password = request.form.get(
            "password",
            "",
        )

        admin_username = os.environ.get(
            "ADMIN_USERNAME",
            "admin",
        )

        admin_password = os.environ.get(
            "ADMIN_PASSWORD",
            "ChangeMe123!",
        )

        admin_password_hash = os.environ.get(
            "ADMIN_PASSWORD_HASH",
        )

        password_is_valid = False

        if admin_password_hash:
            password_is_valid = check_password_hash(
                admin_password_hash,
                password,
            )
        else:
            password_is_valid = (
                password == admin_password
            )

        if (
            username == admin_username
            and password_is_valid
        ):
            session["admin_logged_in"] = True

            return redirect(
                url_for("admin_dashboard")
            )

        flash(
            "Invalid username or password."
        )

    return render_template(
        "admin_login.html"
    )


@app.route("/admin/logout")
def admin_logout():
    session.pop(
        "admin_logged_in",
        None,
    )

    return redirect(
        url_for("admin_login")
    )


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    properties = Property.query.order_by(
        Property.created_at.desc()
    ).all()

    return render_template(
        "admin_dashboard.html",
        properties=properties,
    )

@app.route("/admin/enquiries")
@admin_required
def admin_enquiries():
    search_text = request.args.get(
        "search",
        "",
    ).strip()

    status = request.args.get(
        "status",
        "",
    ).strip()

    date_from = request.args.get(
        "date_from",
        "",
    ).strip()

    date_to = request.args.get(
        "date_to",
        "",
    ).strip()

    time_from = request.args.get(
        "time_from",
        "",
    ).strip()

    time_to = request.args.get(
        "time_to",
        "",
    ).strip()

    query = Enquiry.query

    if search_text:
        search_pattern = f"%{search_text}%"

        query = query.filter(
            db.or_(
                Enquiry.name.ilike(search_pattern),
                Enquiry.email.ilike(search_pattern),
                Enquiry.phone.ilike(search_pattern),
                Enquiry.requirement.ilike(search_pattern),
                Enquiry.message.ilike(search_pattern),
            )
        )

    if status:
        query = query.filter(
            Enquiry.status == status
        )

    if date_from:
        query = query.filter(
            db.func.date(Enquiry.created_at) >= date_from
        )

    if date_to:
        query = query.filter(
            db.func.date(Enquiry.created_at) <= date_to
        )

    if time_from:
        query = query.filter(
            db.func.time(Enquiry.created_at) >= time_from
        )

    if time_to:
        query = query.filter(
            db.func.time(Enquiry.created_at) <= time_to
        )

    enquiries = query.order_by(
        Enquiry.created_at.desc()
    ).all()

    return render_template(
        "admin_enquiries.html",
        enquiries=enquiries,
        search_text=search_text,
        selected_status=status,
        selected_date_from=date_from,
        selected_date_to=date_to,
        selected_time_from=time_from,
        selected_time_to=time_to,
    )

@app.route(
    "/admin/enquiry/delete/<int:enquiry_id>",
    methods=["POST"],
)
@admin_required
def delete_enquiry(enquiry_id):
    enquiry = db.get_or_404(
        Enquiry,
        enquiry_id,
    )

    db.session.delete(enquiry)
    db.session.commit()

    flash("Enquiry deleted successfully.")

    return redirect(
        url_for("admin_enquiries")
    )

@app.route(
    "/admin/enquiry/status/<int:enquiry_id>",
    methods=["POST"],
)
@admin_required
def update_enquiry_status(enquiry_id):
    enquiry = db.get_or_404(
        Enquiry,
        enquiry_id,
    )

    new_status = request.form.get(
        "status",
        "New",
    ).strip()

    allowed_statuses = {
        "New",
        "Contacted",
        "Closed",
    }

    if new_status in allowed_statuses:
        enquiry.status = new_status
        db.session.commit()
        flash("Enquiry status updated.")

    return redirect(
        url_for("admin_enquiries")
    )


@app.route(
    "/admin/property/add",
    methods=["GET", "POST"],
)
@admin_required
def add_property():
    if request.method == "POST":
        title = request.form.get(
            "title",
            "",
        ).strip()

        category = request.form.get(
            "category",
            "",
        ).strip()

        status = request.form.get(
            "status",
            "",
        ).strip()

        location = request.form.get(
            "location",
            "",
        ).strip()

        price = request.form.get(
            "price",
            "",
        ).strip()

        price_numeric_text = request.form.get(
            "price_numeric",
            "0",
        ).strip()

        if price_numeric_text.isdigit():
            price_numeric = int(price_numeric_text)
        else:
            price_numeric = 0

        bedrooms = request.form.get(
            "bedrooms",
            "",
        ).strip()

        bathrooms = request.form.get(
            "bathrooms",
            "",
        ).strip()

        area = request.form.get(
            "area",
            "",
        ).strip()

        plot_size = request.form.get(
            "plot_size",
            "",
        ).strip()

        loan_available = request.form.get(
            "loan_available",
            "",
        ).strip()

        map_query = request.form.get(
            "map_query",
            "",
        ).strip()

        description = request.form.get(
            "description",
            "",
        ).strip()

        if not title:
            flash(
                "Property title is required."
            )

            return render_template(
                "add_property.html"
            )

        if not category:
            flash(
                "Property category is required."
            )

            return render_template(
                "add_property.html"
            )

        if not location:
            flash(
                "Property location is required."
            )

            return render_template(
                "add_property.html"
            )

        image_groups = [
            (
                "main",
                request.files.getlist(
                    "main_image"
                ),
            ),
            (
                "living-room",
                request.files.getlist(
                    "living_images"
                ),
            ),
            (
                "bedroom",
                request.files.getlist(
                    "bedroom_images"
                ),
            ),
            (
                "washroom",
                request.files.getlist(
                    "washroom_images"
                ),
            ),
            (
                "other",
                request.files.getlist(
                    "other_images"
                ),
            ),
            (
                "construction",
                request.files.getlist(
                    "construction_images"
                ),
            ),
        ]

        saved_images = save_uploaded_images(
            image_groups
        )

        property_item = Property(
            title=title,
            category=category,
            status=status,
            location=location,
            price=price,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            area=area,
            plot_size=plot_size,
            loan_available=loan_available,
            map_query=map_query,
            description=description,
            price_numeric=price_numeric,
            image_names=",".join(
                saved_images
            ),
            image_labels=",".join(
                saved_images
            ),
        )

        db.session.add(property_item)
        db.session.commit()

        flash(
            "Property added successfully."
        )

        return redirect(
            url_for("admin_dashboard")
        )

    return render_template(
        "add_property.html"
    )
@app.route(
    "/admin/property/edit/<int:property_id>",
    methods=["GET", "POST"],
)
@admin_required
def edit_property(property_id):
    property_item = db.get_or_404(Property, property_id)

    if request.method == "POST":
        property_item.title = request.form.get("title", "").strip()
        property_item.category = request.form.get("category", "").strip()
        property_item.status = request.form.get("status", "").strip()
        property_item.location = request.form.get("location", "").strip()
        property_item.price = request.form.get("price", "").strip()
        property_item.description = request.form.get("description", "").strip()


        db.session.commit()
        flash("Property updated successfully.")
        return redirect(url_for("admin_dashboard"))

    return render_template(
        "edit_property.html",
        property=property_item,
    )

@app.route(
    "/admin/property/delete/<int:property_id>",
    methods=["POST"],
)
@admin_required
def delete_property(property_id):
    property_item = db.get_or_404(Property, property_id)

    db.session.delete(property_item)
    db.session.commit()

    flash("Property deleted successfully.")

    return redirect(url_for("admin_dashboard"))

@app.route("/faq")
def faq():
    return render_template("faq.html")


@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy_policy.html")


@app.route("/terms-and-conditions")
def terms_and_conditions():
    return render_template("terms_and_conditions.html")

@app.route(
    "/property/<int:property_id>"
)
def property_detail(property_id):
    property_item = db.get_or_404(
        Property,
        property_id,
    )

    return render_template(
        "property_detail.html",
        property=property_item,
    )


@app.route(
    "/uploads/<path:filename>"
)
def uploaded_file(filename):
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename,
    )


with app.app_context():
    os.makedirs(
        app.config["UPLOAD_FOLDER"],
        exist_ok=True,
    )

    db.create_all()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )

@app.route("/robots.txt")
def robots_txt():
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n",
        200,
        {"Content-Type": "text/plain"},
    )