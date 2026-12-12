from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import uuid
from dotenv import load_dotenv

from flask.json.provider import DefaultJSONProvider


class UTF8JSONProvider(DefaultJSONProvider):
    """خروجی JSON با حروف فارسی واقعی و حجم کمتر"""
    ensure_ascii = False
    sort_keys = False

import db as database
try:
    import image_to_3d as image_to_3d_service
except ImportError:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import image_to_3d as image_to_3d_service

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, 'frontend')
IMAGE_DIR = os.path.join(BASE_DIR, 'images')
UPLOAD_DIR = os.path.join(FRONTEND_DIR, 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

app = Flask(__name__,
            template_folder=FRONTEND_DIR,
            static_folder=FRONTEND_DIR,
            static_url_path='')
CORS(app)
app.json = UTF8JSONProvider(app)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-here-change-in-production')

app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 31536000


@app.after_request
def _add_cache_headers(response):
    """کش مرورگر برای فایل‌های ثابت و جلوگیری از کش برای APIها"""
    if request.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    elif request.path.startswith(('/css/', '/js/', '/images/', '/fonts/', '/uploads/', '/vendor/')):
        response.headers['Cache-Control'] = 'public, max-age=604800'
    else:
        # HTML ها هر بار revalidate شوند تا نسخه جدید فوراً دیده شود
        response.headers['Cache-Control'] = 'no-cache'
    return response


class _Gzip:
    """فشرده‌سازی gzip پاسخ‌های بزرگ‌تر از حداقل — بدون پکیج اضافه"""
    MIN_SIZE = 512

    def __init__(self, app=None):
        self.after = None
        if app:
            self.init_app(app)

    def init_app(self, app):
        app.after_request(self._compress)

    def _compress(self, response):
        accept = request.headers.get('Accept-Encoding', '')
        if ('gzip' not in accept.lower()
                or response.status_code != 200
                or response.direct_passthrough
                or 'Content-Encoding' in response.headers):
            return response
        if not response.is_streamed and response.calculate_content_length():
            data = response.get_data()
            if len(data) < self.MIN_SIZE:
                return response
            if request.path.startswith('/api/') or request.path.endswith(('.html', '.css', '.js', '.json', '.svg')):
                import gzip as _gzip
                response.set_data(_gzip.compress(data, compresslevel=6))
                response.headers['Content-Encoding'] = 'gzip'
                response.headers['Content-Length'] = str(len(response.get_data()))
                response.headers.add('Vary', 'Accept-Encoding')
        return response


_Gzip(app)


def _log(msg: str) -> None:
    """Print without crashing on Windows console (cp1256) encoding."""
    try:
        print(msg)
    except Exception:
        pass


def _now() -> str:
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _short(ts) -> str:
    return str(ts)[:16] if ts else None


def _discount_percent(p):
    if p.get('discount_price') and p.get('price'):
        return int(round((p['price'] - p['discount_price']) / p['price'] * 100))
    return None


def _product_view(p: dict) -> dict:
    view = dict(p)
    view['discount_percent'] = _discount_percent(p)
    return view


def _unit_price(p: dict):
    if p.get('discount_price') is not None and 0 < p['discount_price'] < p['price']:
        return p['discount_price']
    return p['price']


def init_database():
    """فایل data/db.json را می‌سازد و اگر خالی بود از database/nova_full.sql پر می‌کند"""
    with database.lock:
        store = database.read_store()
        admin_username = os.getenv('ADMIN_USERNAME', 'admin')
        admin_password = os.getenv('ADMIN_PASSWORD', 'admin123')
        if not any(u['username'] == admin_username for u in store['users']):
            store['users'].append({
                'id': database.next_id(store['users']),
                'username': admin_username,
                'email': f'{admin_username}@local.test',
                'password': generate_password_hash(admin_password),
                'is_admin': 1,
                'created_at': _now(),
                'last_login': None
            })
            database.write_store(store)
            _log(f"✅ ادمین پیش‌فرض ساخته شد: {admin_username}")
    _log(f"✅ فروشگاه داده آماده است — تعداد محصولات: {len(store['products'])} | data/db.json")


@app.route('/api/register', methods=['POST'])
def register():
    """ثبت نام کاربر جدید"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip()
    password = data.get('password') or ''

    if not username or not email or not password:
        return jsonify({'error': 'تمام فیلدها الزامی هستند'}), 400

    with database.lock:
        store = database.read_store()
        if any(u['username'] == username or u['email'] == email for u in store['users']):
            return jsonify({'error': 'این نام کاربری یا ایمیل قبلاً ثبت شده است'}), 400
        user = {
            'id': database.next_id(store['users']),
            'username': username,
            'email': email,
            'password': generate_password_hash(password),
            'is_admin': 0,
            'created_at': _now(),
            'last_login': None
        }
        store['users'].append(user)
        database.write_store(store)
    return jsonify({'message': 'کاربر با موفقیت ثبت شد'}), 201


@app.route('/api/login', methods=['POST'])
def login():
    """ورود کاربر"""
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''

    if not username or not password:
        return jsonify({'error': 'نام کاربری و رمز عبور الزامی است'}), 400

    with database.lock:
        store = database.read_store()
        user = next((u for u in store['users'] if u['username'] == username), None)

        if user and check_password_hash(user['password'], password):
            user['last_login'] = _now()
            database.write_store(store)
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = bool(user['is_admin'])

            return jsonify({
                'message': 'ورود موفق',
                'user_id': user['id'],
                'username': user['username'],
                'is_admin': bool(user['is_admin'])
            }), 200
        else:
            return jsonify({'error': 'نام کاربری یا رمز عبور اشتباه'}), 401


@app.route('/api/users', methods=['GET'])
def get_users():
    """دریافت فهرست کاربران برای ادمین"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    store = database.read_store()
    users = sorted(store['users'], key=lambda u: u['created_at'], reverse=True)
    return jsonify([
        {
            'id': u['id'],
            'username': u['username'],
            'email': u['email'],
            'is_admin': u['is_admin'],
            'created_at': _short(u['created_at']),
            'last_login': _short(u.get('last_login'))
        }
        for u in users
    ]), 200


@app.route('/api/logout', methods=['POST'])
def logout():
    """خروج کاربر"""
    session.clear()
    return jsonify({'message': 'خروج موفق'}), 200


@app.route('/api/products', methods=['GET'])
def get_products():
    """دریافت تمام محصولات"""
    store = database.read_store()
    return jsonify([_product_view(p) for p in store['products']]), 200


@app.route('/api/products/<int:product_id>', methods=['GET'])
def get_product(product_id):
    """دریافت یک محصول"""
    store = database.read_store()
    product = next((p for p in store['products'] if p['id'] == product_id), None)
    if product:
        return jsonify(_product_view(product)), 200
    return jsonify({'error': 'محصول یافت نشد'}), 404


@app.route('/api/products', methods=['POST'])
def add_product():
    """اضافه کردن محصول (فقط ادمین)"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    data = request.get_json(silent=True) or {}
    required_fields = ('name', 'price', 'quantity', 'category')
    if any(data.get(field) in (None, '') for field in required_fields):
        return jsonify({'error': 'نام، قیمت، موجودی و دسته‌بندی الزامی هستند'}), 400
    try:
        price = float(data['price'])
        quantity = int(data['quantity'])
        if price < 0 or quantity < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'قیمت و موجودی باید عدد مثبت باشند'}), 400
    discount_price = data.get('discount_price')
    if discount_price not in (None, ''):
        try:
            discount_price = float(discount_price)
            if discount_price < 0 or discount_price >= price:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({'error': 'قیمت تخفیفی باید کمتر از قیمت اصلی باشد'}), 400
    else:
        discount_price = None
    featured = 1 if bool(data.get('featured', False)) else 0
    use_3d = 1 if bool(data.get('use_3d', True)) else 0

    with database.lock:
        store = database.read_store()
        product = {
            'id': database.next_id(store['products']),
            'name': data.get('name'),
            'description': data.get('description'),
            'price': price,
            'discount_price': discount_price,
            'image_url': data.get('image_url'),
            'quantity': quantity,
            'category': data.get('category'),
            'created_at': _now(),
            'updated_at': _now(),
            'featured': featured,
            'use_3d': use_3d
        }
        store['products'].append(product)
        database.write_store(store)
        product_id = product['id']

    if data.get('image_url') and use_3d:
        try:
            image_to_3d_service.ensure_assets(data['image_url'])
        except Exception as e:
            print(f'3D conversion skipped: {e}')

    return jsonify({'message': 'محصول اضافه شد', 'id': product_id}), 201


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.route('/images/<path:filename>')
def catalog_image(filename):
    return send_from_directory(IMAGE_DIR, filename)


@app.route('/api/upload', methods=['POST'])
def upload_image():
    """آپلود تصویر محصول (فقط ادمین)"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    image = request.files.get('image')
    if not image or not image.filename:
        return jsonify({'error': 'فایل تصویر انتخاب نشده است'}), 400

    extension = image.filename.rsplit('.', 1)[-1].lower() if '.' in image.filename else ''
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        return jsonify({'error': 'فرمت تصویر مجاز نیست'}), 400

    filename = f'{uuid.uuid4().hex}.{extension}'
    image.save(os.path.join(UPLOAD_DIR, filename))

    model3d = None
    try:
        model3d = image_to_3d_service.ensure_assets(f'/uploads/{filename}')
    except Exception as e:
        print(f'3D conversion skipped: {e}')

    payload = {'image_url': f'/uploads/{filename}'}
    if model3d:
        payload['model3d'] = model3d
    return jsonify(payload), 201


@app.route('/api/products/<int:product_id>/model3d', methods=['GET'])
def product_model3d(product_id):
    """وضعیت مدل سه‌بعدی محصول — در صورت نیاز همان لحظه ساخته می‌شود"""
    store = database.read_store()
    row = next((p for p in store['products'] if p['id'] == product_id), None)

    if not row or not row.get('image_url'):
        return jsonify({'status': 'none'}), 200

    if not row.get('use_3d', True):
        return jsonify({'status': 'none', 'mode': 'normal'}), 200

    assets = image_to_3d_service.ensure_assets(row['image_url'])
    if assets:
        return jsonify({'status': 'ready', **assets}), 200
    return jsonify({'status': 'none'}), 200


@app.route('/api/products/<int:product_id>/model3d', methods=['POST'])
def rebuild_product_model3d(product_id):
    """ساخت اجباری دوباره مدل سه‌بعدی (فقط ادمین)"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403
    store = database.read_store()
    row = next((p for p in store['products'] if p['id'] == product_id), None)

    if not row or not row.get('image_url'):
        return jsonify({'status': 'none', 'error': 'تصویری برای این محصول ثبت نشده'}), 404

    if not row.get('use_3d', True):
        return jsonify({
            'status': 'none',
            'message': 'تیک «سه‌بعدی» برای این محصول فعال نیست؛ برای ساخت مدل، ابتدا آن را در ویرایش محصول روشن کنید.'
        }), 200

    info = {}
    assets = image_to_3d_service.ensure_assets(row['image_url'], force=True, info=info)
    if assets:
        return jsonify({'status': 'ready', **assets}), 200
    if info.get('reason') == 'low_quality':
        return jsonify({
            'status': 'none',
            'quality': info.get('quality'),
            'message': 'کیفیت تصویر برای ساخت مدل سه‌بعدی کافی نیست؛ تصویر مثل قبل با کیفیت کامل نمایش داده می‌شود.'
        }), 200
    if info.get('reason') == 'missing_image':
        return jsonify({'status': 'none', 'error': 'تصویری برای این محصول ثبت نشده'}), 404
    return jsonify({'status': 'error', 'error': 'ساخت مدل سه‌بعدی ناموفق بود'}), 500


@app.route('/api/products/<int:product_id>', methods=['PUT'])
def update_product(product_id):
    """ویرایش محصول (فقط ادمین)"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    data = request.get_json(silent=True) or {}
    try:
        price = float(data.get('price'))
        quantity = int(data.get('quantity'))
        discount_price = data.get('discount_price')
        discount_price = None if discount_price in (None, '') else float(discount_price)
        if price < 0 or quantity < 0 or (discount_price is not None and (discount_price < 0 or discount_price >= price)):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'قیمت‌ها و موجودی را صحیح وارد کنید؛ تخفیف باید کمتر از قیمت اصلی باشد'}), 400

    with database.lock:
        store = database.read_store()
        product = next((p for p in store['products'] if p['id'] == product_id), None)
        if not product:
            return jsonify({'error': 'محصول یافت نشد'}), 404

        product.update({
            'name': data.get('name'),
            'description': data.get('description'),
            'price': price,
            'discount_price': discount_price,
            'image_url': data.get('image_url'),
            'quantity': quantity,
            'category': data.get('category'),
            'featured': 1 if bool(data.get('featured', False)) else 0,
            'use_3d': 1 if bool(data.get('use_3d', True)) else 0,
            'updated_at': _now()
        })
        database.write_store(store)

    if data.get('image_url') and bool(data.get('use_3d', True)):
        try:
            image_to_3d_service.ensure_assets(data['image_url'])
        except Exception as e:
            print(f'3D conversion skipped: {e}')

    return jsonify({'message': 'محصول به‌روز شد'}), 200


