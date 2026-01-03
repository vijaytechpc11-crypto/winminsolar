from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, send_file
from werkzeug.utils import secure_filename
from flask_login import login_user, logout_user, login_required, current_user
from app_init import db, login_manager, limiter
from models import User, CalculationLog, LoginLog, SolarPricing, AuthLog, Quotation, TermsConfig
from fpdf import FPDF
import io
import csv
import os
import json
from datetime import datetime

auth_bp = Blueprint('auth', __name__)
main_bp = Blueprint('main', __name__)
@main_bp.route('/admin/app-management')
@login_required
def admin_app_mgmt():
    if current_user.role != 'admin':
        return redirect(url_for('main.calculate'))
    
    configs = SolarPricing.query.order_by(SolarPricing.kw).all()
    terms = TermsConfig.query.first()
    
    return render_template('admin_app_mgmt.html', configs=configs, terms=terms)

@main_bp.route('/admin/add-pricing', methods=['POST'])
@login_required
@limiter.limit("30 per minute")
def add_solar_pricing():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        s_type = request.form.get('system_type')
        kw = float(request.form.get('kw'))
        price_range = request.form.get('price_range', '')
        
        subsidy_amt = float(request.form.get('subsidy_amount') or 0.0)
        total_amt_val = float(request.form.get('total_amount') or 0.0)
        
        # Create new config (Allow multiple entries for same KW)
        config = SolarPricing(
            system_type=s_type, 
            kw=kw, 
            price_range=price_range,
            subsidy_amount=subsidy_amt,
            total_amount=total_amt_val
        )
            
        items = []
        for i in range(1, 10):
            desc = request.form.get(f'desc_{i}', '')
            qty = request.form.get(f'qty_{i}', '')
            # Price is removed from UI, set to 0
            items.append({'desc': desc, 'qty': qty, 'price': 0})
            
        config.items_json = json.dumps(items)
        
        db.session.add(config)
        db.session.commit()
        flash(f'New configuration for {kw}kW ({s_type}) added!', 'success')
        
    except Exception as e:
        flash(f'Error saving configuration: {str(e)}', 'danger')
        
    return redirect(url_for('main.admin_app_mgmt'))

