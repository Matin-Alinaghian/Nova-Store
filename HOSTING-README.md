# NOVA STORE — راهنمای نصب روی هاست

**این نسخه هیچ دیتابیسی لازم ندارد.** همه داده‌ها در فایل `data/db.json`
ذخیره می‌شوند — فقط پایتون + فلسک کافیه، روی هر هاستی.

## ۱) پیش‌نیازهای هاست
- Python 3.9+ با pip (روی cPanel: Setup Python App)

## ۲) آپلود فایل‌ها
کل محتوای این زیپ را روی هاست Extract کنید:

    backend/          → کد Flask (app.py + db.py + image_to_3d.py)
    frontend/         → صفحات HTML + css/ + js/ + uploads/
    images/           → عکس‌های محصولات
    data/db.json      → داده‌های فروشگاه (محصولات، کاربران، سفارش‌ها)
    database/         → دامپ اصلی — فقط برای بازسازی خودکار db.json
    requirements.txt  → وابستگی‌های Python
    .env.example      → نمونه تنظیمات (به .env تغییر نام دهید)
    wsgi.py / passenger_wsgi.py → نقطه ورود WSGI

## ۳) تنظیمات (.env)
فایل `.env.example` را به `.env` تغییر نام دهید:

    SECRET_KEY=یک-کلید-تصادفی-طولانی
    ADMIN_USERNAME=admin
    ADMIN_PASSWORD=رمز-قوی-ادمین

اگر `.env` نسازید هم سایت با تنظیمات پیش‌فرض کار می‌کند.

## ۴) اجرا

    pip install -r requirements.txt
    python backend/app.py        # اجرای مستقیم (پورت 5000)

روی هاست لینوکسی/cPanel با gunicorn یا Passenger:

    gunicorn -w 1 --threads 4 -b 0.0.0.0:8000 wsgi:application

## ۵) داده‌ها
- همه‌چیز در `data/db.json` است — یک فایل متنی؛ بک‌آپ یعنی کپی همین فایل.
- اگر این فایل حذف شود، در اولین اجرا از `database/nova_full.sql`
  دوباره ساخته می‌شود (۱۲ محصول + کاربران + سفارش‌ها).
- مسیرهای `/uploads/...` و `/images/...` توسط خود Flask سرو می‌شوند.
- SSL/HTTPS را از پنل هاست فعال کنید و `SECRET_KEY` را حتماً عوض کنید.
