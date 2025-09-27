from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
from passlib.hash import sha256_crypt
from functools import wraps
import requests
import os
from werkzeug.utils import secure_filename
from flask import send_from_directory
from datetime import datetime, time
from flask_mail import Mail, Message
import stripe
from PIL import Image, ImageDraw, ImageFont
import io # Input/Output operations
import uuid
import secrets
from datetime import datetime, timedelta
import random
import string
import pytz
import time
from dotenv import load_dotenv 
import stripe
app = Flask(__name__)
app.secret_key = 'MITRAz'

BASE_UPLOAD_FOLDER = 'uploads'
# Define subfolders
UPLOAD_FOLDER_DONATIONS = os.path.join(BASE_UPLOAD_FOLDER, 'donations')
UPLOAD_FOLDER_PROFILES = os.path.join(BASE_UPLOAD_FOLDER, 'profiles')
UPLOAD_FOLDER_LICENSES = os.path.join(BASE_UPLOAD_FOLDER, 'licenses')
# Define allowed file types
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}

# Set the configurations on the app object
app.config['UPLOAD_FOLDER_DONATIONS'] = UPLOAD_FOLDER_DONATIONS
app.config['UPLOAD_FOLDER_PROFILES'] = UPLOAD_FOLDER_PROFILES
app.config['UPLOAD_FOLDER_LICENSES'] = UPLOAD_FOLDER_LICENSES
# Tell Flask that by default, sessions should not be permanent.
# This will make the session cookie expire when the browser is closed.
app.config['SESSION_PERMANENT'] = False

# Create upload directories if they don't exist
os.makedirs(app.config['UPLOAD_FOLDER_DONATIONS'], exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER_PROFILES'], exist_ok=True)
os.makedirs(app.config['UPLOAD_FOLDER_LICENSES'], exist_ok=True)


# --- MAIL CONFIGURATION (using Gmail as an example) ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 465
app.config['MAIL_USERNAME'] = 'praveenpotlapati777@gmail.com' # Your full Gmail address
app.config['MAIL_PASSWORD'] = 'migtzhziiymddbzr' # <-- PASTE THE 16-CHARACTER APP PASSWORD HERE
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USE_SSL'] = True
app.config['MAIL_DEFAULT_SENDER'] = ('Food Waste App', 'praveenpotlapati777@gmail.com')
mail = Mail(app)

# Helper function to send emails
def send_email(to, subject, template, **kwargs):
    """Sends an asynchronous email."""
    msg = Message(subject, recipients=[to])
    msg.html = render_template(template, **kwargs)
    # For performance, you might run this in a separate thread in a real app
    mail.send(msg)

# =====================================================================
# Payment KEYS STRIPE 
# =====================================================================
# Load environment variables from .env file
load_dotenv()

# ... your other Flask app setup ...
# app = Flask(__name__)

# Set your secret keys from the environment variables
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')
stripe_publishable_key = os.getenv('STRIPE_PUBLISHABLE_KEY')

# When you need to use the publishable key in a template:
# return render_template('payment_page.html', publishable_key=stripe_publishable_key)


# Route to show the initial donation form
@app.route('/donate_money')
def donate_money():
    return render_template('public/donate_money.html')

# Route to create the Stripe Checkout session
@app.route('/create-checkout-session', methods=['POST'])
def create_checkout_session():
    """
    Create a new Stripe Checkout Session for processing donations.

    Workflow
    --------
    1. Retrieve the donation amount from the submitted form.
    2. Convert the amount into the smallest currency unit 
       (e.g., cents for USD, paise for INR).
    3. Configure Stripe Checkout session with:
        - Line item details (product name, description, amount, currency).
        - Mode set to 'payment'.
        - Success and cancel URLs for redirection.
    4. Redirect the donor to Stripe's hosted checkout page.

    Returns
    -------
    Response
        - Redirect (HTTP 303) to Stripe Checkout session URL if successful.
        - Error message string if an exception occurs.

    Notes
    -----
    - The currency is currently set to 'usd' but can be changed 
      (e.g., 'inr' for Indian Rupees).
    - The `amount` form field must be provided in whole units (e.g., dollars),
      and it is internally converted into cents before creating the session.
    - Relies on `stripe` SDK and requires a valid Stripe API key to be configured.
    """
    try:
        # Get amount from form, convert to the smallest currency unit (e.g., cents for USD, paise for INR)
        amount_in_dollars = int(request.form['amount'])
        amount_in_cents = amount_in_dollars * 100

        checkout_session = stripe.checkout.Session.create(
            line_items=[
                {
                    'price_data': {
                        'currency': 'usd', # Change to 'inr' or your preferred currency
                        'product_data': {
                            'name': 'Donation for Logistics',
                            'description': 'Support for transporting food to those in need.',
                        },
                        'unit_amount': amount_in_cents,
                    },
                    'quantity': 1,
                },
            ],
            mode='payment',
            success_url=url_for('success', _external=True) + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=url_for('cancel', _external=True),
        )
    except Exception as e:
        return str(e)

    return redirect(checkout_session.url, code=303)
#  --- create_checkout_session compelted ----

# Route for a successful payment
@app.route('/success')
def success():
    # You can get the session ID and do things like save the donation to your DB
    session_id = request.args.get('session_id')
    # stripe_session = stripe.checkout.Session.retrieve(session_id)
    # amount_received = stripe_session.amount_total / 100
    flash("Thank you for your generous donation!", "success")
    return redirect(url_for('index'))

# Route for a cancelled payment
@app.route('/cancel')
def cancel():
    flash("Your donation was cancelled. You can try again anytime!", "info")
    return redirect(url_for('donate_money'))

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# =====================================================================
    # --- DATABASE CONFIGURATION --- 
# =====================================================================

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'ITBATCH05',
    'database': 'food_waste_management_app'
}

def get_db_connection():
    conn = mysql.connector.connect(**DB_CONFIG)
    return conn
# =====================================================================
    # --- DATABASE CONNECTION --- 
# =====================================================================

@app.route('/uploads/donations/<filename>')
def uploaded_donation_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER_DONATIONS'], filename)
# Place this function after your app configuration and before your first route
# --- DECORATORS ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function
# =====================================================================
    # --- admin_required function --- 
# =====================================================================
def admin_required(f):
    """
    Decorator to allow only admin users to access a route.

    - If `session['is_admin']` is True → run the view function.
    - Otherwise → redirect to index page with a flash message.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            flash('You do not have permission to access this page.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# =====================================================================
    # --- before_request_func function --- 
# =====================================================================

@app.before_request
def before_request_func():
    if 'user_id' in session:
        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # Update the last_seen timestamp for the current user
            cursor.execute("UPDATE users SET last_seen = %s WHERE id = %s", 
                           (datetime.utcnow(), session['user_id']))
            conn.commit()
        except mysql.connector.Error as err:
            print(f"Error updating last_seen: {err}")
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()


# Place this temporary route in app.py
# IMPORTANT: DELETE THIS ROUTE AFTER YOU RUN IT ONCE!
@app.route('/create_default_admin')
def create_default_admin():
    """A one-time route to create the default admin user."""
    conn = None
    try:
        # Hashing the password securely
        password = sha256_crypt.hash('admin123')

        # Admin details
        username = 'admin'
        email = 'admin@foodsaver.com'
        full_name = 'Platform Administrator'

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Check if the admin already exists
        cursor.execute("SELECT * FROM users WHERE username = %s OR email = %s", (username, email))
        if cursor.fetchone():
            return "Admin user already exists."

        # Insert the new admin user
        # Note: roles is empty, status is 'approved', and is_admin is 1 (True)
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, full_name, roles, status, is_admin)
            VALUES (%s, %s, %s, %s, '', 'approved', 1)
        """, (username, email, password, full_name))
        conn.commit()
        
        # Log this initial setup action
        log_activity('System Setup', f'Default admin user "{username}" was created.')

        return "Default admin user created successfully! You can now log in."

    except mysql.connector.Error as err:
        return f"Database Error: {err}"
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

# =====================================================================
    # --- DATABASE CONFIGURATION --- 
    # =====================================================================

def log_activity(action, details, user_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO activity_log (user_id, action, details) VALUES (%s, %s, %s)",
                   (user_id, action, details))
    conn.commit()
    cursor.close()
    conn.close()

# =====================================================================
    # --- DATABASE CONFIGURATION --- 
# =====================================================================
@app.route('/')
def index():
    # If a user is already logged in, redirect them straight to their dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    # Initialize variables with safe defaults
    stats = {'food_saved_kg': 0, 'donors': 0, 'recipients': 0}
    available_donations = []
    conn = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # --- Fetch stats for the "Collective Impact" section ---
        cursor.execute("SELECT COUNT(*) as count FROM donations WHERE status = 'collected'")
        stats['food_saved_kg'] = cursor.fetchone()['count'] * 5
        
        cursor.execute("SELECT COUNT(DISTINCT id) as count FROM users WHERE roles LIKE '%donor%' AND status = 'approved'")
        stats['donors'] = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(DISTINCT id) as count FROM users WHERE roles LIKE '%recipient%' AND status = 'approved'")
        stats['recipients'] = cursor.fetchone()['count']

        # --- Fetch details of available donations for the interactive map and list ---
        
        # =========================================================================
        # THE FIX IS HERE: Added 'd.pickup_address' to the SELECT statement
        # =========================================================================
        cursor.execute("""
            SELECT 
                d.id, 
                d.food_name as name, 
                d.quantity,
                d.pickup_address,  -- This line is added
                d.latitude as lat, 
                d.longitude as lng 
            FROM donations d
            WHERE d.status = 'approved' 
              AND d.latitude IS NOT NULL 
              AND d.longitude IS NOT NULL
        """)
        available_donations = cursor.fetchall()

    except mysql.connector.Error as err:
        print(f"Database error on index page: {err}")
        # Defaults are already set, so the page won't crash

    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # Pass the data (now including pickup_address) to the template.
    return render_template('index.html', 
                           stats=stats, 
                           donations=available_donations)