@main_bp.route('/admin/get-pricing/<int:id>')
@login_required
def get_solar_pricing(id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    config = SolarPricing.query.get_or_404(id)
    return jsonify({
        'id': config.id,
        'system_type': config.system_type,
        'kw': config.kw,
        'price_range': config.price_range,
        'subsidy_amount': config.subsidy_amount,
        'total_amount': config.total_amount,
        'items': json.loads(config.items_json)
    })

@main_bp.route('/admin/edit-pricing/<int:id>', methods=['POST'])
@login_required
def edit_solar_pricing(id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    
    try:
        config = SolarPricing.query.get_or_404(id)
        
        config.kw = float(request.form.get('kw'))
        config.price_range = request.form.get('price_range', '')
        config.subsidy_amount = float(request.form.get('subsidy_amount') or 0.0)
        config.total_amount = float(request.form.get('total_amount') or 0.0)
        
        items = []
        for i in range(1, 10):
            desc = request.form.get(f'desc_{i}', '')
            qty = request.form.get(f'qty_{i}', '')
            items.append({'desc': desc, 'qty': qty, 'price': 0})
            
        config.items_json = json.dumps(items)
        
        db.session.commit()
        flash(f'Configuration for {config.kw}kW updated!', 'success')
    except Exception as e:
        flash(f'Error updating configuration: {str(e)}', 'danger')
        
    return redirect(url_for('main.admin_app_mgmt'))
@main_bp.route('/admin/delete-pricing/<int:id>', methods=['POST'])
@login_required
def delete_solar_pricing(id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    config = SolarPricing.query.get_or_404(id)
    db.session.delete(config)
    db.session.commit()
    flash('Configuration deleted.', 'success')
    return redirect(url_for('main.admin_app_mgmt'))

@main_bp.route('/admin/backup-config', methods=['POST'])
@login_required
@limiter.limit("10 per hour")
def backup_config():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    backup_key = request.form.get('backup_key', 'default')
    
    # Imports for encryption
    from cryptography.fernet import Fernet
    import hashlib
    import base64
    
    # Derive safe 32-byte URL-safe base64 key
    key_hash = hashlib.sha256(backup_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_hash)
    cipher = Fernet(fernet_key)
    
    configs = SolarPricing.query.all()
    data = []
    for c in configs:
        data.append({
            'system_type': c.system_type,
            'kw': c.kw,
            'items_json': c.items_json,
            'price_range': c.price_range,
            'subsidy_amount': c.subsidy_amount,
            'total_amount': c.total_amount
        })
        
    backup_payload = {
        'meta': {
            'generated_at': datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'),
            'generated_by': current_user.username
            # We don't store the key anymore, the encryption is the proof
        },
        'data': data
    }
    
    # Serialize to JSON bytes
    json_bytes = json.dumps(backup_payload).encode('utf-8')
    
    # Encrypt
    encrypted_data = cipher.encrypt(json_bytes)
    
    output = io.BytesIO()
    output.write(encrypted_data)
    output.seek(0)
    
    # Using .dat extension to indicate it's not a plain text file
    filename = f"AppConfig_Backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.dat"
    return send_file(output, mimetype='application/octet-stream', as_attachment=True, download_name=filename)

@main_bp.route('/admin/restore-config', methods=['POST'])
@login_required
@limiter.limit("3 per hour")
def restore_config():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        backup_file = request.files.get('backup_file')
        input_key = request.form.get('backup_key')
        
        if not backup_file or not input_key:
            flash('Please provide both the backup file and the security key.', 'danger')
            return redirect(url_for('main.admin_app_mgmt'))
            
        # Imports for encryption
        from cryptography.fernet import Fernet, InvalidToken
        import hashlib
        import base64
        
        # Derive key
        key_hash = hashlib.sha256(input_key.encode()).digest()
        fernet_key = base64.urlsafe_b64encode(key_hash)
        cipher = Fernet(fernet_key)
        
        # Read Encrypted Data
        encrypted_data = backup_file.read()
        
        try:
            # Decrypt
            decrypted_data = cipher.decrypt(encrypted_data)
            content = json.loads(decrypted_data.decode('utf-8'))
        except InvalidToken:
            flash('Incorrect Security Key! Unable to decrypt backup.', 'danger')
            return redirect(url_for('main.admin_app_mgmt'))
        except Exception:
            flash('Corrupt or invalid backup file.', 'danger')
            return redirect(url_for('main.admin_app_mgmt'))
        
        # Verify Structure
        if 'meta' not in content or 'data' not in content:
            flash('Invalid backup content structure.', 'danger')
            return redirect(url_for('main.admin_app_mgmt'))
            
        # Restore Data
        try:
            # Delete all existing
            SolarPricing.query.delete()
            
            # Add new entries
            count = 0
            for item in content['data']:
                new_config = SolarPricing(
                    system_type=item.get('system_type'),
                    kw=item.get('kw'),
                    items_json=item.get('items_json'),
                    price_range=item.get('price_range'),
                    subsidy_amount=item.get('subsidy_amount'),
                    total_amount=item.get('total_amount', 0.0)
                )
                db.session.add(new_config)
                count += 1
                
            db.session.commit()
            flash(f'Successfully restored {count} configurations from secure backup!', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash(f'Database error during restore: {str(e)}', 'danger')
            
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'danger')
        
    return redirect(url_for('main.admin_app_mgmt'))

@main_bp.route('/admin/update-terms', methods=['POST'])
@login_required
@limiter.limit("10 per minute")
def update_terms_config():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    try:
        terms = TermsConfig.query.first()
        if not terms:
            terms = TermsConfig()
            db.session.add(terms)
            
        terms.gst = request.form.get('gst')
        terms.installation = request.form.get('installation')
        terms.payment = request.form.get('payment')
        terms.delivery_period = request.form.get('delivery_period')
        terms.validity = request.form.get('validity')
        terms.delivery_charges = request.form.get('delivery_charges')
        terms.closing_text = request.form.get('closing_text')
        
        db.session.commit()
        flash('Terms & Conditions updated successfully!', 'success')
        
    except Exception as e:
        flash(f'Error updating terms: {str(e)}', 'danger')
        
    return redirect(url_for('main.admin_app_mgmt'))
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@auth_bp.route('/', methods=['GET', 'POST'])
@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('main.dashboard'))
        return redirect(url_for('main.calculate'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            # Record Login in AuthLog (Success)
            log = AuthLog(username=user.username, status='Success', ip_address=request.remote_addr, user_id=user.id)
            db.session.add(log)
            # Also keep old log if anyone uses it directly (optional but good for safety)
            old_log = LoginLog(user_id=user.id)
            db.session.add(old_log)
            
            db.session.commit()
            
            if user.role == 'admin':
                return redirect(url_for('main.dashboard'))
            else:
                return redirect(url_for('main.calculate'))
        else:
            # Record Failed Login
            log = AuthLog(username=username, status='Failed', ip_address=request.remote_addr)
            db.session.add(log)
            db.session.commit()
            flash('Login Unsuccessful. Please check username and password', 'danger')
            
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

@main_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('main.calculate'))
        
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good Morning"
    elif 12 <= hour < 17:
        greeting = "Good Afternoon"
    else:
        greeting = "Good Evening"
        
    return render_template('dashboard.html', greeting=greeting)

@main_bp.route('/profile')
@login_required
def profile():
    # User Management tab for employees (view own details)
    return render_template('profile.html', user=current_user)

# --- CALCULATION LOGIC ---

def calculate_bill_cost(units):
    """Calculates the cost for a given number of units based on slabs."""
    if units <= 0: return 0.0
    
    slabs = [
        (100, 0.00),   # First 100 units
        (300, 4.70),   # Next 300 (101-400)
        (100, 6.30),   # Next 100 (401-500)
        (100, 8.40),   # Next 100 (501-600)
        (200, 9.45),   # Next 200 (601-800)
        (200, 10.50),  # Next 200 (801-1000)
        (float('inf'), 11.55) # Above 1000
    ]
    
    cost = 0.0
    remaining_units = units
    
    for slab_size, rate in slabs:
        if remaining_units <= 0:
            break
        
        if remaining_units <= slab_size:
            cost += remaining_units * rate
            remaining_units = 0
        else:
            cost += slab_size * rate
            remaining_units -= slab_size
            
    return cost

def get_slab_breakdown(units):
    slabs_def = [
        (100, 0.00, "1 – 100"),
        (300, 4.70, "101 – 400"),
        (100, 6.30, "401 – 500"),
        (100, 8.40, "501 – 600"),
        (200, 9.45, "601 – 800"),
        (200, 10.50, "801 – 1000"),
        (float('inf'), 11.55, "1001 – above")
    ]
    
    breakdown = []
    remaining_units = units
    
    for slab_size, rate, label in slabs_def:
        if remaining_units <= 0:
            breakdown.append({'label': label, 'units': 0, 'rate': rate, 'cost': 0.00})
            continue
            
        if remaining_units <= slab_size:
            used = remaining_units
            c = used * rate
            breakdown.append({'label': label, 'units': used, 'rate': rate, 'cost': c})
            remaining_units = 0
        else:
            used = slab_size
            c = used * rate
            breakdown.append({'label': label, 'units': used, 'rate': rate, 'cost': c})
            remaining_units -= slab_size
            
    # Fill remaining empty slabs
    while len(breakdown) < len(slabs_def):
        idx = len(breakdown)
        breakdown.append({'label': slabs_def[idx][2], 'units': 0, 'rate': slabs_def[idx][1], 'cost': 0.00})
        
    return breakdown

@main_bp.route('/calculate', methods=['GET', 'POST'])
@login_required
def calculate():
    result = None
    if request.method == 'POST':
        try:
            total_amount = float(request.form.get('amount'))
            billing_days = int(request.form.get('billing_days', 60))
            
            # Logic: Start from unit 1, increment until cost > amount
            units = 0
            cost = 0.0
            
            # Optimization: Check if amount is insanely high to prevent infinite loop hang (unlikely with this usage but good practice)
            # 1,00,000 INR is roughly 8000 units. A loop up to 10000 is fast. 
            
            current_test_units = 1
            while True:
                c = calculate_bill_cost(current_test_units)
                if c > total_amount:
                    break
                units = current_test_units
                cost = c
                current_test_units += 1
                
                # Safety break
                if current_test_units > 100000: # 100k units is huge bill
                     break

            units_per_day = round(units / billing_days, 4) if billing_days > 0 else 0
            
            result = {
                'estimated_total_units': units,
                'units_per_day': units_per_day,
                'billing_days': billing_days,
                'estimated_bill_used': f"{cost:.2f}",
                'slab_breakdown': get_slab_breakdown(units),
                'amount_input': total_amount
            }
            
            # Save to DB
            log = CalculationLog(
                user_id=current_user.id,
                input_amount=total_amount,
                billing_days=billing_days,
                calculated_units=units,
                calculated_cost=cost
            )
            db.session.add(log)
            db.session.commit()
            
        except ValueError:
            flash("Invalid input")

    # Fetch all pricing configs for the quotation system
    configs = SolarPricing.query.order_by(SolarPricing.kw).all()
    # Serialize items_json for JS usage
    configs_data = {}
    for c in configs:
        if c.system_type not in configs_data:
            configs_data[c.system_type] = []
        configs_data[c.system_type].append({
            'id': c.id,
            'kw': c.kw,
            'price_range': c.price_range,
            'items': json.loads(c.items_json)
        })

    return render_template('calculation.html', result=result, configs_data=configs_data)





@main_bp.route('/generate_solar_quotation_pdf', methods=['POST'])
@login_required
def generate_solar_quotation_pdf():
    # 1. Collect Form Data
    c_name = request.form.get('customer_name', '')
    c_salutation = request.form.get('customer_salutation', '')
    c_address = request.form.get('customer_address', '')
    c_mobile = request.form.get('customer_mobile', '')
    
    selected_type = request.form.get('selected_system_type', 'on_grid')
    try:
        user_budget = float(request.form.get('total_amount', '0'))
    except ValueError:
        user_budget = 0.0

    # Retrieve Configs from DB
    configs = SolarPricing.query.filter_by(system_type=selected_type).all()
    
    selected_config = None
    
    # Logic to select best config (Mirrors JS logic)
    # 1. Parse Ranges
    candidates = []
    for c in configs:
        min_p = 0
        max_p = 0
        
        # Check Price Range FIRST (Priority)
        if c.price_range:
            # Parse 100000-200000
            import re
            nums = [float(n) for n in re.findall(r'\d+', c.price_range.replace(',', ''))]
            if len(nums) >= 2:
                min_p = min(nums)
                max_p = max(nums)
            elif len(nums) == 1:
                min_p = nums[0]
                max_p = nums[0]

        # Fallback to Items Sum if range invalid
        if min_p == 0 and max_p == 0:
            items_sum = 0
            try:
                c_items = json.loads(c.items_json) if c.items_json else []
                for it in c_items:
                    items_sum += float(it.get('price', 0))
            except:
                pass
                
            if items_sum > 0:
                min_p = items_sum
                max_p = items_sum
        
        if min_p > 0:
            candidates.append({'conf': c, 'min': min_p, 'max': max_p, 'kw': c.kw})
            
    # 2. Strict Range Check
    inside_range = [cand for cand in candidates if cand['min'] <= user_budget <= cand['max']]
    
    if inside_range:
        # Sort by KW desc
        inside_range.sort(key=lambda x: x['kw'], reverse=True)
        selected_config = inside_range[0]['conf']
    elif candidates:
        # 3. Fallback: Min Distance
        # Sort by min price
        candidates.sort(key=lambda x: x['min'])
        
        if user_budget < candidates[0]['min']:
            selected_config = candidates[0]['conf']
        elif user_budget > candidates[-1]['max']:
            selected_config = candidates[-1]['conf']
        else:
            # Gap logic
            best_cand = None
            min_dist = float('inf')
            
            for cand in candidates:
                dist = 0
                if user_budget < cand['min']:
                    dist = cand['min'] - user_budget
                elif user_budget > cand['max']:
                    dist = user_budget - cand['max']
                
                if dist < min_dist:
                    min_dist = dist
                    best_cand = cand
                elif dist == min_dist:
                    # Tie break: Higher KW
                    if best_cand and cand['kw'] > best_cand['kw']:
                        best_cand = cand
            
            if best_cand:
                selected_config = best_cand['conf']
    
    # Defaults if nothing found (shouldn't happen if candidates exist)
    system_kw = 0
    items = []
    
    if selected_config:
        system_kw = selected_config.kw
        try:
            loaded_items = json.loads(selected_config.items_json)
            # Format: (sl, desc, qty, price)
            for idx, item in enumerate(loaded_items):
                items.append((idx + 1, item.get('desc', ''), item.get('qty', ''), item.get('price', 0)))
        except:
            pass
            
    # Subsidy Logic (Prioritize Manual DB Value -> Then Calc)
    subsidy_amount = 0
    manual_total = 0
    
    if selected_config:
        subsidy_amount = selected_config.subsidy_amount if selected_config.subsidy_amount else 0
        manual_total = selected_config.total_amount if selected_config.total_amount else 0
        
    # If no manual subsidy and On Grid, use auto logic
    if subsidy_amount == 0 and selected_type == 'on_grid' and system_kw > 0:
        if system_kw <= 1:
            subsidy_amount = 30000
        elif system_kw <= 2:
            subsidy_amount = 60000
        elif system_kw <= 3:
            subsidy_amount = 78000
        else:
            subsidy_amount = 78000
            
    subsidy = str(subsidy_amount)
    
    # Total Amount Logic
    # Priority 1: Manual Total from DB
    if manual_total > 0:
        total_amt = str(manual_total)
    else:
        # Priority 2: Sum of Items
        calc_total = 0
        for _, _, _, p in items:
            try:
                calc_total += float(p)
            except:
                pass
                
        if calc_total > 0:
            total_amt = str(calc_total)
        else:
            # Priority 3: User Budget (Fallback)
            total_amt = str(user_budget)
            
    # Company Data (Hardcoded based on image provided)
    company = {
        "name": "WINMIN SOLAR",
        "address": "66, Kaveri Complex"
        "No: 96, Nungambakkam"
        "High Road, Nungambakkam Chennai - 600034.",
        "phone": "+9144 42107770",
        "mobile": "+91-9884777760",
        "email": "solar@winmin.in",
        "website": "www.winminsolar.in",
    }
    signatory = {
        "name": current_user.name,
        "designation": current_user.designation,
        "phone": current_user.mobile if current_user.mobile else ""
    }
    bank = {
        "name": "KVB Nungambakkam Branch",
        "ac_no": "1752135000005682",
        "ifsc": "KVBL0001752",
        "gst": "33AICPP2751K2Z8"
    }
    
    # 2. Init PDF
    pdf = FPDF(orientation='P', unit='mm', format='A4')
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # Set Margins
    pdf.set_margins(10, 10, 10)
    
    # --- HEADER ---
    # Logo (Left)
    if os.path.exists('static/winmin_logo.png'):
        pdf.image('static/winmin_logo.png', x=10, y=5, w=50)
    
    # Company Details (Right)
    pdf.set_font("Times", 'B', 12)
    pdf.set_xy(80, 10)
    pdf.cell(0, 5, txt=company['name'], ln=1, align='R')
    
    pdf.set_font("Times", '', 9)
    # Address wraps? Or just multi-cell specific width
    pdf.set_xy(100, 16)
    pdf.multi_cell(0, 4, txt=company['address'], align='R')
    
    pdf.set_xy(100, pdf.get_y())
    pdf.cell(0, 4, txt=f"Cell:{company['mobile']} Email id: {company['email']}", ln=1, align='R')
    
    # Website (Blue Underline)
    pdf.set_xy(100, pdf.get_y())
    pdf.set_text_color(0, 0, 255)
    pdf.set_font("Times", 'U', 9)
    pdf.cell(0, 4, txt=f"website:{company['website']}", ln=1, align='R', link=f"http://{company['website']}")
    pdf.set_text_color(0, 0, 0) # Reset
    
    pdf.ln(3) # Reduced from 5 (Header gap)
    
    # Quotation Title
    pdf.set_font("Times", 'B', 14)
    # pdf.set_xy(10, 40) # Let it flow naturally to save space if header is short
    pdf.cell(0, 8, "", 0, 1, 'C') # Spacing for "QUOTATION" image text if pre-printed, or just title
    # If the logo has "Quotation" in it, we don't need much space. If we need to print it:
    # pdf.cell(0, 6, "QUOTATION", 0, 1, 'C') 
    pdf.ln(1) # Reduced from 5 to 1
    
    # --- CUSTOMER & META ---
    # Create Quotation Record to get sequential ID
    # Constraint: quotation_no is unique and not null. We set a temp value first.
    
    new_quote = Quotation(
        quotation_no="PENDING", # Placeholder
        customer_name=c_name,
        system_kw=float(system_kw),
        total_amount=float(total_amt) if total_amt else 0.0,
        pdf_path="",
        created_by_id=current_user.id
    )
    db.session.add(new_quote)
    db.session.flush() # Flush to get the ID without committing yet
    
    # Format ID starting from 1000
    seq_id = str(1000 + new_quote.id)
    quotation_no = f"WM/{seq_id}"
    
    # Update the record with actual quotation number
    new_quote.quotation_no = quotation_no
    db.session.commit()
    
    q_date = datetime.now().strftime("%d/%m/%Y")
    
    start_y = pdf.get_y()
    
    # Left Block
    pdf.set_font("Times", 'B', 10)
    pdf.cell(25, 5, "Name", 0, 0)
    pdf.set_font("Times", '', 10)
    full_name = f"{c_salutation} {c_name}" if c_salutation else c_name
    pdf.cell(60, 5, full_name, 0, 1, 'L', fill=False)  
    
    pdf.set_font("Times", 'B', 10)
    pdf.cell(25, 5, "Address", 0, 0)
    pdf.set_font("Times", '', 10)
    pdf.cell(2, 5, ":", 0, 0)
    
    x_val = pdf.get_x()
    # pdf.multi_cell(65, 5, c_address, 0, 'L') 
    # Use single line if possible or compact
    pdf.multi_cell(65, 5, c_address, 0, 'L')
    
    pdf.set_font("Times", 'B', 10)
    pdf.cell(25, 5, "Mobile No", 0, 0)
    pdf.set_font("Times", '', 10)
    pdf.cell(2, 5, ":", 0, 0)
    pdf.cell(60, 5, c_mobile, 0, 1)
    
    y_after_left = pdf.get_y()
    
    # Right Block
    right_x = 150
    current_y = start_y
    pdf.set_xy(right_x, current_y)
    
    pdf.set_font("Times", 'B', 10)
    pdf.cell(30, 5, "Quotation No", 0, 0)
    pdf.set_font("Times", '', 10)
    pdf.cell(40, 5, quotation_no, 0, 1)
    
    pdf.set_xy(right_x, pdf.get_y())
    pdf.set_font("Times", 'B', 10)
    pdf.cell(30, 5, "Date", 0, 0)
    pdf.set_font("Times", '', 10)
    pdf.cell(40, 5, q_date, 0, 1)
    
    pdf.set_xy(right_x, pdf.get_y())
    pdf.set_font("Times", 'B', 10)
    pdf.cell(30, 5, "Your Ref", 0, 0)
    pdf.set_font("Times", '', 10)
    pdf.cell(40, 5, "Discussion", 0, 1)
    
    y_after_right = pdf.get_y()
    
    # Move to the lowest point + small gap
    pdf.set_y(max(y_after_left, y_after_right) + 2) # Reduced from 4
    
    # Reference Line
    pdf.set_font("Times", 'B', 10)
    pdf.cell(0, 5, f"Ref: Your Enquiry For {system_kw} kw Ongrid Solar System With Subsidy.", 0, 1)
    pdf.ln(1) 
    
    # Intro
    pdf.set_font("Times", '', 10)
    
    greeting = "Dear Sir"
    if c_salutation in ['Mrs.', 'Ms.']:
        greeting = "Dear Ma'am"
        
    pdf.cell(0, 5, greeting, 0, 1)
    pdf.multi_cell(0, 4, "With reference to our discussion we are pleased to give below our quotation for your requirement.")
    pdf.ln(1) # Reduced from 2
    
    # --- TABLE ---
    col_w = [12, 123, 25, 30]
    
    # Header
    pdf.set_font("Times", 'B', 10)
    pdf.cell(col_w[0], 6, "Sl No", 1, 0, 'C')
    pdf.cell(col_w[1], 6, "Description", 1, 0, 'C')
    pdf.cell(col_w[2], 6, "Set / Nos", 1, 0, 'C')
    pdf.cell(col_w[3], 6, "Set Price", 1, 1, 'C')
    
    y_before_table = pdf.get_y()
    
    # Rows - Try to restrict to fewer rows if possible or compact
    pdf.set_font("Times", '', 9) # Reduced font size inside table for better fit
    
    while len(items) < 9:
        items.append((len(items) + 1, "", "", ""))
        
    total_rows = 9
    
    for i in range(total_rows):
        sl_real, desc, qty, pr = items[i]
        sl = str(sl_real)
        
        x_base = pdf.get_x()
        y_base = pdf.get_y()
        
        # 1. Draw Description
        pdf.set_xy(x_base + col_w[0], y_base)
        pdf.multi_cell(col_w[1], 4.5, desc, border=0, align='L') # 4.5mm line height
        
        y_new = pdf.get_y()
        h_desc = y_new - y_base
        row_h = max(6, h_desc) # Min height 6mm
        
        # 2. Draw Borders & Sibling Cells
        pdf.set_xy(x_base, y_base)
        pdf.cell(col_w[0], row_h, sl, 1, 0, 'C')
        
        pdf.set_xy(x_base + col_w[0], y_base)
        pdf.cell(col_w[1], row_h, "", 1, 0)
        
        pdf.set_xy(x_base + col_w[0] + col_w[1], y_base)
        pdf.cell(col_w[2], row_h, str(qty), 1, 0, 'C')
        
        pdf.set_xy(x_base, y_base + row_h)
        
    y_after_table = pdf.get_y()
    table_height = y_after_table - y_before_table
    
    # Draw Merged Price Cell
    pdf.set_xy(10 + col_w[0] + col_w[1] + col_w[2], y_before_table)
    # pdf.set_font("Times", 'B', 10) 
    # Vertically center price if possible, or just print at top
    pdf.cell(col_w[3], table_height, f"Rs. {total_amt}", 1, 0, 'C')
    
    pdf.set_xy(10, y_after_table)
    
    try:
        net_pay = float(total_amt)
    except:
        net_pay = 0.0
        
    # Footer Row (Subsidy and Total)
    pdf.set_font("Times", 'B', 10)
    
    total_label_w = 25
    subsidy_w = (col_w[0] + col_w[1] + col_w[2]) - total_label_w
    
    pdf.cell(subsidy_w, 6, f"Subsidy - Rs. {subsidy}", 1, 0, 'C') # reduced height 7->6
    
    pdf.set_font("Times", 'B', 11) 
    pdf.cell(total_label_w, 6, "Total", 1, 0, 'C')
    
    pdf.set_font("Times", 'B', 10)
    pdf.cell(col_w[3], 6, f"Rs. {net_pay:.2f}", 1, 1, 'R')
    
    # --- TERMS ---
    terms_cfg = TermsConfig.query.first()
    
    pdf.ln(1) # Reduced from 3
    
    pdf.set_font("Times", 'B', 9)
    pdf.cell(0, 4, "Terms & Conditions:", 0, 1)
    
    terms_list = [
        ("GST", terms_cfg.gst if terms_cfg else ":Included"),
        ("Installation", terms_cfg.installation if terms_cfg else ":Included"),
        ("Payment", terms_cfg.payment if terms_cfg else ":50% in Advance..."),
        ("Delivery Period", terms_cfg.delivery_period if terms_cfg else ":3 Days..."),
        ("Validity of Quotation", terms_cfg.validity if terms_cfg else ":7 Days"),
        ("Delivery Charges", terms_cfg.delivery_charges if terms_cfg else ":Included"),
    ]
    
    pdf.set_font("Times", '', 9)
    for k, v in terms_list:
        pdf.cell(40, 4, k, 0, 0)
        pdf.cell(0, 4, v, 0, 1)
        
    pdf.ln(1)
    closing = terms_cfg.closing_text if terms_cfg else "We trust that you will find our terms reasonable and entrust us your valued orders."
    pdf.multi_cell(0, 4, closing, 0, 1)
    
    pdf.ln(2) # Reduced from 5
    
    # --- SIGNATORY ---
    # Relaxed Threshold: Only break if extremely low (e.g. > 255mm)
    # Footer starts at 270. We need space for ~4 lines (approx 20mm).
    # So if we are past 250, we might clash.
    
    if pdf.get_y() > 255:
        pdf.add_page()
    
    pdf.cell(0, 4, "Thanking You", 0, 1)
    pdf.set_font("Times", 'B', 10)
    pdf.cell(0, 4, signatory['name'], 0, 1)
    pdf.set_font("Times", 'B', 10)
    pdf.cell(0, 4, f"{signatory['designation']} - {company['name']}", 0, 1)
    
    # --- FOOTER ---
    pdf.set_auto_page_break(False)
    footer_y = 270
    pdf.set_xy(10, footer_y)
    
    pdf.set_font("Times", 'B', 9)
    pdf.set_xy(135, footer_y - 5)
    pdf.cell(65, 5, f"GST No:{bank['gst']}", 0, 0, 'R')
    
    pdf.set_line_width(0.5)
    pdf.line(10, footer_y, 200, footer_y)
    
    pdf.set_xy(10, footer_y + 1)
    pdf.set_font("Times", 'B', 9)
    pdf.cell(0, 4, f"{company['name']} A/C. NO: {bank['ac_no']}", 0, 1)
    pdf.set_font("Times", '', 9)
    pdf.cell(0, 4, bank['name'], 0, 1)
    pdf.cell(0, 4, f"IFSC Code: {bank['ifsc']}", 0, 1)
    
    # QR at bottom right logic remains commented/removed
    
    # Output
    buffer = io.BytesIO()
    try:
        val = pdf.output(dest='S').encode('latin-1')
        buffer.write(val)
    except:
        val = pdf.output()
        buffer.write(val)

    buffer.seek(0)
    
    # Save to Disk
    safe_name = secure_filename(c_name)
    filename = f"Quotation_{seq_id}_{safe_name}.pdf"
    save_path = os.path.join('static', 'quotations')
    os.makedirs(save_path, exist_ok=True)
    full_path = os.path.join(save_path, filename)
    
    with open(full_path, 'wb') as f:
        f.write(buffer.getvalue())
        
    # Update DB
    new_quote.pdf_path = f"quotations/{filename}"
    db.session.commit()

    return send_file(buffer, as_attachment=True, download_name=filename, mimetype='application/pdf')

# --- ADMIN PANEL ---

@main_bp.route('/admin/users', methods=['GET', 'POST'])
@login_required
def admin_users():
    if current_user.role != 'admin':
        return redirect(url_for('main.dashboard'))
        
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'create':
            username = request.form.get('username')
            password = request.form.get('password')
            name = request.form.get('name')
            role = request.form.get('role')
            designation = request.form.get('designation')
            mobile = request.form.get('mobile')
            
            if User.query.filter_by(username=username).first():
                flash('Username already exists')
            else:
                new_user = User(username=username, name=name, designation=designation, role=role, mobile=mobile)
                new_user.set_password(password)
                db.session.add(new_user)
                db.session.commit()
                flash('User created successfully')
        elif action == 'delete':
            user_id = request.form.get('user_id')
            user_to_delete = User.query.get(int(user_id))
            if user_to_delete:
                if user_to_delete.id == current_user.id:
                    flash('Cannot delete your own admin account.')
                else:
                    # Clean up logs first
                    LoginLog.query.filter_by(user_id=user_to_delete.id).delete()
                    CalculationLog.query.filter_by(user_id=user_to_delete.id).delete()
                    AuthLog.query.filter_by(user_id=user_to_delete.id).delete()
                    
                    db.session.delete(user_to_delete)
                    db.session.commit()
                    flash('User deleted successfully')
            else:
                flash('User not found')
                
    users = User.query.all()
    return render_template('admin_users.html', users=users)



@main_bp.route('/admin/activity')
@login_required
def admin_activity():
    if current_user.role != 'admin':
        return redirect(url_for('main.dashboard'))
    
    # Fetch logs descending (AuthLog)
    auth_logs = AuthLog.query.order_by(AuthLog.timestamp.desc()).limit(100).all()
    recent_calcs = CalculationLog.query.order_by(CalculationLog.timestamp.desc()).limit(50).all()
    quotations = Quotation.query.order_by(Quotation.created_at.desc()).limit(50).all()
    
    return render_template('admin_activity.html', logins=auth_logs, calculations=recent_calcs, quotations=quotations)

@main_bp.route('/admin/activity/delete', methods=['POST'])
@login_required
def delete_activity_log():
    if current_user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
        
    log_type = request.form.get('type')
    log_id = request.form.get('id')
    
    try:
        if log_type == 'login':
            log = AuthLog.query.get(int(log_id))
            if log: db.session.delete(log)
            
        elif log_type == 'calculation':
            log = CalculationLog.query.get(int(log_id))
            if log: db.session.delete(log)
            
        elif log_type == 'quotation':
            quote = Quotation.query.get(int(log_id))
            if quote:
                # Provide optional file deletion
                # if quote.pdf_path:
                #     full_path = os.path.join('static', quote.pdf_path)
                #     if os.path.exists(full_path):
                #         os.remove(full_path)
                db.session.delete(quote)
                
        db.session.commit()
        flash('Item deleted successfully', 'success')
        
    except Exception as e:
        flash(f'Error deleting item: {str(e)}', 'danger')
        
    return redirect(url_for('main.admin_activity'))

@main_bp.route('/admin/activity/export_logins')
@login_required
def export_logins():
    if current_user.role != 'admin':
        return redirect(url_for('main.dashboard'))
    
    logs = AuthLog.query.order_by(AuthLog.timestamp.desc()).all()
    
    # Generate CSV in memory - using text buffer then encoding
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['User Name', 'Username Input', 'Status', 'IP Address', 'Timestamp (UTC)'])
    
    for log in logs:
        name = log.user.name if log.user else 'N/A'
        cw.writerow([name, log.username, log.status, log.ip_address, log.timestamp.strftime('%Y-%m-%d %H:%M:%S')])
        
    output = io.BytesIO()
    output.write(si.getvalue().encode('utf-8'))
    output.seek(0)
    
    return send_file(output, mimetype='text/csv', as_attachment=True, download_name=f'Login_Activity_{datetime.now().strftime("%Y%m%d")}.csv')

@main_bp.route('/admin/activity/export_calculations')
@login_required
def export_calculations():
    if current_user.role != 'admin':
        return redirect(url_for('main.dashboard'))
    
    logs = CalculationLog.query.order_by(CalculationLog.timestamp.desc()).all()
    
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['User Name', 'Input Amount', 'Calculated Cost', 'Timestamp'])
    
    for log in logs:
        cw.writerow([
            log.user.name if log.user else 'Unknown', 
            log.input_amount, 
            log.calculated_cost, 
            log.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        ])
        
    output = io.BytesIO()
    output.write(si.getvalue().encode('utf-8'))
    output.seek(0)
    
    return send_file(output, mimetype='text/csv', as_attachment=True, download_name=f'Calculation_History_{datetime.now().strftime("%Y%m%d")}.csv')
