# Local Market Price Reporter

A web application where people in Dhaka Division, Bangladesh share, verify, compare and monitor the prices of everyday products (rice, onion, eggs, oil…) in local markets.

University CSE project. The implementation follows the supplied use case diagram, class diagram, the nine sequence diagrams, and the CPM/PERT plan. See `docs/` for the traceability notes.

- **Backend:** Python, Django 5.1
- **Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript, Chart.js, Font Awesome (all bundled locally in `static/vendor`, no CDN needed)
- **Database:** SQLite by default (no server needed). MySQL is supported via `.env`
- **Maps:** Google Maps, limited to Dhaka Division
- **Uploads:** Django media files (`media/evidence/`)
- **Exports:** PDF (ReportLab) and CSV

---

## 1. Quick start on Windows

You need **Python 3.10 – 3.13** from [python.org](https://www.python.org/downloads/). During installation tick **“Add python.exe to PATH”**.

### Option A: double-click

1. Unzip the project, e.g. to `C:\Projects\local_market_price_reporter`.
2. Double-click **`setup.bat`** (only the first time). It creates a virtual environment, installs the packages, creates the database and loads demo data.
3. Double-click **`run.bat`**.
4. Open **http://127.0.0.1:8000/** in your browser.

### Option B: command prompt

```bat
cd C:\Projects\local_market_price_reporter
python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
copy .env.example .env

python manage.py makemigrations
python manage.py migrate
python manage.py seed_data

python manage.py runserver
```

Then open **http://127.0.0.1:8000/**.

> The zip already contains a ready `db.sqlite3` with demo data: every product has a photo and every price report has an evidence photo (the product with a price tag showing the reported price). The product photos the seed command uses are in `dashboard/seed_photos/`. `migrate` and `seed_data` are safe to run again (seed data is skipped if it already exists). To start the demo data fresh, run `python manage.py seed_data --reset`. Sample prices are dated relative to the day you run the command.

### Deploying on Render

The project includes `build.sh`, `render.yaml` and `.python-version` (Python 3.12) for Render.
Web service settings: **Build command** `bash build.sh`, **Start command**
`python manage.py migrate --no-input && python manage.py seed_data && gunicorn config.wsgi:application`,
environment variables `DJANGO_SECRET_KEY` (any long random text) and `PYTHON_VERSION` = `3.12.8`.
The build creates the database with the demo data and photos. Render's address is added to the
allowed hosts automatically and `DEBUG` is off on Render. On the free plan the file system is not
kept, so new reports and uploads are lost whenever the service restarts or sleeps and the site goes
back to the demo data. To keep data, attach a persistent disk (paid plan) and set `DATA_DIR` to its
mount path; the database and photos are then stored there.

**Updating from the earlier version of this project?** Copy the new files over, then run `python manage.py migrate`. It turns the old category and area text into the new Categories and Areas tables without losing data. To also get the product photos and photo for every report, run `python manage.py seed_data --reset` (this replaces the demo data).

Optional: create your own extra admin with `python manage.py createsuperuser` (asks for email, full name and password). Superusers get the Admin role.

---

## 2. Demonstration accounts

| Role  | Email               | Password      | Lands on            |
|-------|---------------------|---------------|---------------------|
| Admin | `admin@lmpr.local`  | `Admin@12345` | `/manage/` Admin dashboard |
| Staff | `staff@lmpr.local`  | `Staff@12345` | `/staff/` Staff dashboard |
| Staff | `staff2@lmpr.local` | `Staff@12345` | `/staff/` |
| User  | `user@lmpr.local`   | `User@12345`  | `/dashboard/me/` User dashboard |
| Users | `sumaiya@`, `arif@`, `mitu@`, `sohel@`, `tania@`, `jamal@` `lmpr.local` | `User@12345` | |
| Blocked user | `blocked@lmpr.local` | `User@12345` | Cannot log in (shows the blocked message) |

Everyone uses the same login page, as in the Log In sequence diagram. Staff and Admin are generalized from User, so they can also do everything a normal user can.

The Django admin site is available at `/django-admin/` for the admin account (useful for inspecting raw data).

---

## 3. Google Maps (Dhaka Division)

Maps appear on **Markets & map**, each market page, each product page (“Where it was reported”) and the admin market form.

- **Without a key** (default) the site uses Google’s key-free embedded map, showing one location at a time. The “show on map” buttons switch the location.
- **With a key** every market is shown as a pin, the map is restricted to the Dhaka Division bounds, and admins can click the map to set a market’s location.

To add a key:

1. In the [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **Maps JavaScript API** (Google requires a billing account but includes a monthly free allowance).
2. Create an API key. Restrict it to HTTP referrers `http://127.0.0.1:8000/*` and `http://localhost:8000/*`.
3. Put it in `.env`: `GOOGLE_MAPS_API_KEY=your-key-here` and restart the server.

Market coordinates are validated to lie inside Dhaka Division (lat 22.85–24.85, lng 89.25–91.25; see `DHAKA_DIVISION_BOUNDS` in `config/settings.py`).

---

## 4. Using MySQL instead of SQLite (optional)

1. Create a database: `CREATE DATABASE local_market_price_reporter CHARACTER SET utf8mb4;`
2. In `.env` set `DB_ENGINE=mysql` and `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
3. Run `python manage.py migrate` and `python manage.py seed_data`.

PyMySQL (pure Python) is used, so no C compiler is needed on Windows.

---

## 5. What each role can do

**User:** register; log in/out; update profile and password; search products; product details; price history (line chart, min/max/average, filters by market and date); compare markets (bar chart, cheapest market, area filter); market list with map; report a price by choosing from the list of **all products** (grouped by category, with a filter box), then the **area (required)** and a market in that area, with **1 to 3 evidence photos (required)**; vote Accurate/Inaccurate **only on approved reports** (once per report, not on your own); comment (edit/delete your own); complain about incorrect prices; notifications with mark-as-read.

**Staff:** everything a user can, plus: staff dashboard; pending reports queue; review page with a *validity check* (price vs. recent approved average, votes, evidence, open complaints); approve (→ `ACTIVE`) or reject with a reason (→ `BLOCKED`); collect market data manually (saved as approved, duplicates rejected, and saved on the device if the connection drops, then sent automatically when it returns).

**Admin:** everything staff can, plus: admin dashboard with live counts and charts; system activity log; **create product categories** (*Categories* page); add/update products with a **product photo** (duplicate name+brand rejected) and activate/deactivate them; **create areas** (*Areas* page); add/update/deactivate markets with map location (the city is taken from the area); **staff list** with each person's review and collection counts (*Staff* page); **delete any price report** (with a confirmation that names the report); manage users (role and ACTIVE/BLOCKED/INACTIVE status) and create staff/admin accounts; complaints (resolve: blocks the report; dismiss: keeps it); flagged reports (remove incorrect info → `INACTIVE`, or keep); all price reports; generate reports for a date range and export PDF/CSV.

### Report statuses

The class diagram’s `ReportStatus` is ACTIVE / BLOCKED / INACTIVE. A **PENDING** value was added because the Recheck Information diagram needs reports that are waiting for staff review:

| Status | Meaning |
|---|---|
| `PENDING` | Submitted by a user, waiting for staff review (shown with a “Pending review” badge, not counted in statistics) |
| `ACTIVE` | Approved by staff, or collected by staff. **Only these are used in statistics and reports.** |
| `BLOCKED` | Rejected by staff, or blocked by an admin after a valid complaint |
| `INACTIVE` | Removed by an admin as incorrect information |

---

## 6. Pages

| # | Page | URL |
|---|---|---|
| 1 | Home | `/` |
| 2 | Registration | `/accounts/register/` |
| 3 | Login | `/accounts/login/` |
| 4 | User dashboard | `/dashboard/me/` |
| 5 | Product listing | `/products/` |
| 6 | Product details (review, vote, comment, complain) | `/products/<id>/` |
| 7 | Report a price | `/reports/submit/` |
| 8 | Price history | `/products/<id>/history/` (search: `/products/stats/`) |
| 9 | Market comparison | `/products/<id>/compare/` |
| 10 | Complaint submission | `/complaints/new/<report id>/` |
| 11 | User profile | `/accounts/profile/` |
| 12 | Notifications | `/notifications/` |
| 13 | Staff dashboard | `/staff/` |
| 14 | Pending reports | `/staff/pending/` |
| 15 | Report verification (staff review) | `/staff/review/<id>/` |
| 16 | Market data collection | `/staff/collect/` |
| 17 | Admin dashboard | `/manage/` |
| 18 | Product management | `/manage/products/` |
| 19 | Market management | `/manage/markets/` |
| 20 | User management | `/manage/users/` |
| 21 | Complaint management | `/manage/complaints/` |
| 22 | Report generation | `/manage/reports/` |
| 23 | Categories (add, edit, deactivate) | `/manage/categories/` |
| 24 | Areas (add, edit, deactivate) | `/manage/areas/` |
| 25 | Staff list | `/manage/staff/` |

Also: markets & map `/markets/`, market details `/markets/<id>/`, my reports `/reports/mine/`, report details `/reports/<id>/`, my complaints `/complaints/`, flagged reports `/manage/flagged/`, all price reports `/manage/price-reports/`, system activity `/manage/activity/`.

---

## 7. Testing

### Automated tests

```bat
venv\Scripts\activate
python manage.py test tests
```

69 tests cover all nine sequence-diagram workflows, registration/login rules, account status, role-based access, upload validation (type, size, count, photo and area required), the full product list on the submit page, voting only after approval, categories, areas, the staff list, deleting reports, duplicate votes, duplicate products, Dhaka-only market locations, report generation and PDF/CSV export, notifications and the seed command. They run on a temporary test database and don’t touch your data.

### Manual test script (about 10 minutes)

1. **Log In:** log in as `blocked@lmpr.local` and see the blocked message. Log in with a wrong password and see the error. Log in as each demo role and land on that role’s dashboard.
2. **Upload Information:** as `user@lmpr.local` open *Report a price*. All products are listed; type “potato” in *Filter products* and select it. Choose an area (the market list then shows only markets in that area), a market, a price and description, attach a JPG and choose *Send for review*. The report shows “Pending review” and the photo. Try sending with no photo, no area, no price or a future date to see the errors.
3. **Review Product:** open a product. A pending report says *Votes open after approval*. Vote on an approved report (try voting twice: refused), open the report and add a comment, then *Report a problem*. Log in as admin: a notification for the complaint appears.
4. **Recheck Information:** as `staff@lmpr.local` open *Pending reports* → *Review*. Read the validity check, approve one, reject another with a reason. Log back in as the reporter to see both notifications.
5. **Collect Data:** as staff open *Collect market data*, choose a market, enter prices. Enter the same price twice to see the duplicate error. To see the offline mode, turn off Wi-Fi (or in Chrome DevTools → Network → Offline), save a price, turn the connection back on: it is sent automatically.
6. **Remove Incorrect Info:** as admin open *Flagged reports*, review one and choose *Remove incorrect report* (or *Keep report*).
7. **View Price Stats:** open *Price statistics*, choose a product, change the market and dates; open *Compare markets* and filter by area. Choose a date range with no data to see the no-data message.
8. **Manage Product Information:** as admin open *Categories* and add “Bakery”. Then add a product in it with a photo, try adding the same name and brand again (refused), edit one. Open *Areas*, add “Uttara”, then *Add market here*. Open *Staff* to see the staff list. In *All price reports* use the bin icon to delete a report: the dialog names the report, and *Cancel* or Escape keeps it.
9. **Manage Issue:** as admin open *Complaints*, open one (status becomes *Under review*), choose *Valid* or *Not valid*, write a message and save.
10. **Reports:** *Generate report* for the last 30 days, then download PDF and CSV.

---

## 8. Project structure

```
local_market_price_reporter/
├── manage.py, requirements.txt, setup.bat, run.bat, .env.example
├── config/            settings, URLs
├── accounts/          User, Staff, Admin (proxy models), login/registration/profile, role decorators, status middleware
├── products/          Product, product pages, price statistics (stats.py)
├── markets/           Market, market list/map pages
├── price_reports/     PriceReport, PriceEvidence, submit/vote/comment, validity check
├── verification/      Verification (votes), Comment
├── complaints/        Complaint
├── notifications/     Notification
├── dashboard/         dashboards, staff pages, admin pages (incl. categories, areas, staff), ReportSummary, ActivityLog,
│                      seed_data command, seed_photos/ (one photo per demo product)
├── core/              home page, shared form helpers, template tags
├── templates/         base layouts and all pages (accounts, products, markets, staff, manage, …)
├── static/            css/app.css (design system), js/ (app, charts, maps), vendor/ (Bootstrap, Chart.js, Font Awesome, Inter)
├── media/evidence/    uploaded evidence photos
├── tests/             automated tests
└── docs/              traceability to the diagrams, CPM/PERT plan, the original diagrams
```

The class-diagram operations are implemented as model methods with the same names in snake_case (for example `submitPriceReport()` → `User.submit_price_report()`, `approvePriceReport()` → `Staff.approve_price_report()`, `resolveComplaint()` → `Admin.resolve_complaint()`, `exportPDF()` → `ReportSummary.export_pdf()`). See `docs/TRACEABILITY.md`.

---

## 9. Security notes

- Django authentication with hashed passwords (PBKDF2); password strength validators.
- Role checks on every staff/admin view (`accounts/decorators.py`); returns 403 for other roles.
- Blocked/inactive users can’t log in and are signed out on their next request if blocked while logged in (`accounts/middleware.py`).
- CSRF protection on every form and on the JSON collect endpoint; logout is POST-only.
- Database access only through the Django ORM (no raw SQL).
- Evidence uploads: JPG/PNG/WEBP only, verified with Pillow, max 5 MB each, max 3 per report.
- Phone numbers and emails are never shown publicly.
- Redirect targets (`next`) are checked to stay on this site.

For a public deployment set `DJANGO_DEBUG=False`, a long random `DJANGO_SECRET_KEY`, and proper `DJANGO_ALLOWED_HOSTS`. Serve `media/` and run `collectstatic` through a real web server.

---

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `'python' is not recognized` | Reinstall Python and tick “Add python.exe to PATH”, or use `py` instead of `python`. |
| `venv\Scripts\activate` is blocked in PowerShell | Use Command Prompt, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. |
| Port 8000 already in use | `python manage.py runserver 8001` and open http://127.0.0.1:8001/ |
| Maps show a grey box | You are offline, or the API key is wrong/restricted. Without a key, the embedded map needs internet only. |
| Demo prices look old | `python manage.py seed_data --reset` recreates them relative to today. |
| Forgot a password | `python manage.py changepassword user@lmpr.local` |
