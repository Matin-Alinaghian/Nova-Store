# NOVA STORE — دیپلوی دائمی روی PythonAnywhere (رایگان، بدون دیتابیس!)

**این نسخه هیچ دیتابیسی لازم ندارد** — همه داده‌ها در فایل متنی `data/db.json`
ذخیره می‌شوند که همراه خود سایت است. یعنی روی هر هاست رایگانی بالا می‌آید.

لینک نهایی سایت این شکلی می‌شود:

    https://USERNAME.pythonanywhere.com

**Username = دامین سایتت** — موقع ثبت‌نام خوب انتخابش کن، بعداً قابل تغییر نیست.
پلن رایگان (Beginner) کاملاً کافیست؛ پولی لازم نیست.

---

## قدم ۰ — فایل آماده

فایل **website.zip** — نسخه بدون کامنت، بدون MySQL، با فروشگاه JSON.

## قدم ۱ — ثبت‌نام (۳ دقیقه)

1. برو به **https://www.pythonanywhere.com**
2. بالای صفحه **Pricing & signup** → پلن **Create a Beginner account** (رایگان، $0).
   صفحه پلن‌های $10 را نگاه نکن — همان کارت «Beginner: Free!» کافیه.
3. **Username همان آدرس سایتت می‌شود** (مثلاً `novastore` → `novastore.pythonanywhere.com`).
4. ایمیل تأیید را بزن.

## قدم ۲ — آپلود زیپ (۲ دقیقه)

1. تب **Files** → مسیر `home/USERNAME/` → **Upload a file** → `website.zip`.
2. تب **Consoles** → **Bash** باز کن و بزن:

```bash
unzip website.zip -d nova-store
ls nova-store
```

باید این‌ها را ببینی: `backend  frontend  images  data  requirements.txt  wsgi.py`

## قدم ۳ — نصب پکیج‌ها (۱ دقیقه)

همچنان در Bash:

```bash
cd ~/nova-store
mkvirtualenv nova-store --python=python3.10
pip install -r requirements.txt
```

## قدم ۴ — تنظیم Web App (۳ دقیقه)

1. تب **Web** → **Add a new web app** → Next → **Manual configuration** → **Python 3.10**.
2. در همان صفحه:
   - **Source code**: `/home/USERNAME/nova-store`
   - **Working directory**: `/home/USERNAME/nova-store`
3. بخش **Virtualenv** → مسیر: `/home/USERNAME/.virtualenvs/nova-store`
4. بخش **WSGI configuration file** (لینک `/var/www/USERNAME_pythonanywhere_com_wsgi.py`) → کل محتوایش را با این عوض کن:

```python
import os
import sys

PROJECT_DIR = os.path.expanduser('~/nova-store')
BACKEND_DIR = os.path.join(PROJECT_DIR, 'backend')
sys.path.insert(0, PROJECT_DIR)
sys.path.insert(0, BACKEND_DIR)

from app import app as application

try:
    from app import init_database
    init_database()
except Exception:
    pass
```

5. (اختیاری ولی توصیه‌شده) تب **Files** → در پوشه `nova-store` فایل `.env` بساز
   با این دو خط (رمز پنل ادمین را قوی بذار):

```
SECRET_KEY=یک-رشته-طولانی-تصادفی
ADMIN_USERNAME=admin
ADMIN_PASSWORD=رمز-قوی-ادمین
```

6. بالای تب **Web** دکمه سبز **Reload** را بزن.

## قدم ۵ — سایتت آماده است 🎉

- **لینک فروشگاه:** `https://USERNAME.pythonanywhere.com`
- **پنل ادمین:** `https://USERNAME.pythonanywhere.com/admin`

همه ۱۲ محصول، عکس‌ها، کاربران و سفارش‌ها همان اول هستن (از `data/db.json`).

## داده‌ها کجاست؟

- همه‌چیز در `data/db.json` — یک فایل متنی ساده.
- هر سفارش یا تغییر محصول، خودکار در همین فایل ذخیره می‌شود.
- بک‌آپ گرفتن = کپی کردن همین یک فایل.
- اگر روزی خواستی محصولات را دستی عوض کنی، همین فایل را ادیت کن.

## نکته‌های پلن رایگان

- سایت همیشه روشن است و خواب نمی‌رود.
- اگر ۱ ماه وارد پنل نشوی، اپ خوانده می‌شود «غیرفعال» — یک کلیک **Run until**
  (یا باز کردن خود سایت) دوباره فعالش می‌کند. برای سایت فعالِ مشتری، عملاً بی‌اثر است.
- دامین اختصاصی (مثل `novastore.ir`) در پلن رایگان نیست؛ اگر بعداً خواستی،
  پلن‌های پولی دارند. لینک رایگان برای شروع کاملاً کافیه.

## عیب‌یابی

| مشکل | راه‌حل |
|---|---|
| Internal Server Error | تب **Error log** پایین تب Web — خطای واقعی آنجاست؛ بعد از هر تغییر Reload بزن. |
| عکس‌ها نمی‌آیند | مطمئن شو پوشه `images/` کنار `backend/` آپلود شده. |
| venv پیدا نشد | مسیر دقیق: `ls /home/USERNAME/.virtualenvs/` و تطبیق بده. |
| سایت قبلاً کار می‌کرد و حالا خطای داده می‌دهد | فایل `data/db.json` را چک کن؛ خراب شده بود، حذفش کن — از `database/nova_full.sql` دوباره خودکار ساخته می‌شود. |