@app.route('/api/products/<int:product_id>', methods=['DELETE'])
def delete_product(product_id):
    """حذف محصول (فقط ادمین)"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    with database.lock:
        store = database.read_store()
        product = next((p for p in store['products'] if p['id'] == product_id), None)
        if not product:
            return jsonify({'error': 'محصول یافت نشد'}), 404
        if any(oi['product_id'] == product_id for oi in store['order_items']):
            return jsonify({'error': 'این محصول در سفارش‌ها استفاده شده و قابل حذف نیست'}), 400

        store['products'].remove(product)
        database.write_store(store)
    return jsonify({'message': 'محصول حذف شد'}), 200


@app.route('/api/orders', methods=['POST'])
def create_order():
    """ایجاد سفارش جدید — موجودی انبار در همین عملیات کم می‌شود"""
    if 'user_id' not in session:
        return jsonify({'error': 'ابتدا وارد شوید'}), 401

    data = request.get_json(silent=True) or {}
    raw_items = data.get('items') or []
    if not isinstance(raw_items, list) or not raw_items:
        return jsonify({'error': 'سبد خرید خالی است'}), 400

    items = []
    for item in raw_items:
        try:
            pid = int(item.get('product_id'))
            qty = int(item.get('quantity', 1))
        except (TypeError, ValueError):
            return jsonify({'error': 'آیتم نامعتبر در سبد خرید'}), 400
        if pid <= 0 or qty <= 0:
            return jsonify({'error': 'آیتم نامعتبر در سبد خرید'}), 400
        items.append({'product_id': pid, 'quantity': qty})

    merged = {}
    for it in items:
        merged[it['product_id']] = merged.get(it['product_id'], 0) + it['quantity']

    with database.lock:
        store = database.read_store()
        products = {p['id']: p for p in store['products']}

        shortages = []
        total_price = 0
        for pid, qty in merged.items():
            product = products.get(pid)
            if not product:
                shortages.append({'product_id': pid, 'error': 'یافت نشد'})
                continue
            if product['quantity'] < qty:
                shortages.append({
                    'product_id': pid,
                    'name': product['name'],
                    'requested': qty,
                    'available': product['quantity']
                })
            else:
                total_price += _unit_price(product) * qty

        if shortages:
            return jsonify({
                'error': 'موجودی برخی محصولات کافی نیست',
                'shortages': shortages
            }), 409

        order = {
            'id': database.next_id(store['orders']),
            'user_id': session['user_id'],
            'total_price': total_price,
            'status': 'pending',
            'created_at': _now()
        }
        store['orders'].append(order)

        for pid, qty in merged.items():
            product = products[pid]
            store['order_items'].append({
                'id': database.next_id(store['order_items']),
                'order_id': order['id'],
                'product_id': pid,
                'quantity': qty,
                'price': _unit_price(product)
            })
            product['quantity'] -= qty

        database.write_store(store)

    return jsonify({'message': 'سفارش ایجاد شد', 'order_id': order['id']}), 201


@app.route('/api/orders', methods=['GET'])
def get_orders():
    """دریافت سفارش‌ها: ادمین همه سفارش‌ها را می‌بیند، کاربر فقط سفارش‌های خودش را"""
    if 'user_id' not in session:
        return jsonify({'error': 'ابتدا وارد شوید'}), 401

    store = database.read_store()
    orders = sorted(store['orders'], key=lambda o: o['created_at'], reverse=True)
    if not session.get('is_admin'):
        orders = [o for o in orders if o['user_id'] == session['user_id']]

    users = {u['id']: u for u in store['users']}
    items_by_order = {}
    for oi in store['order_items']:
        items_by_order.setdefault(oi['order_id'], []).append(oi)

    result = []
    for o in orders:
        row = {
            'id': o['id'],
            'user_id': o['user_id'],
            'total_price': o['total_price'],
            'status': o['status'],
            'created_at': _short(o['created_at']),
            'items': ','.join(
                f"{oi['product_id']}:{oi['quantity']}"
                for oi in sorted(items_by_order.get(o['id'], []), key=lambda x: x['id'])
            )
        }
        if session.get('is_admin'):
            user = users.get(o['user_id'])
            row['user_name'] = user['username'] if user else ''
        result.append(row)
    return jsonify(result), 200


@app.route('/api/orders/<int:order_id>', methods=['GET'])
def get_order_detail(order_id):
    """جزئیات یک سفارش: مشخصات مشتری + فهرست اقلام با نام، تعداد و قیمت"""
    if not session.get('is_admin'):
        return jsonify({'error': 'دسترسی رد شد'}), 403

    store = database.read_store()
    order = next((o for o in store['orders'] if o['id'] == order_id), None)
    if not order:
        return jsonify({'error': 'سفارش یافت نشد'}), 404

    user = next((u for u in store['users'] if u['id'] == order['user_id']), None)
    products = {p['id']: p for p in store['products']}
    items = []
    total_qty = 0
    for oi in sorted((i for i in store['order_items'] if i['order_id'] == order_id), key=lambda x: x['id']):
        product = products.get(oi['product_id'], {})
        quantity = int(oi['quantity'])
        price = float(oi['price'])
        items.append({
            'product_id': oi['product_id'],
            'quantity': quantity,
            'price': price,
            'name': product.get('name', ''),
            'image_url': product.get('image_url', ''),
            'category': product.get('category', ''),
            'line_total': round(price * quantity, 2)
        })
        total_qty += quantity

    return jsonify({
        'id': order['id'],
        'user_id': order['user_id'],
        'total_price': float(order['total_price'] or 0),
        'status': order['status'],
        'created_at': _short(order['created_at']),
        'username': user['username'] if user else None,
        'email': user['email'] if user else None,
        'items': items,
        'items_count': total_qty
    }), 200


@app.route('/api/my-orders', methods=['GET'])
def get_my_orders():
    """سفارش‌های کاربر لاگین‌شده با جزئیات آیتم‌ها (نام، تصویر، قیمت واحد)"""
    if 'user_id' not in session:
        return jsonify({'error': 'ابتدا وارد شوید'}), 401

    store = database.read_store()
    products = {p['id']: p for p in store['products']}
    orders = sorted(
        (o for o in store['orders'] if o['user_id'] == session['user_id']),
        key=lambda o: o['created_at'],
        reverse=True
    )

    result = []
    for o in orders:
        items = []
        for oi in sorted((i for i in store['order_items'] if i['order_id'] == o['id']), key=lambda x: x['id']):
            product = products.get(oi['product_id'], {})
            items.append({
                'product_id': oi['product_id'],
                'quantity': int(oi['quantity']),
                'price': float(oi['price']),
                'name': product.get('name', ''),
                'image_url': product.get('image_url', '')
            })
        result.append({
            'id': o['id'],
            'total_price': o['total_price'],
            'status': o['status'],
            'created_at': _short(o['created_at']),
            'items': items
        })
    return jsonify(result), 200


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/admin')
def admin():
    if not session.get('is_admin'):
        return redirect(url_for('login_page'))
    return render_template('admin.html')


@app.route('/products')
def products_page():
    return render_template('products.html')


@app.route('/cart')
def cart_page():
    return render_template('cart.html')


@app.route('/orders')
def orders_page():
    """صفحه سفارش‌های من (خود کاربر فقط سفارش‌هایش را می‌بیند)"""
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('orders.html')


@app.route('/product')
def product_detail_page():
    """صفحه جزئیات محصول (فقط UI جدید؛ از همان API های موجود استفاده می‌کند)"""
    return render_template('product.html')


@app.route('/about')
def about_page():
    """صفحه درباره ما (صفحه جدید — هیچ API یا منطق موجودی تغییر نکرده)"""
    return render_template('about.html')


if __name__ == '__main__':
    init_database()
    app.run(
        debug=os.getenv('FLASK_DEBUG', '0') == '1',
        host=os.getenv('HOST', '0.0.0.0'),
        port=int(os.getenv('PORT') or os.getenv('SERVER_PORT') or 5000),
        threaded=True
    )