# =====================================================================
    # --- DATABASE CONFIGURATION --- 
# =====================================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """
    Handle user registration.

    - GET → Render the registration form.
    - POST → Process form submission:
        1. Upload profile and license files.
        2. Collect and validate user details (password match, role, license).
        3. Use Geoapify API to geocode the address into latitude/longitude.
        4. Hash the password and insert user data into the database.
        5. Flash success or error messages and redirect accordingly.
    """
    if request.method == 'POST':
        # --- 1. Handle File Uploads ---
        profile_pic_file = request.files.get('profile_pic')
        license_pic_file = request.files.get('license_pic')
        profile_pic_filename = save_file(profile_pic_file, app.config['UPLOAD_FOLDER_PROFILES'])
        license_pic_filename = save_file(license_pic_file, app.config['UPLOAD_FOLDER_LICENSES'])

        # --- 2. Get Form Data ---
        full_name = request.form['full_name']
        username = request.form['username']
        email = request.form['email']
        phone_number = request.form.get('phone_number')
        
        # Get data from structured address form
        country = request.form['country_name'] # From hidden input
        state = request.form['state_name']     # From hidden input
        city = request.form['city']
        pincode = request.form.get('pincode')
        street_address = request.form['address']
        
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        roles = request.form.getlist('roles')

        # --- 3. Validation ---
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))
        if not roles:
            flash('You must select at least one role.', 'danger')
            return redirect(url_for('register'))
        if not license_pic_filename:
            flash('Identity proof is required for registration.', 'danger')
            return redirect(url_for('register'))

        # --- 4. NEW: Geocoding with Geoapify ---
        latitude, longitude = None, None
        
        # Construct a dictionary of address parts for the API
        address_parts = {
            'text': f"{street_address}, {city}",
            'postcode': pincode,
            'state': state,
            'country': country,
            'apiKey': "8a768befe69e4c60884011c8806bf9cc" # Your Geoapify key
        }
        
        try:
            response = requests.get('https://api.geoapify.com/v1/geocode/search', params=address_parts)
            response.raise_for_status()
            data = response.json()
            
            if data['features']:
                properties = data['features'][0]['properties']
                longitude = properties['lon']
                latitude = properties['lat']
                print(f"Geoapify Success (Register): Lat={latitude}, Lon={longitude}")
            else:
                print("Geoapify: Address not found during registration.")
        except requests.exceptions.RequestException as e:
            print(f"Error calling Geoapify API: {e}")

        # --- 5. Prepare and Insert into Database ---
        password_hash = sha256_crypt.hash(password)
        roles_str = ','.join(roles)

        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # THE CRITICAL PART: This query must be exactly correct
            query = """
                INSERT INTO users (
                    username, email, password_hash, full_name, phone_number, address, 
                    country, state, city, pincode, latitude, longitude, roles, 
                    profile_pic_filename, license_pic_filename
                ) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (
                username, email, password_hash, full_name, phone_number, street_address, 
                country, state, city, pincode, latitude, longitude, roles_str, 
                profile_pic_filename, license_pic_filename
            ))
            conn.commit()
            flash('Registration successful! Your account is pending admin approval.', 'success')
            return redirect(url_for('login'))
        except mysql.connector.Error as err:
            if err.errno == 1062:
                flash('An account with that username or email already exists.', 'danger')
            else:
                flash(f'A database error occurred: {err}', 'danger')
            return redirect(url_for('register'))
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    return render_template('auth/register.html')

# =====================================================================
    # --- LOGIN --- 
# =====================================================================
# app.py

@app.route('/login', methods=['GET', 'POST'])
def login():
    # This handles the initial page visit (GET request)
    if request.method == 'GET':
        # If user is already logged in, redirect them away from login page
        if 'logged_in' in session:
            return redirect(url_for('dashboard'))
            
        captcha_text = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        session['captcha_answer'] = captcha_text.lower()
        return render_template('auth/login.html', captcha_question=captcha_text)

    # This handles the form submission (POST request)
    if request.method == 'POST':
        user_captcha_input = request.form.get('captcha', '').lower()
        correct_captcha = session.get('captcha_answer')

        # --- STEP 1: VERIFY CAPTCHA FIRST ---
        if not correct_captcha or user_captcha_input != correct_captcha:
            flash('Incorrect CAPTCHA. Please try again.', 'danger')
            new_captcha_text = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            session['captcha_answer'] = new_captcha_text.lower()
            return render_template('auth/login.html', captcha_question=new_captcha_text, email=request.form.get('email'))

        # --- STEP 2: CAPTCHA is correct, now verify credentials ---
        email = request.form.get('email')
        password_candidate = request.form.get('password')

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and sha256_crypt.verify(password_candidate, user['password_hash']):
            session.pop('captcha_answer', None)

            # --- STEP 3: Credentials are correct, now check user status ---
            if user['status'] == 'approved':
                session.clear() # Clear any old session data
                session['logged_in'] = True
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['roles'] = list(user['roles']) if user.get('roles') else []
                session['is_admin'] = user['is_admin']
                session['profile_pic'] = user.get('profile_pic_filename')
                
                # --- THIS IS THE FIX ---
                # By explicitly setting session.permanent to False, you are telling
                # Flask to create a "session cookie" which is automatically deleted
                # by the browser when the entire browser application is closed.
                session.permanent = False
                
                # Update last_seen timestamp
                conn_update = get_db_connection()
                cursor_update = conn_update.cursor()
                cursor_update.execute("UPDATE users SET last_seen = NOW() WHERE id = %s", (user['id'],))
                conn_update.commit()
                cursor_update.close()
                conn_update.close()
                
                flash(f"Welcome back, {user['username']}!", "success")
                return redirect(url_for('dashboard'))
            
            elif user['status'] == 'pending':
                flash('Your account is pending admin approval. Please check back later.', 'warning')
                return redirect(url_for('login'))

            elif user['status'] == 'blocked':
                session['blocked_user_id'] = user['id']
                return redirect(url_for('blocked_page'))
        
        else:
            # --- STEP 4: Credentials are WRONG ---
            flash('Invalid email or password.', 'danger')
            new_captcha_text = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            session['captcha_answer'] = new_captcha_text.lower()
            return render_template('auth/login.html', captcha_question=new_captcha_text, email=email)
            
    return redirect(url_for('login'))
# =====================================================================
    # --- DATABASE CONFIGURATION --- 
# =====================================================================

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# --- USER DASHBOARD & PROFILE ---
# =====================================================================
    # --- DATABASE CONFIGURATION --- 
# =====================================================================

# Keep your main /dashboard route as the "router"
@app.route('/dashboard')
@login_required
def dashboard():
    # ... your existing logic to route to the correct dashboard ...
    # This will handle the default login redirect and single-role users.
    roles = session.get('roles', [])
    if 'donor' in roles:
        return redirect(url_for('donor_dashboard'))
    elif 'recipient' in roles:
        return redirect(url_for('recipient_dashboard'))
    else:
        flash("Please update your profile to activate a role.", "info")
        return redirect(url_for('profile'))


# ===================================================================
# NEW: Add a dedicated route for the Donor Dashboard
# donor_dashboard
# ===================================================================
@app.route('/donor_dashboard')
@login_required
def donor_dashboard():
    # Security check
    if 'donor' not in session.get('roles', []):
        flash("You are not registered as a donor.", "warning")
        return redirect(url_for('profile'))
    
    user_id = session['user_id']
    total_donations = 0
    dashboard_data = {
        'donations_over_time': {'labels': [], 'data': []},
        'donation_categories': {'labels': [], 'data': []},
        'nearby_recipients': []
    }
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # --- 1. Fetch Data for Stat Card ---
        cursor.execute("SELECT COUNT(*) as count FROM donations WHERE donor_id = %s", (user_id,))
        result = cursor.fetchone()
        if result:
            total_donations = result['count']
        
        # --- 2. Fetch Data for Charts & Map ---
        
        # Line Chart: Donations Over Time (last 30 days)
        cursor.execute("""
            SELECT DATE(created_at) AS donation_date, COUNT(id) AS count
            FROM donations WHERE donor_id = %s AND created_at >= CURDATE() - INTERVAL 30 DAY
            GROUP BY donation_date ORDER BY donation_date ASC
        """, (user_id,))
        donations_trend = cursor.fetchall()
        dashboard_data['donations_over_time'] = {
            'labels': [d['donation_date'].strftime('%b %d') for d in donations_trend],
            'data': [d['count'] for d in donations_trend]
        }

        # Pie Chart: Donation Category Breakdown
        cursor.execute("SELECT category, COUNT(id) AS count FROM donations WHERE donor_id = %s GROUP BY category", (user_id,))
        category_data = cursor.fetchall()
        dashboard_data['donation_categories'] = {
            'labels': [c['category'] for c in category_data],
            'data': [c['count'] for c in category_data]
        }

        # Map: Nearby Food Banks (Recipients)
        # First, get the donor's own location
        # In donor_dashboard() route in app.py

        # Map: Nearby Food Banks (Recipients)
        cursor.execute("SELECT latitude, longitude FROM users WHERE id = %s", (user_id,))
        donor_location = cursor.fetchone()

        if donor_location and donor_location['latitude']:
            donor_lat = donor_location['latitude']
            donor_lng = donor_location['longitude']
            search_radius_km = 25

            # This query correctly finds nearby RECIPIENTS
            cursor.execute("""
                SELECT username, latitude, longitude,
                       haversine(latitude, longitude, %s, %s) AS distance
                FROM users
                WHERE roles LIKE '%recipient%' AND status = 'approved' AND latitude IS NOT NULL
                HAVING distance < %s
                ORDER BY distance ASC LIMIT 10
            """, (donor_lat, donor_lng, search_radius_km))
            dashboard_data['nearby_recipients'] = cursor.fetchall()
        
    except mysql.connector.Error as err:
        flash(f"Database error on dashboard: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template('user/donor_dashboard.html', 
                           total_donations=total_donations,
                           dashboard_data=dashboard_data)

# =====================================================================
    # --- recipient_dashboard --- 
# =====================================================================
# In recipient_dashboard() route in app.py
@app.route('/recipient_dashboard')
@login_required
def recipient_dashboard():
    if 'recipient' not in session.get('roles', []):
        flash("You are not registered as a recipient.", "warning")
        return redirect(url_for('profile'))
        
    user_id = session['user_id']
    available_food_count = 0
    dashboard_data = {
        'food_requests_trend': {'labels': [], 'data': []},
        'food_categories_received': {'labels': [], 'data': []},
        'nearby_donations': []
    }
    user_location = None
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT latitude, longitude FROM users WHERE id = %s", (user_id,))
        user_location = cursor.fetchone()
        
        if user_location and user_location.get('latitude'):
            user_lat = user_location['latitude']
            user_lng = user_location['longitude']
            search_radius_km = 50

            # Stat Card: Count of available donations
            cursor.execute("""
                SELECT COUNT(d.id) as count FROM donations d
                WHERE d.status = 'approved' AND d.latitude IS NOT NULL
                AND haversine(d.latitude, d.longitude, %s, %s) < %s
            """, (user_lat, user_lng, search_radius_km))
            result = cursor.fetchone()
            available_food_count = result['count'] if result else 0
            
            # Map Data: Get details of nearby donations
            cursor.execute("""
                SELECT d.id, d.food_name, d.latitude, d.longitude,
                       haversine(d.latitude, d.longitude, %s, %s) AS distance
                FROM donations d
                WHERE d.status = 'approved' AND d.latitude IS NOT NULL
                HAVING distance < %s
                ORDER BY distance ASC
                LIMIT 10
            """, (user_lat, user_lng, search_radius_km))
            dashboard_data['nearby_donations'] = cursor.fetchall()

        # =====================================================================
        # CORRECTED LOGIC: This should fetch the trend of ALL requests made
        # =====================================================================
        # Line Chart: Trend of ALL requests made over time
        cursor.execute("""
            SELECT 
                DATE(requested_at) AS request_date, 
                COUNT(id) AS count
            FROM requests 
            WHERE recipient_id = %s 
              AND requested_at >= CURDATE() - INTERVAL 30 DAY
            GROUP BY request_date 
            ORDER BY request_date ASC
        """, (user_id,))
        requests_trend = cursor.fetchall()
        dashboard_data['food_requests_trend'] = {
            'labels': [r['request_date'].strftime('%b %d') for r in requests_trend],
            'data': [r['count'] for r in requests_trend]
        }
    
        # Pie Chart: Food Categories successfully received
        cursor.execute("""
            SELECT d.category, COUNT(r.id) as count
            FROM requests r JOIN donations d ON r.donation_id = d.id
            WHERE r.recipient_id = %s AND r.status IN ('completed')
            GROUP BY d.category
        """, (user_id,))
        categories_data = cursor.fetchall()
        dashboard_data['food_categories_received'] = {
            'labels': [c['category'] for c in categories_data],
            'data': [c['count'] for c in categories_data]
        }
        
    except mysql.connector.Error as err:
        flash(f"Database error on dashboard: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            if cursor: cursor.close()
            conn.close()

    return render_template('user/recipient_dashboard.html', 
                           available_food_count=available_food_count,
                           dashboard_data=dashboard_data,
                           user_location=user_location)
# =====================================================================
    # --- admin_dashboard --- 
# =====================================================================

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    # Initialize all variables with safe, default values
    total_donors = 0
    total_recipients = 0
    dashboard_data = {
        'daily_donations': {'labels': [], 'data': []},
        'food_saved_trend': {'labels': [], 'data': []},
        'donation_categories': {'labels': [], 'data': []},
        'donation_hotspots': []
    }
    recent_messages = [] # Initialize the new variable
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # --- 1. Fetch Data for Stat Cards ---
        cursor.execute("SELECT COUNT(DISTINCT id) as count FROM users WHERE roles LIKE '%donor%' AND status = 'approved'")
        total_donors = cursor.fetchone()['count']
        
        cursor.execute("SELECT COUNT(DISTINCT id) as count FROM users WHERE roles LIKE '%recipient%' AND status = 'approved'")
        total_recipients = cursor.fetchone()['count']
        
        # --- 2. Fetch Data for Charts & Map ---
        # Bar Chart: Daily Donations
        cursor.execute("""
            SELECT DATE(created_at) AS donation_date, COUNT(id) AS count
            FROM donations WHERE created_at >= CURDATE() - INTERVAL 7 DAY
            GROUP BY donation_date ORDER BY donation_date ASC
        """)
        daily_donations_data = cursor.fetchall()
        dashboard_data['daily_donations'] = {
            'labels': [d['donation_date'].strftime('%b %d') for d in daily_donations_data],
            'data': [d['count'] for d in daily_donations_data]
        }

        # Line Chart: Food Saved Over Time
        cursor.execute("""
            SELECT DATE(created_at) AS donation_date, COUNT(id) AS daily_count
            FROM donations WHERE status = 'collected' AND created_at >= CURDATE() - INTERVAL 30 DAY
            GROUP BY donation_date ORDER BY donation_date ASC
        """)
        food_saved_data = cursor.fetchall()
        cumulative_food_saved = 0
        cumulative_data = []
        cumulative_labels = []
        for row in food_saved_data:
            cumulative_food_saved += row['daily_count'] * 5
            cumulative_data.append(cumulative_food_saved)
            cumulative_labels.append(row['donation_date'].strftime('%b %d'))
        dashboard_data['food_saved_trend'] = {'labels': cumulative_labels, 'data': cumulative_data}

        # Pie Chart: Donations by Category
        cursor.execute("SELECT category, COUNT(id) AS count FROM donations GROUP BY category")
        category_data = cursor.fetchall()
        dashboard_data['donation_categories'] = {
            'labels': [c['category'] for c in category_data],
            'data': [c['count'] for c in category_data]
        }

        # Map: Donation Hotspots
        cursor.execute("""
            SELECT food_name, latitude as lat, longitude as lng 
            FROM donations WHERE status = 'approved' AND latitude IS NOT NULL AND longitude IS NOT NULL
            AND created_at >= CURDATE() - INTERVAL 30 DAY
        """)
        dashboard_data['donation_hotspots'] = cursor.fetchall()

        # ==========================================================
        # THE FIX IS HERE: Add the query for recent contact messages
        # ==========================================================
        cursor.execute("""
            SELECT id, name, subject, submitted_at 
            FROM contact_messages 
            WHERE is_read = 0 
            ORDER BY submitted_at DESC 
            LIMIT 5
        """)
        recent_messages = cursor.fetchall()

    except mysql.connector.Error as err:
        flash(f"A database error occurred on the dashboard: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # Pass the new 'recent_messages' variable to the template
    return render_template('admin/dashboard.html', 
                           total_donors=total_donors,
                           total_recipients=total_recipients,
                           dashboard_data=dashboard_data,
                           recent_messages=recent_messages)

# =====================================================================
    # --- admin_approve_request --- 
# =====================================================================

@app.route('/admin/approve_request/<int:request_id>')
@login_required
@admin_required
def admin_approve_request(request_id):
    """
    Approve a recipient's request for a donation (admin only).

    - Fetches the donation linked to the given request.
    - Marks the request as 'approved'.
    - Updates the donation status to 'collected' (so it cannot be requested again).
    - Rejects all other pending requests for the same donation.
    - Logs the activity and flashes a success message.

    Parameters
    ----------
    request_id : int
        The unique ID of the request to be approved.

    Returns
    -------
    Response
        Redirects to the admin dashboard with a flash message.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # First, get the donation_id associated with this request
    cursor.execute("SELECT donation_id FROM requests WHERE id = %s", (request_id,))
    request = cursor.fetchone()
    
    if request:
        donation_id = request['donation_id']
        # Set the request status to 'approved'
        cursor.execute("UPDATE requests SET status = 'approved' WHERE id = %s", (request_id,))
        # Set the donation status to 'collected' so no one else can request it
        cursor.execute("UPDATE donations SET status = 'collected' WHERE id = %s", (donation_id,))
        # Reject all other pending requests for this same donation
        cursor.execute("UPDATE requests SET status = 'rejected' WHERE donation_id = %s AND status = 'pending'", (donation_id,))
        conn.commit()
        log_activity('Request Approved', f'Admin approved request ID {request_id}.', session['user_id'])
        flash('Request approved. The donation is now marked as collected.', 'success')
    else:
        flash('Request not found.', 'danger')

    cursor.close()
    conn.close()
    return redirect(url_for('admin_dashboard'))

# =====================================================================
    # --- admin_reject_request --- 
# =====================================================================

@app.route('/admin/reject_request/<int:request_id>', methods=['GET', 'POST']) # Allow POST
@login_required
@admin_required
def admin_reject_request(request_id):
    """
    Reject a recipient's request for a donation (admin only).

    - Handles POST requests to update the request status to 'rejected'.
    - Stores an optional rejection reason (defaults to "No reason provided.").
    - Logs the rejection activity for auditing.
    - Flashes an info message to confirm the action.

    Parameters
    ----------
    request_id : int
        The unique ID of the request to be rejected.

    Returns
    -------
    Response
        Redirects to the admin manage requests page.
    """
    if request.method == 'POST':
        rejection_reason = request.form.get('rejection_reason', 'No reason provided.')
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Update status AND the new rejection_reason field
        cursor.execute("UPDATE requests SET status = 'rejected', rejection_reason = %s WHERE id = %s", (rejection_reason, request_id))
        conn.commit()
        
        log_activity('Request Rejected', f'Admin rejected request ID {request_id} with reason: {rejection_reason}', session['user_id'])
        flash('Request has been rejected.', 'info')
        cursor.close()
        conn.close()
        return redirect(url_for('admin_manage_requests'))
        
    return redirect(url_for('admin_manage_requests'))
# =====================================================================
    # --- approve_user --- 
# =====================================================================

@app.route('/admin/approve_user/<int:user_id>')
@login_required
@admin_required
def approve_user(user_id):
    """
    Approve a user account (admin only).

    - Sets the user's status to 'approved'.
    - Logs the action and flashes a success message.
    - Redirects back to the admin dashboard.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET status = 'approved' WHERE id = %s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    log_activity('User Approved', f'User ID {user_id} approved.', session['user_id'])
    flash('User has been approved.', 'success')
    return redirect(url_for('admin_dashboard'))

# =====================================================================
    # --- approve_donation --- 
# =====================================================================
#  """
#     Approve a donation (admin only).

#     - Updates the donation status from 'pending' to 'approved'.
#     - Notifies all approved recipients about the new donation.
#     - Logs the action, flashes a success/warning message, and redirects.
#
#  """
@app.route('/admin/approve_donation/<int:donation_id>')
@login_required
@admin_required
def approve_donation(donation_id):
    conn = None
    cursor = None
    noti_cursor = None # Define it here to access in finally block
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Approve the donation
        cursor.execute("UPDATE donations SET status = 'approved' WHERE id = %s AND status = 'pending'", (donation_id,))
        if cursor.rowcount == 0:
            flash("Donation could not be approved. It might have been actioned already.", "warning")
            return redirect(url_for('admin_manage_donations'))

        # 2. Get donation name for notification
        cursor.execute("SELECT food_name FROM donations WHERE id = %s", (donation_id,))
        donation = cursor.fetchone()
        food_name = donation['food_name'] if donation else "A donation"
        
        # 3. Get all approved recipients
        cursor.execute("SELECT id FROM users WHERE roles LIKE '%recipient%' AND status = 'approved'")
        recipients = cursor.fetchall()
        
        if recipients:
            # 4. Prepare notification data for all recipients
            notification_message = f"New food available! '{food_name}' has been listed and is ready for requests."
            notification_type = 'new_donation'
            
            notification_data = []
            for recipient in recipients:
                notification_data.append((recipient['id'], notification_message, notification_type))

            # 5. Insert all notifications efficiently with executemany
            if notification_data:
                noti_query = "INSERT INTO notifications (user_id, message, notification_type) VALUES (%s, %s, %s)"
                # Using a new, non-dictionary cursor is a smart move for executemany
                noti_cursor = conn.cursor()
                
                # =======================================================
                # THE FIX IS HERE: Changed execute to executemany
                # =======================================================
                noti_cursor.executemany(noti_query, notification_data)

        # Commit all changes
        conn.commit()
        
        log_activity('Donation Approved', f'Donation ID {donation_id} ("{food_name}") approved.', session['user_id'])
        flash('Donation has been approved and all recipients have been notified.', 'success')

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
        if conn:
            conn.rollback() # Rollback changes if any error occurred
    finally:
        if cursor:
            cursor.close()
        if noti_cursor: # Also close the notification cursor
            noti_cursor.close()
        if conn and conn.is_connected():
            conn.close()
            
    return redirect(url_for('admin_manage_donations'))
# =====================================================================
    # --- create_admin --- 
# =====================================================================

@app.route('/create_admin')
def create_admin():
    password = sha256_crypt.hash('adminpass')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (username, email, password_hash, roles, status, is_admin, full_name) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                   ('admin', 'admin@app.com', password, '', 'approved', 1, 'Admin'))
    conn.commit()
    return "Admin created!"

# =====================================================================
    # --- change_password --- 
# =====================================================================

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    """
    Handles the user password change functionality.
    - GET: Displays the change password form.
    - POST: Processes the form submission.
    """
    if request.method == 'POST':
        current_password = request.form['current_password']
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']
        user_id = session['user_id']

        # Step 1: Check if the new passwords match
        if new_password != confirm_password:
            flash('New passwords do not match. Please try again.', 'danger')
            return redirect(url_for('change_password'))

        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            # Step 2: Fetch the user's current hashed password from the database
            cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
            user = cursor.fetchone()

            if not user:
                flash('An unexpected error occurred. User not found.', 'danger')
                return redirect(url_for('dashboard'))

            # Step 3: Verify if the provided current password is correct
            if sha256_crypt.verify(current_password, user['password_hash']):
                # Step 4: If correct, hash the new password
                new_password_hash = sha256_crypt.hash(new_password)

                # Step 5: Update the database with the new hashed password
                cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_password_hash, user_id))
                conn.commit()

                # Log this important security event
                log_activity('Password Changed', f'User ID {user_id} successfully changed their password.', user_id)
                
                flash('Your password has been updated successfully!', 'success')
                return redirect(url_for('profile')) # Redirect to the profile page after success
            else:
                # If the current password does not match
                flash('Incorrect current password. Please try again.', 'danger')
                return redirect(url_for('change_password'))

        except mysql.connector.Error as err:
            flash(f'Database error: {err}', 'danger')
            return redirect(url_for('change_password'))
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    # For a GET request, just render the page
    return render_template('user/change_password.html')

# ✅ Make sure this folder exists
app.config['UPLOAD_FOLDER_DONATIONS'] = os.path.join(os.getcwd(), "static", "uploads", "donations")
os.makedirs(app.config['UPLOAD_FOLDER_DONATIONS'], exist_ok=True)


# =====================================================================
    # --- allowed_file ---  and ---  save_file  ---
# =====================================================================

def allowed_file(filename):
    """Checks if the file's extension is in the allowed set."""
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_file(file, upload_folder):
    """
    Validates and saves an uploaded file to a specified folder with a unique filename.
    Returns the unique filename if successful, otherwise None.
    """
    # Check if a file object exists, if it has a name, and if its extension is allowed
    if file and file.filename and allowed_file(file.filename):
        # Sanitize the filename to prevent security issues
        filename = secure_filename(file.filename)
        # Create a unique filename using a timestamp to prevent overwrites
        unique_filename = str(int(time.time())) + '_' + filename
        
        try:
            # Construct the full path and save the file
            filepath = os.path.join(upload_folder, unique_filename)
            file.save(filepath)
            print(f"DEBUG: File successfully saved to: {filepath}")
            return unique_filename
        except Exception as e:
            print(f"ERROR: Failed to save file. Exception: {e}")
            return None
            
    # Return None if the file is missing, has no name, or is not an allowed type
    return None

# ------------------- Donation Route -------------------
# =====================================================================
    # --- new_donation --- 
# =====================================================================
# In app.py
# """
#     Handle the creation of a new food donation by a donor.

#     Workflow:
#     ----------
#     1. Role Verification:
#         - Ensures the logged-in user has the 'donor' role.
#         - If not, redirect to profile with a warning.

#     2. Handle POST request (form submission):
#         a) File Upload:
#             - Retrieve the uploaded food image file.
#             - Save it to the donations upload folder.
#         b) Form Data Extraction:
#             - Collect food details such as name, description, quantity, category,
#               expiry date, and pickup address from the request.
#         c) Geocoding:
#             - Convert the pickup address into latitude and longitude
#               using the Geoapify API.
#             - If API fails, log error but continue.
#         d) Database Actions:
#             - Insert a new donation record into the 'donations' table with status 'pending'.
#             - Create a notification for the admin about the new donation.
#             - Commit the transaction.
#         e) Logging & Feedback:
#             - Log the activity for auditing.
#             - Flash a success message and redirect donor to dashboard.

#     3. Handle GET request:
#         - Render the donation form template for the donor to fill in.

#     Returns:
#     ----------
#     - On success: Redirect to donor dashboard with success message.
#     - On failure: Redirect back to the donation form with error message.
#     - On GET request: Render 'user/donation_form.html'.

#     Exceptions:
#     ----------
#     - KeyError: Missing form data.
#     - mysql.connector.Error: Database-related issues.
#     - requests.exceptions.RequestException: API call failure for geocoding.
#     """

@app.route('/donate', methods=['GET', 'POST'])
@login_required
def new_donation():
        # Role check
    if 'donor' not in session.get('roles', []):
        flash("You must be registered as a donor to post donations.", "warning")
        return redirect(url_for('profile'))

    if request.method == 'POST':
        try:
            # --- 1. FILE UPLOAD & FORM DATA ---
            food_image_file = request.files.get('food_image')
            image_filename = save_file(food_image_file, app.config['UPLOAD_FOLDER_DONATIONS'])

            donor_id = session['user_id']
            food_name = request.form['food_name']
            description = request.form['description']
            quantity = request.form['quantity']
            category = request.form['category']
            expiry_date = request.form['expiry_date'] or None
            pickup_address = request.form['pickup_address']

            # --- 2. GEOCODING ---
            latitude, longitude = None, None
            if pickup_address:
                try:
                    address_parts = { 'text': pickup_address, 'apiKey': "8a768befe69e4c60884011c8806bf9cc" }
                    response = requests.get('https://api.geoapify.com/v1/geocode/search', params=address_parts)
                    response.raise_for_status()
                    data = response.json()
                    if data['features']:
                        properties = data['features'][0]['properties']
                        longitude = properties['lon']
                        latitude = properties['lat']
                except requests.exceptions.RequestException as e:
                    print(f"Error calling Geoapify API for donation: {e}")

            # --- 3. SAVE TO DATABASE & CREATE NOTIFICATION ---
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Action A: Insert the new donation
            query = """
                INSERT INTO donations (
                    donor_id, food_name, description, quantity, category, expiry_date, 
                    pickup_address, latitude, longitude, status, image_filename
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending', %s)
            """
            params = (donor_id, food_name, description, quantity, category, expiry_date, pickup_address, latitude, longitude, image_filename)
            cursor.execute(query, params)
            
            # Action B: Create the notification for the admin
            notification_message = f"New donation '{food_name}' from {session['username']} is pending approval."
            noti_query = "INSERT INTO notifications (user_id, message, notification_type) VALUES (%s, %s, 'new_donation')"
            noti_params = (donor_id, notification_message)
            cursor.execute(noti_query, noti_params)

            # Commit both actions at the same time
            conn.commit()

            # --- 4. LOG ACTIVITY & PROVIDE FEEDBACK ---
            log_activity('New Donation', f'User {session["username"]} created a new donation: {food_name}', donor_id)
            flash("Thank you! Your donation has been submitted for admin approval.", "success")
            
            return redirect(url_for('donor_dashboard'))

        except (KeyError, mysql.connector.Error) as e:
            print(f"ERROR during new donation: {e}")
            flash("An error occurred. Please check your input and try again.", "danger")
            return redirect(url_for('new_donation'))
        finally:
            if 'conn' in locals() and conn and conn.is_connected():
                cursor.close()
                conn.close()
        
    # GET request
    return render_template('user/donation_form.html', donation=None)

# =====================================================================
    # --- unblock_user --- 
# =====================================================================
@app.route('/admin/unblock_user/<int:user_id>')
@login_required
@admin_required
def unblock_user(user_id):
    """
    Unblock a user (admin only).

    - Changes the user's status back to 'approved'.
    - Logs the action and flashes a success/warning message.
    - Redirects to the admin manage users page.
    Sets a user's status back to 'approved'.
    """
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Get username for logging
        cursor.execute("SELECT username FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        
        if user:
            # Update the user's status back to 'approved'
            cursor.execute("UPDATE users SET status = 'approved' WHERE id = %s", (user_id,))
            conn.commit()
            
            log_activity('User Unblocked', f'Admin {session["username"]} unblocked user {user["username"]} (ID: {user_id}).', session['user_id'])
            flash(f"User {user['username']} has been successfully unblocked.", "success")
        else:
            flash("User not found.", "warning")
            
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return redirect(url_for('admin_manage_users'))

# =====================================================================
    # --- admin_delete_user --- 
# =====================================================================

@app.route('/admin/delete_user/<int:user_id>')
@login_required
@admin_required
def admin_delete_user(user_id):
    """
    Delete a user account (admin only).

    - Prevents an admin from deleting their own account.
    - Deletes the user and related data (via ON DELETE CASCADE).
    - Logs the action and flashes a success/warning message.
    - Redirects to the admin manage users page.
    """
    # Safety check: prevent an admin from deleting themselves
    if user_id == session.get('user_id'):
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for('admin_manage_users'))
        
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Get username for logging before deleting
        cursor.execute("SELECT username FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()

        if user:
            # The ON DELETE CASCADE in your database schema will handle deleting related donations/requests
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
            conn.commit()

            log_activity('User Deleted', f'Admin {session["username"]} DELETED user {user["username"]} (ID: {user_id}).', session['user_id'])
            flash(f"User {user['username']} and all their associated data have been permanently deleted.", "success")
        else:
            flash("User not found.", "warning")

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return redirect(url_for('admin_manage_users'))

# =====================================================================
    # --- browse_donations --- 
# =====================================================================
@app.route('/browse_donations')
@login_required
def browse_donations():
    if 'recipient' not in session.get('roles', []):
        flash("You are not registered as a recipient.", "warning")
        return redirect(url_for('dashboard'))

    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # First, get the current recipient's coordinates
    cursor.execute("SELECT latitude, longitude FROM users WHERE id = %s", (user_id,))
    user_location = cursor.fetchone()

    if not user_location or not user_location['latitude']:
        flash("Please update your profile with a valid address to find nearby donations.", "warning")
        return redirect(url_for('profile'))

    user_lat = user_location['latitude']
    user_lng = user_location['longitude']
    
    # ... (Your existing query to get available_donations remains the same) ...
    query = """
        SELECT d.id, d.food_name, d.quantity, d.pickup_address, d.latitude, d.longitude, 
               u.username AS donor_name, haversine(d.latitude, d.longitude, %s, %s) AS distance
        FROM donations d JOIN users u ON d.donor_id = u.id
        WHERE d.status = 'approved' AND d.latitude IS NOT NULL
        ORDER BY distance ASC
    """
    cursor.execute(query, (user_lat, user_lng))
    available_donations = cursor.fetchall()
    
    cursor.close()
    conn.close()

    # THE FIX IS HERE: Pass the user's location to the template
    return render_template('user/browse_donations.html', 
                           donations=available_donations,
                           user_location=user_location)

# =====================================================================
    # --- request_donation --- 
# =====================================================================

@app.route('/request_donation/<int:donation_id>', methods=['GET', 'POST'])
@login_required
def request_donation(donation_id):
    if 'recipient' not in session.get('roles', []):
        flash("You must be a recipient to request food.", "warning")
        return redirect(url_for('browse_donations'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Check if user has already requested this item
    cursor.execute("SELECT id FROM requests WHERE donation_id = %s AND recipient_id = %s", (donation_id, session['user_id']))
    if cursor.fetchone():
        flash("You have already requested this item.", "info")
        return redirect(url_for('browse_donations'))

    if request.method == 'POST':
        # User confirmed the request, insert into DB
        try:
            cursor.execute("INSERT INTO requests (donation_id, recipient_id, status) VALUES (%s, %s, 'pending')", (donation_id, session['user_id']))
            conn.commit()
            log_activity('Food Requested', f'User {session["username"]} requested donation ID {donation_id}.', session['user_id'])
            flash("Your request has been sent to the donor!", "success")
            return redirect(url_for('request_history'))
        except mysql.connector.Error as err:
            flash(f"Database error: {err}", "danger")
        finally:
            cursor.close()
            conn.close()
        return redirect(url_for('browse_donations'))

    # For GET request, show the confirmation page
    query = """
        SELECT d.food_name, d.quantity, d.pickup_address, u.username as donor_name
        FROM donations d JOIN users u ON d.donor_id = u.id
        WHERE d.id = %s AND d.status = 'approved'
    """
    cursor.execute(query, (donation_id,))
    donation = cursor.fetchone()
    cursor.close()
    conn.close()

    if not donation:
        flash("Donation not found or is no longer available.", "danger")
        return redirect(url_for('browse_donations'))

    return render_template('user/request_confirmation.html', donation=donation)

# =====================================================================
    # --- donation_history --- 
# =====================================================================
@app.route('/donation_history')
@login_required
def donation_history():
    if 'donor' not in session.get('roles', []):
        flash("You must be a donor to view donation history.", "warning")
        return redirect(url_for('donor_dashboard'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    donations = []
    try:
        query = """
            SELECT 
                d.*, 
                (SELECT COUNT(*) FROM requests WHERE donation_id = d.id) AS request_count,
                (SELECT COUNT(*) 
                 FROM feedback f 
                 JOIN requests r ON f.request_id = r.id 
                 WHERE r.donation_id = d.id) AS feedback_count
            FROM donations d
            WHERE d.donor_id = %s
            ORDER BY d.created_at DESC
        """
        cursor.execute(query, (session['user_id'],))
        donations = cursor.fetchall()

        # Add the full image_url to each donation object for the template
        for donation in donations:
            if donation.get('image_filename'):
                donation['image_url'] = url_for('uploaded_donation_file', filename=donation['image_filename'])
            else:
                # Provide a path to a generic placeholder image in your static folder
                donation['image_url'] = url_for('static', filename='images/placeholder-food.png')

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # The template now expects a paginated result, so we add this logic
    page = request.args.get('page', 1, type=int)
    per_page = 9 # 9 works well for a 3-column card layout
    
    start = (page - 1) * per_page
    end = start + per_page
    
    paginated_donations = donations[start:end]
    total_pages = (len(donations) + per_page - 1) // per_page

    return render_template('user/donation_history.html', 
                           donations=paginated_donations,
                           page=page,
                           total_pages=total_pages)
# =====================================================================
    # --- admin_manage_users --- 
# =====================================================================

@app.route('/admin/users')
@login_required
@admin_required
def admin_manage_users():
    """
    Display and manage non-admin users with pagination (admin only).

    - Retrieves total user count for pagination.
    - Fetches a paginated list of users (excluding admins).
    - Handles database errors gracefully.
    - Renders the manage_users template with users and pagination data.
    """
    # Get page number from query parameters, default to 1
    page = request.args.get('page', 1, type=int)
    per_page = 10 # Show 10 users per page

    users_list = []
    total_users = 0
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # First, get the total count of users for pagination logic
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE is_admin = 0")
        total_users = cursor.fetchone()['count']
        
        # Calculate the offset for the SQL query
        offset = (page - 1) * per_page

        # Fetch a specific "slice" of users for the current page
        query = "SELECT * FROM users WHERE is_admin = 0 ORDER BY created_at DESC LIMIT %s OFFSET %s"
        cursor.execute(query, (per_page, offset))
        users_list = cursor.fetchall()

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", 'danger')

        return redirect(url_for('admin_dashboard'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
    
    # Calculate total pages
    total_pages = (total_users + per_page - 1) // per_page
    
    return render_template('admin/manage_users.html', 
                           users=users_list,
                           page=page,
                           total_pages=total_pages)
# =====================================================================
    # --- uploaded_file --- 
# =====================================================================

@app.route('/uploads/donations/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
# =====================================================================
    # --- uploaded_profile_pic --- 
# =====================================================================

# Serve profile pictures
@app.route('/uploads/profiles/<filename>')
@login_required
def uploaded_profile_pic(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER_PROFILES'], filename)

# Serve license pictures (ADMIN ONLY)
# =====================================================================
    # --- uploaded_license_pic --- 
# =====================================================================

@app.route('/uploads/licenses/<filename>')
@login_required
@admin_required
def uploaded_license_pic(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER_LICENSES'], filename)
# Route for the donation details page
@app.route('/donation/<int:donation_id>')
@login_required
def donation_details(donation_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT d.*, u.username AS donor_name
        FROM donations d JOIN users u ON d.donor_id = u.id
        WHERE d.id = %s
    """
    cursor.execute(query, (donation_id,))
    donation = cursor.fetchone()
    cursor.close()
    conn.close()

    if not donation:
        flash("Donation not found.", "danger")
        return redirect(url_for('dashboard'))
    
    return render_template('public/donation_details.html', donation=donation)

# =====================================================================
    # --- profile --- 
# =====================================================================
# ROUTE 1: For VIEWING the profile (Read-Only). Clean and simple.
@app.route('/profile')
@login_required
def profile():
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Fetch all data needed to display the profile
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user_data = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if not user_data:
        flash("User not found.", "danger")
        return redirect(url_for('dashboard'))
        
    # Ensure roles is a list, even if it's empty
    if user_data.get('roles'):
        user_data['roles'] = list(user_data['roles'])
    else:
        user_data['roles'] = []

    return render_template('user/profile.html', user=user_data)


# ROUTE 2: For EDITING the profile (Handles the form).
@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user_id = session['user_id']
    
    if request.method == 'POST':
        # --- 1. Handle File Uploads ---
        profile_pic_file = request.files.get('profile_pic')
        profile_pic_filename = save_file(profile_pic_file, app.config['UPLOAD_FOLDER_PROFILES'])

        # --- 2. Get Form Data ---
        full_name = request.form['full_name']
        phone_number = request.form.get('phone_number')
        country = request.form.get('country_name')
        state = request.form.get('state_name')
        city = request.form.get('city')
        pincode = request.form.get('pincode')
        street_address = request.form.get('address')
        roles_list = request.form.getlist('roles')
        roles_str = ','.join(roles_list)

        # --- 3. Geocoding Logic with Geoapify ---
        latitude, longitude = None, None
        full_address_query = ", ".join(filter(None, [street_address, city, state, pincode, country]))
        if full_address_query:
            try:
                address_parts = {'text': full_address_query, 'apiKey': "8a768befe69e4c60884011c8806bf9cc"}
                response = requests.get('https://api.geoapify.com/v1/geocode/search', params=address_parts)
                response.raise_for_status()
                data = response.json()
                if data['features']:
                    properties = data['features'][0]['properties']
                    longitude, latitude = properties['lon'], properties['lat']
            except requests.exceptions.RequestException as e:
                print(f"Error calling Geoapify API during profile update: {e}")

        # --- 4. Update Database ---
        conn = get_db_connection()
        cursor = conn.cursor()
        update_fields = ["full_name=%s", "phone_number=%s", "address=%s", "country=%s", "state=%s", "city=%s", "pincode=%s", "roles=%s", "latitude=%s", "longitude=%s"]
        params = [full_name, phone_number, street_address, country, state, city, pincode, roles_str, latitude, longitude]
        
        if profile_pic_filename:
            update_fields.append("profile_pic_filename=%s")
            params.append(profile_pic_filename)
        
        params.append(user_id)
        query = f"UPDATE users SET {', '.join(update_fields)} WHERE id=%s"
        cursor.execute(query, tuple(params))
        conn.commit()
        cursor.close()
        conn.close()
        
        # --- 5. Update Session ---
        session['roles'] = roles_list
        if profile_pic_filename:
            session['profile_pic'] = profile_pic_filename
        session.modified = True
        
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile')) # Redirect back to the VIEW page

    # --- GET Request Logic ---
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user_data = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if user_data.get('roles'):
        user_data['roles'] = list(user_data['roles'])
    else:
        user_data['roles'] = []

    return render_template('user/edit_profile.html', user=user_data)
# ROUTE 1: For VIEWING the profile (Read-Only)
# =====================================================================
    # --- edit_profile --- 
# =====================================================================

# ROUTE 2: For EDITING the profile (The Form)
# =====================================================================
    # --- contact --- 
# =====================================================================

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        # Get form data
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')

        # Basic validation
        if not name or not email or not message:
            flash("Please fill out all required fields.", "danger")
            return redirect(url_for('contact'))
            
        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Insert the message into the new table
            query = """
                INSERT INTO contact_messages (name, email, subject, message)
                VALUES (%s, %s, %s, %s)
            """
            cursor.execute(query, (name, email, subject, message))
            conn.commit()

            # Optional: Also create an admin notification
            notification_message = f"New contact message from {name} regarding '{subject}'."
            cursor.execute("""
                INSERT INTO notifications (message, notification_type)
                VALUES (%s, 'new_user') 
            """, (notification_message,)) # Reusing 'new_user' type for now
            conn.commit()

            flash("Thank you for your message! We will get back to you shortly.", "success")
            return redirect(url_for('contact'))

        except mysql.connector.Error as err:
            flash(f"Database error: {err}", "danger")
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    # For a GET request, just render the page
    return render_template('public/contact.html')

# =====================================================================
    # --- ABOUT --- 
# =====================================================================

@app.route('/about')
def about():
    # Fetch dynamic stats for the "About Us" page
    about_stats = {}
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Meals Donated (estimate: 1 donation = 5 meals)
        cursor.execute("SELECT COUNT(*) as count FROM donations WHERE status = 'collected'")
        about_stats['meals_donated'] = cursor.fetchone()['count'] * 5
        
        # CO2 Saved (estimate: 1 meal = 2.5 lbs CO2 saved)
        about_stats['co2_saved'] = int(about_stats['meals_donated'] * 2.5)
        
        # Community Partners (Placeholder, could be a separate table later)
        about_stats['partners'] = 50 # Example static number
        
        # Active Users
        cursor.execute("SELECT COUNT(*) as count FROM users WHERE status = 'approved'")
        about_stats['active_users'] = cursor.fetchone()['count']
        
    except mysql.connector.Error as err:
        print(f"Database error on about page: {err}")
        # Provide fallback values
        about_stats = {'meals_donated': 0, 'co2_saved': 0, 'partners': 0, 'active_users': 0}
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template('public/about.html', about_stats=about_stats)

# =====================================================================
    # --- emergency_request --- 
# =====================================================================

@app.route('/emergency_request', methods=['POST'])
@login_required
def emergency_request():
    """
    Handle emergency food requests submitted by recipients.

    Workflow:
        1. Validate that the logged-in user has the 'recipient' role.
        2. Create a placeholder donation (linked to admin) to associate with the emergency request.
        3. Insert a new emergency request tied to the placeholder donation.
        4. Notify administrators about the urgent request.
        5. Commit changes and return the user to their dashboard.

    Returns:
        Redirect to the recipient dashboard with a flash message indicating success or error.
    """
    if 'recipient' not in session.get('roles', []):
        flash("You must be a recipient to make a request.", "warning")
        return redirect(url_for('recipient_dashboard'))
    
    user_id = session['user_id']
    description = request.form['description']
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # =====================================================================
        # THE FIX IS HERE: We now include 'pickup_address' in the query
        # =====================================================================
        
        # 1. Create a "placeholder" donation to link the request to.
        #    Assume the admin user has an ID of 1.
        admin_user_id = 1
        placeholder_food_name = f"Emergency Request by {session['username']}"
        placeholder_address = "To be coordinated by Admin"
        
        cursor.execute("""
            INSERT INTO donations (donor_id, food_name, description, pickup_address, status, category)
            VALUES (%s, %s, %s, %s, 'approved', 'Emergency')
        """, (admin_user_id, placeholder_food_name, description, placeholder_address))
        donation_id = cursor.lastrowid

        # 2. Create the emergency request linked to this placeholder donation
        cursor.execute("""
            INSERT INTO requests (donation_id, recipient_id, status, is_emergency)
            VALUES (%s, %s, 'pending', 1)
        """, (donation_id, user_id))
        
        # 3. Create a notification for the admin
        notification_message = f"URGENT: New emergency food request from {session['username']}."
        cursor.execute("""
            INSERT INTO notifications (user_id, message, notification_type)
            VALUES (%s, %s, 'emergency_request')
        """, (user_id, notification_message))

        conn.commit()
        flash("Your emergency request has been sent to the administrators.", "success")
        
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
            
    return redirect(url_for('recipient_dashboard'))

# =====================================================================
    # --- get_notifications --- 
# =====================================================================

@app.route('/get_notifications')
@login_required
@admin_required
def get_notifications():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Fetch unread notifications, newest first
    cursor.execute("SELECT * FROM notifications WHERE is_read = 0 ORDER BY created_at DESC")
    notifications = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(notifications=notifications, count=len(notifications))

# =====================================================================
    # --- admin_fulfill_request --- 
# =====================================================================

@app.route('/admin/fulfill_request/<int:request_id>')
@login_required
@admin_required
def admin_fulfill_request(request_id):
    """
    Allows an admin to fulfill a pending emergency request.
    Marks the request as completed, updates the donation as collected
    under the admin, logs the action, and shows a status message.
    """
    admin_user_id = session['user_id']
    conn = None
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Get the request details to find the associated donation
        cursor.execute("SELECT donation_id, recipient_id FROM requests WHERE id = %s AND is_emergency = 1 AND status = 'pending'", (request_id,))
        request_data = cursor.fetchone()

        if not request_data:
            flash("Emergency request not found or already actioned.", "danger")
            return redirect(url_for('admin_manage_requests'))

        donation_id = request_data['donation_id']
        recipient_id = request_data['recipient_id']

        # 2. Mark the request as "completed"
        cursor.execute("UPDATE requests SET status = 'completed' WHERE id = %s", (request_id,))
        
        # 3. Mark the placeholder donation as "collected" and update the donor_id to be the admin
        cursor.execute("UPDATE donations SET status = 'collected', donor_id = %s WHERE id = %s", (admin_user_id, donation_id))
        
        # 4. Get recipient username for logging
        recipient_username = "Unknown User"
        cursor.execute("SELECT username FROM users WHERE id = %s", (recipient_id,))
        user = cursor.fetchone()
        if user: 
            recipient_username = user['username']
        
        conn.commit()
        
        log_activity(
            'Emergency Request Fulfilled', 
            f'Admin {session["username"]} personally fulfilled an emergency request for {recipient_username}.',
            admin_user_id
        )
        flash("Emergency request has been successfully marked as fulfilled by you.", "success")

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
            
    return redirect(url_for('admin_manage_requests'))

# =====================================================================
    # --- forgot_password --- 
# =====================================================================

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email']
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, username FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()

        if user:
            # 1. Generate a secure, URL-safe token
            token = secrets.token_urlsafe(32)
            token_hash = sha256_crypt.hash(token)
            
            # 2. Set an expiration time (e.g., 1 hour from now)
            expires_at = datetime.utcnow() + timedelta(hours=1)
            
            # 3. Store the hashed token in the database
            cursor.execute("""
                INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
                VALUES (%s, %s, %s)
            """, (user['id'], token_hash, expires_at))
            conn.commit()

            # 4. Create the reset link and send the email
            reset_url = url_for('reset_password', token=token, _external=True)
            
            try:
                msg = Message(
                    'Your Password Reset Link for FoodSaver',
                    sender='your_email@gmail.com',
                    recipients=[email]
                )
                msg.body = f"Hi {user['username']},\n\nPlease click the link below to reset your password. This link will expire in one hour.\n\n{reset_url}\n\nIf you did not request a password reset, please ignore this email.\n\nThanks,\nThe FoodSaver Team"
                mail.send(msg)
            except Exception as e:
                print(f"Failed to send reset email: {e}")
                flash("Could not send the reset email at this time. Please contact support.", "danger")
                return redirect(url_for('forgot_password'))

        # Always show a success message to prevent email enumeration attacks
        flash("If an account with that email exists, a password reset link has been sent.", "info")
        return redirect(url_for('login'))

    return render_template('auth/forgot_password.html')

# =====================================================================
    # --- reset_password --- 
# =====================================================================

@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """
    Handles password reset using a secure token.
    - Validates the reset token against stored, unexpired records.
    - On POST: verifies passwords, updates the user's password, 
      invalidates tokens, and flashes success/failure messages.
    - On GET: renders the reset password form.
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # 1. Find the user associated with a valid, unexpired token
    valid_token_record = None
    cursor.execute("SELECT id, user_id, token_hash FROM password_reset_tokens WHERE expires_at > UTC_TIMESTAMP()")
    all_valid_tokens = cursor.fetchall()

    for record in all_valid_tokens:
        if sha256_crypt.verify(token, record['token_hash']):
            valid_token_record = record
            break # Found a match
    
    if not valid_token_record:
        flash("This password reset link is invalid or has expired.", "danger")
        return redirect(url_for('login'))

    user_id = valid_token_record['user_id']

    if request.method == 'POST':
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template('auth/reset_password.html', token=token)

        # Hash the new password and update the user's record
        new_password_hash = sha256_crypt.hash(new_password)
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_password_hash, user_id))
        
        # Invalidate all reset tokens for this user for security
        cursor.execute("DELETE FROM password_reset_tokens WHERE user_id = %s", (user_id,))
        
        conn.commit()
        cursor.close()
        conn.close()

        flash("Your password has been reset successfully! You can now log in.", "success")
        return redirect(url_for('login'))

    # For a GET request, just show the form
    cursor.close()
    conn.close()
    return render_template('auth/reset_password.html', token=token)

# =====================================================================
    # --- block_user --- 
# =====================================================================
#  """
#     Block a user account (admin only).

#     - Prevents an admin from blocking themselves.
#     - Updates the user's status to 'blocked' with an optional reason.
#     - Logs the action and flashes a success/warning message.
#     - Redirects to the admin manage users page.
#     """

@app.route('/admin/block_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def block_user(user_id):
    if user_id == session.get('user_id'):
        flash("You cannot block your own account.", "danger")
        return redirect(url_for('admin_manage_users'))

    block_reason = request.form.get('block_reason', 'No reason provided.')
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT username, email FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()

        if user:
            # Update user status
            cursor.execute("UPDATE users SET status = 'blocked', block_reason = %s WHERE id = %s", (block_reason, user_id))
            conn.commit()

            # --- NEW: SEND BLOCK NOTIFICATION EMAIL ---
            try:
                send_email(
                    to=user['email'],
                    subject="Your Account Has Been Blocked",
                    template="emails/user_blocked.html",
                    username=user['username'],
                    reason=block_reason
                )
            except Exception as e:
                print(f"Error sending block email: {e}") # Log error, but don't stop the process

            log_activity('User Blocked', f'Admin blocked user {user["username"]} with reason: {block_reason}', session['user_id'])
            flash(f"User {user['username']} has been blocked and notified.", "success")
        else:
            flash("User not found.", "warning")

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return redirect(url_for('admin_manage_users'))

# in app.py

@app.route('/blocked')
def blocked_page():
    """Displays the page for blocked users."""
    if 'blocked_user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['blocked_user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT username, block_reason FROM users WHERE id = %s", (user_id,))
    user = cursor.fetchone()
    
    # Check if they have a pending request
    cursor.execute("SELECT id FROM unblock_requests WHERE user_id = %s AND status = 'pending'", (user_id,))
    pending_request = cursor.fetchone()
    
    cursor.close()
    conn.close()

    return render_template('auth/blocked.html', user=user, pending_request=pending_request)

# =====================================================================
    # --- request_unblock --- 
# =====================================================================
@app.route('/request_unblock', methods=['POST'])
def request_unblock():
    """Handles the form submission for an unblock request."""
    if 'blocked_user_id' not in session:
        return redirect(url_for('login'))
        
    user_id = session['blocked_user_id']
    reason = request.form.get('reason')

    if not reason:
        flash("You must provide a reason for your unblock request.", "danger")
        return redirect(url_for('blocked_page'))

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check for existing pending request to prevent spam
        cursor.execute("SELECT id FROM unblock_requests WHERE user_id = %s AND status = 'pending'", (user_id,))
        if cursor.fetchone():
            flash("You already have a pending unblock request.", "warning")
            return redirect(url_for('blocked_page'))
            
        # Insert the new request
        query = "INSERT INTO unblock_requests (user_id, reason) VALUES (%s, %s)"
        cursor.execute(query, (user_id, reason))
        conn.commit()
        
        # Optionally, notify admin here via email or a new notification type

        flash("Your request to unblock your account has been submitted for review.", "success")
        session.pop('blocked_user_id', None) # Clear the session key
        
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
        return redirect(url_for('blocked_page'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
            
    return redirect(url_for('login'))

# ----------------------------------
# in app.py

@app.route('/admin/unblock_requests')
@login_required
@admin_required
def admin_manage_unblock_requests():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Join with users table to get usernames
    query = """
        SELECT ur.*, u.username, u.email 
        FROM unblock_requests ur
        JOIN users u ON ur.user_id = u.id
        ORDER BY ur.created_at DESC
    """
    cursor.execute(query)
    requests = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_unblock_requests.html', requests=requests)

@app.route('/admin/unblock_requests/approve/<int:request_id>', methods=['POST'])
@login_required
@admin_required
def approve_unblock_request(request_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Get user_id from the request
    cursor.execute("SELECT user_id FROM unblock_requests WHERE id = %s", (request_id,))
    req = cursor.fetchone()
    if req:
        # Update user status to 'approved'
        cursor.execute("UPDATE users SET status = 'approved', block_reason = NULL WHERE id = %s", (req['user_id'],))
        # Update request status
        cursor.execute("UPDATE unblock_requests SET status = 'approved', reviewed_at = NOW(), reviewed_by_admin_id = %s WHERE id = %s", (session['user_id'], request_id))
        conn.commit()
        flash("User has been unblocked.", "success")
    cursor.close()
    conn.close()
    return redirect(url_for('admin_manage_unblock_requests'))

# You can create a similar route for rejecting a request

# =====================================================================
    # --- admin_manage_donations --- 
# =====================================================================
@app.route('/admin/donations')
@login_required
@admin_required
def admin_manage_donations():
    """
    Display and manage donations with pagination (admin only).

    - Retrieves total donation count for pagination.
    - Fetches a paginated list of donations with donor names.
    - Handles database errors gracefully.
    - Renders the manage_donations template with donations and pagination data.
    """
    page = request.args.get('page', 1, type=int)
    per_page = 10

    donations_list = []
    total_donations = 0
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Get total count for pagination
        cursor.execute("SELECT COUNT(*) as count FROM donations")
        result = cursor.fetchone()
        if result:
            total_donations = result['count']
        
        # Calculate offset
        offset = (page - 1) * per_page
        
        # Fetch the paginated list of donations
        query = """
            SELECT d.*, u.username AS donor_name
            FROM donations d JOIN users u ON d.donor_id = u.id
            ORDER BY d.created_at DESC LIMIT %s OFFSET %s
        """
        cursor.execute(query, (per_page, offset))
        donations_list = cursor.fetchall()
                
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", 'danger')
        return redirect(url_for('admin_dashboard'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
            
    # Calculate total pages
    total_pages = (total_donations + per_page - 1) // per_page

    return render_template('admin/manage_donations.html', 
                           donations=donations_list,
                           page=page,
                           total_pages=total_pages)

# =====================================================================
    # --- reject_donation --- 
# =====================================================================

@app.route('/admin/reject_donation/<int:donation_id>', methods=['GET', 'POST']) # Allow POST
@login_required
@admin_required
def reject_donation(donation_id):
    """
    Reject a donation (admin only).

    - Updates the donation status to 'cancelled' with an optional rejection reason.
    - Logs the action and flashes a success/warning message.
    - Redirects to the admin manage donations page.
    """
    if request.method == 'POST':
        rejection_reason = request.form.get('rejection_reason', 'No reason provided.')
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT food_name FROM donations WHERE id = %s", (donation_id,))
        donation = cursor.fetchone()
        if donation:
            # Update status AND the new rejection_reason field
            cursor.execute("UPDATE donations SET status = 'cancelled', rejection_reason = %s WHERE id = %s", (rejection_reason, donation_id))
            conn.commit()
            log_activity('Donation Rejected', f'Admin rejected donation "{donation["food_name"]}" with reason: {rejection_reason}', session['user_id'])
            flash(f"Donation '{donation['food_name']}' has been rejected.", "success")
        else:
            flash("Donation not found.", "warning")
        
        cursor.close()
        conn.close()
        return redirect(url_for('admin_manage_donations'))
    
    # The GET part can be removed or can redirect to the manage page.
    return redirect(url_for('admin_manage_donations'))
# =====================================================================
    # --- admin_delete_donation --- 
# =====================================================================

@app.route('/admin/delete_donation/<int:donation_id>')
@login_required
@admin_required
def admin_delete_donation(donation_id):
    """
    Permanently deletes a donation and its related requests from the database.
    """
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Get donation info for logging before deleting
        cursor.execute("SELECT food_name FROM donations WHERE id = %s", (donation_id,))
        donation = cursor.fetchone()
        
        if donation:
            # The 'ON DELETE CASCADE' in your requests table's foreign key
            # will automatically delete all requests associated with this donation.
            cursor.execute("DELETE FROM donations WHERE id = %s", (donation_id,))
            conn.commit()
            
            log_activity('Donation Deleted', f'Admin {session["username"]} DELETED donation "{donation["food_name"]}" (ID: {donation_id}).', session['user_id'])
            flash(f"Donation '{donation['food_name']}' and all its requests have been permanently deleted.", "success")
        else:
            flash("Donation not found.", "warning")

    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # Redirect back to the page the admin was on, if possible
    return redirect(request.referrer or url_for('admin_manage_donations'))

# =====================================================================
    # --- admin_manage_requests --- 
# =====================================================================

@app.route('/admin/requests')
@login_required
@admin_required
def admin_manage_requests():
    """
    Display and manage donation requests with pagination (admin only).

    - Retrieves total request count for pagination.
    - Fetches a paginated list of requests with donation and user details.
    - Orders requests by emergency status, pending status, and request date.
    - Renders the manage_requests template with requests and pagination data.
    """
    # Get page number from URL query, default to 1
    page = request.args.get('page', 1, type=int)
    per_page = 10 # Number of items to show per page

    all_requests = []
    total_requests = 0
    conn = None
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # First, get the total count of all requests for pagination logic
        cursor.execute("SELECT COUNT(*) as count FROM requests")
        result = cursor.fetchone()
        if result:
            total_requests = result['count']
        
        # Calculate the offset to skip records for previous pages
        offset = (page - 1) * per_page

        # Fetch the specific slice of requests for the current page
        query = """
            SELECT 
                r.id, r.status, r.requested_at, r.is_emergency,
                d.food_name, d.description as donation_description,
                recipient.username AS recipient_name,
                donor.username AS donor_name
            FROM requests r
            JOIN donations d ON r.donation_id = d.id
            JOIN users recipient ON r.recipient_id = recipient.id
            JOIN users donor ON d.donor_id = donor.id
            ORDER BY r.is_emergency DESC, 
                     CASE r.status WHEN 'pending' THEN 1 ELSE 2 END, 
                     r.requested_at DESC
            LIMIT %s OFFSET %s
        """
        cursor.execute(query, (per_page, offset))
        all_requests = cursor.fetchall()
    
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
        return redirect(url_for('admin_dashboard'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
    
    # Calculate the total number of pages
    total_pages = (total_requests + per_page - 1) // per_page
    
    # Pass all the necessary data to the template
    return render_template('admin/manage_requests.html', 
                           requests=all_requests,
                           page=page,
                           total_pages=total_pages)

# =====================================================================
    # --- mark_as_received --- 
# =====================================================================

@app.route('/mark_as_received/<int:request_id>')
@login_required
def mark_as_received(request_id):
    user_id = session['user_id']
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Ensure the current user is the one who made the request and it's approved
        cursor.execute("UPDATE requests SET status = 'completed' WHERE id = %s AND recipient_id = %s AND status = 'approved'", (request_id, user_id))
        conn.commit()
        if cursor.rowcount > 0:
            flash("Thank you for confirming receipt! You can now provide feedback.", "success")
        else:
            flash("Request not found or could not be updated at this time.", "danger")
    except mysql.connector.Error as err:
        flash(f"Database error: {err}", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
    return redirect(url_for('request_history'))

# =====================================================================
    # --- provide_feedback --- 
# =====================================================================
@app.route('/feedback/<int:request_id>', methods=['GET', 'POST'])
@login_required
def provide_feedback(request_id):
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Verify that the user is allowed to give feedback for this request
    cursor.execute("""
        SELECT d.food_name FROM requests r JOIN donations d ON r.donation_id = d.id
        WHERE r.id = %s AND r.recipient_id = %s AND r.status = 'completed'
    """, (request_id, user_id))
    donation = cursor.fetchone()

    # Check if feedback already exists
    cursor.execute("SELECT id FROM feedback WHERE request_id = %s", (request_id,))
    existing_feedback = cursor.fetchone()

    if not donation or existing_feedback:
        flash("You are not eligible to provide feedback for this request, or feedback has already been submitted.", "warning")
        cursor.close()
        conn.close()
        return redirect(url_for('request_history'))

    if request.method == 'POST':
        rating = request.form.get('rating')
        comment = request.form.get('comment')
        
        # Insert feedback into the database
        cursor.execute("""
            INSERT INTO feedback (request_id, rating, comment, given_by_id)
            VALUES (%s, %s, %s, %s)
        """, (request_id, rating, comment, user_id))
        conn.commit()
        
        flash("Thank you for your valuable feedback!", "success")
        cursor.close()
        conn.close()
        return redirect(url_for('request_history'))

    # For a GET request, show the form
    cursor.close()
    conn.close()
    return render_template('user/feedback_form.html', donation=donation)

# =====================================================================
    # --- request_history --- 
# =====================================================================
# """
#     Display the logged-in recipient's donation request history.

#     - Ensures the user has the 'recipient' role.
#     - Updates status of any pending emergency requests that have been fulfilled.
#     - Fetches all past requests with donation, donor, and feedback info.
#     - Renders the request_history template with the retrieved data.
#     """

@app.route('/request_history')
@login_required
def request_history():
    if 'recipient' not in session.get('roles', []):
        flash("You must be a recipient to view request history.", "warning")
        return redirect(url_for('dashboard'))
       
    user_id = session['user_id']
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Your existing logic to update emergency requests...
        cursor.execute("""
            UPDATE requests SET status='completed' WHERE recipient_id=%s AND is_emergency=1 AND status='pending' AND donation_id IN (
                SELECT id FROM donations WHERE status='collected'
            )
        """,(user_id,))
        conn.commit()

        # Fetch the requests as you did before
        query = """
            SELECT r.id AS request_id, r.status, r.requested_at, r.rejection_reason, d.food_name,
                   u.username AS donor_name,
                   (SELECT COUNT(*) FROM feedback WHERE request_id = r.id) AS feedback_given
            FROM requests AS r
            JOIN donations AS d ON r.donation_id = d.id
            JOIN users AS u ON d.donor_id = u.id
            WHERE r.recipient_id = %s ORDER BY r.requested_at DESC
        """
        cursor.execute(query, (user_id,))
        requests_data = cursor.fetchall()
        
        # =====================================================================
        # THE FIX FOR TIMEZONE IS HERE
        # =====================================================================
        # Define the UTC and IST timezones
        utc_zone = pytz.utc
        ist_zone = pytz.timezone('Asia/Kolkata')

        for request in requests_data:
            # Assume the DB time is naive but represents UTC.
            # Localize it to UTC, then convert to IST.
            utc_time = request['requested_at'].replace(tzinfo=utc_zone)
            request['requested_at'] = utc_time.astimezone(ist_zone)
        # =====================================================================

    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template('user/request_history.html', requests=requests_data)
# =====================================================================
    # --- donation_feedback --- 
# =====================================================================
@app.route('/donation_feedback/<int:donation_id>')
@login_required
def donation_feedback(donation_id):
    # Security check: ensure the current user is the owner of the donation
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # First, get the main donation details
    cursor.execute("SELECT food_name FROM donations WHERE id = %s AND donor_id = %s", (donation_id, user_id))
    donation = cursor.fetchone()
    
    if not donation:
        flash("Donation not found or you do not have permission to view it.", "danger")
        return redirect(url_for('donation_history'))
        
    # Now, fetch the feedbacks associated with this donation
    feedback_query = """
        SELECT f.rating, f.comment, u.username as recipient_name
        FROM feedback f
        JOIN requests r ON f.request_id = r.id
        JOIN users u ON f.given_by_id = u.id
        WHERE r.donation_id = %s AND f.comment IS NOT NULL AND f.comment != ''
    """
    cursor.execute(feedback_query, (donation_id,))
    feedbacks = cursor.fetchall()
    
    cursor.close()
    conn.close()

    return render_template('user/view_feedback.html', 
                           donation=donation, 
                           feedbacks=feedbacks)

@app.route('/get_user_notifications')
@login_required
def get_user_notifications():
    """
    Retrieve unread notifications for the logged-in user.

    - Admin users do not receive notifications through this endpoint.
    - Returns a JSON object containing the unread notifications and their count.
    """
    # Don't show notifications to admins in the user bell
    if session.get('is_admin'):
        return jsonify(notifications=[], count=0)
        
    user_id = session['user_id']
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM notifications WHERE is_read = 0 AND user_id = %s ORDER BY created_at DESC", (user_id,))
    notifications = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(notifications=notifications, count=len(notifications))

from flask import jsonify # <-- Make sure to import jsonify

@app.route('/api/cancel_request', methods=['POST'])
@login_required
def cancel_request_api():
    if 'recipient' not in session.get('roles', []):
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    request_id = request.json.get('request_id')
    user_id = session['user_id']

    if not request_id:
        return jsonify({'success': False, 'message': 'Request ID is missing.'}), 400

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # IMPORTANT: Also check that the request belongs to the logged-in user!
        # This prevents a user from cancelling someone else's request.
        query = """
            UPDATE requests 
            SET status = 'cancelled' 
            WHERE id = %s AND recipient_id = %s AND status = 'pending'
        """
        cursor.execute(query, (request_id, user_id))
        
        # Check if a row was actually updated
        if cursor.rowcount > 0:
            conn.commit()
            log_activity('Request Cancelled', f'Recipient cancelled request ID {request_id}.', user_id)
            return jsonify({'success': True, 'message': 'Request cancelled successfully.'})
        else:
            conn.rollback()
            return jsonify({'success': False, 'message': 'Request could not be cancelled. It may have already been processed or does not exist.'}), 404
            
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'success': False, 'message': f'An error occurred: {e}'}), 500
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == '__main__':
    app.run(debug=True)