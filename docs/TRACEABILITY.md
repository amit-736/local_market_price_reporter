# Traceability: diagrams → code

## Use case diagram

| Actor | Use case | Relationship | Where it is implemented |
|---|---|---|---|
| User | log in | «include» verify info | `accounts/views.py: login_view` |
| User | upload information | | `price_reports/views.py: submit` |
| User | review product | «extend» complain → «include» notify admin | `products/views.py: product_detail`, `price_reports/views.py: vote, add_comment`, `complaints/views.py: new_complaint` |
| User | view / visit product | «extend» view price history, view location, view price stats | `products/views.py: product_detail, price_history, compare`, `markets/views.py` |
| Staff (generalized from User) | recheck information | «include» check validity | `dashboard/staff_views.py: pending_reports, review_report`, `price_reports/validity.py` |
| Staff | collect data | «include» update storage | `dashboard/staff_views.py: collect_data, collect_data_api` |
| Admin (generalized from Staff) | add and manage market | | `dashboard/admin_views.py: markets, market_add, market_edit, market_toggle` |
| Admin, System | remove incorrect info | «include» check validity | `dashboard/admin_views.py: flagged, flagged_detail` |
| Admin, System | manage product information | | `dashboard/admin_views.py: products, product_add, product_edit` |
| Admin, System | manage issue | | `dashboard/admin_views.py: complaints, complaint_detail` |
| Admin, System | generate report | | `dashboard/admin_views.py: generate, summary, summary_pdf, summary_csv` |
| System | store data | «include» update storage | Django ORM saves in each workflow |

Generalization (Staff and Admin from User) is implemented with one `User` table plus `Staff` and `Admin` proxy models (`accounts/models.py`). `Admin` extends `Staff`, so admins can also use the staff pages.

## Class diagram

| Class | Model | Operations (class diagram → Python) |
|---|---|---|
| User | `accounts.User` | `register`, `login` (view), `logout` (view), `updateProfile → update_profile`, `searchProducts → search_products`, `submitPriceReport → submit_price_report`, `addComment → add_comment`, `verifyPriceReport → verify_price_report`, `reportIncorrectPrice → report_incorrect_price`, `viewPriceHistory → view_price_history`, `comparePrices → compare_prices` |
| Staff | `accounts.Staff` (proxy) | `reviewPriceReport`, `checkEvidence`, `approvePriceReport`, `rejectPriceReport`, `collectMarketData` (snake_case) |
| Admin | `accounts.Admin` (proxy) | `addMarket`, `updateMarket`, `deactivateMarket`, `addProduct`, `updateProduct`, `removeIncorrectReport`, `manageUser`, `resolveComplaint`, `generateReport` (+ `dismiss_complaint`, `keep_report` for the “not valid” / “correct” branches) |
| Product | `products.Product` | `updateDetails`, `getPriceReports`, `getPriceHistory` |
| Market | `markets.Market` | `updateDetails`, `getPriceReports` (latitude/longitude added for the map) |
| PriceReport | `price_reports.PriceReport` | `submit`, `addEvidence`, `changeStatus`, `getVerificationCount` |
| PriceEvidence | `price_reports.PriceEvidence` | `upload`, `delete` |
| Verification | `verification.Verification` | `saveVote` (one vote per user per report, enforced by a unique constraint; only on approved reports) |
| Comment | `verification.Comment` | `edit`, `delete` |
| Complaint | `complaints.Complaint` | `submit`, `updateStatus`, `resolve` |
| Notification | `notifications.Notification` | `send`, `markAsRead` |
| ReportSummary | `dashboard.ReportSummary` | `exportPDF`, `exportCSV` (+ product and market breakdowns) |
| Category (added) | `products.Category` | Admin `addCategory → add_category`; name unique; icon; active flag |
| Area (added) | `markets.Area` | Admin `addArea → add_area`; every Market belongs to one Area (city comes from the area) |


Additions after the first version: categories and areas are tables admins can extend (the class diagram had them as text attributes of Product and Market); `Product.image` holds a product photo; `Admin.delete_price_report()` permanently deletes any report. A price report needs an area and at least one evidence photo, and votes (`Verification.saveVote`) are accepted only once a report is approved (`ACTIVE`).

Enumerations: `VerificationDecision`, `ComplaintStatus`, `AccountStatus` exactly as in the class diagram. `ReportStatus` adds `PENDING` (see README §5).

Relationships: User 1–0..* PriceReport, Product 1–0..* PriceReport, Market 1–0..* PriceReport, PriceReport 1–0..* PriceEvidence / Verification / Comment / Complaint (composition: deleted with the report), User 1–0..* Notification, User 1–0..* Complaint.

## Sequence diagrams

### 1. Log In: `accounts/views.py: login_view`
`openLoginPage()` → `showLoginForm()` → `login(email, password)` → `retrieveUserDetails(email)` / `verifyInfo()` (`authenticate`) →
- [match, ACTIVE] `createSession()` (`login`) → `showDashboard(role)` (`dashboard_url_for`)
- [BLOCKED or INACTIVE] `accountBlockedMessage()`
- [invalid] `ErrorMessage()`

### 2. Upload Information: `price_reports/views.py: submit`
`searchProducts(keyword)` → `showProductList()` → `selectMarket(area)` (area filter) → `submitPriceReport(...)` → `validateInput()` (`PriceReportForm`) →
- [all fields valid] `PriceReport.submit()` → opt [evidence] `PriceEvidence.upload()` → `addEvidence()` → `storeData()` (transaction) → `successMessage()`
- [missing or invalid] `ErrorMessage()`

### 3. Review Product: `products/views.py: product_detail` and `price_reports/views.py`
`selectProduct()` → `getPriceReports()` → `showPriceReports()` → `verifyPriceReport()` → `saveVote()` → `getVerificationCount()` → `addComment()` → `showUpdatedReview()` → opt [price incorrect] `reportIncorrectPrice()` → `Complaint.submit()` → `Notification.send()` → `notifyAdmin()` → `complaintSubmitted()`

### 4. Recheck Information: `dashboard/staff_views.py: pending_reports, review_report`
`viewPendingReports()` → `retrievePendingReports()` → `reviewPriceReport()` → `getVerificationCount()` → `checkEvidence()` → `checkValidity()` (`price_reports/validity.py`) → `showValidityResult()` →
- [matches] `approvePriceReport()` → `changeStatus(ACTIVE)` → `approvedMessage()` (+ notification to reporter)
- [does not match] `rejectPriceReport(reason)` → `changeStatus(BLOCKED)` → `rejectedMessage()` (+ notification)

### 5. Collect Data: `dashboard/staff_views.py: collect_data, collect_data_api`, `templates/staff/collect.html`
`selectMarket()` → `Market.getPriceReports()` → `showMarketProducts()` → `collectMarketData()` → `validateData()` (`CollectDataForm`, includes duplicate check) →
- [valid] `submit()` → `updateStorage()` → `dataSavedMessage()`; [invalid or duplicate] `ErrorMessage()`
- [if internet fail] `temporarySave()` (browser localStorage queue); [connection restored] `syncData()` (JSON endpoint) → `resumeCollection()`

### 6. Remove Incorrect Info: `dashboard/admin_views.py: flagged, flagged_detail`
`viewFlaggedReports()` → `retrieveFlaggedReports()` (open complaints, or ≥2 inaccurate votes outnumbering accurate ones) → `selectReport()` → `getVerificationCount()` → `checkValidity()` → `showValidityResult()` →
- [incorrect] `removeIncorrectReport()` → `changeStatus(INACTIVE)` → complaints `updateStatus(RESOLVED)` → `Notification.send()` → `removedMessage()`
- [correct] complaints `updateStatus(DISMISSED)` → `reportKeptMessage()`

### 7. View Price Stats: `products/views.py: stats_search, price_history, compare`, `products/stats.py`
`searchProducts()` → `showProducts()` → `viewPriceStats()` → `getPriceHistory()` (approved only) →
- [reports available] `calculateStats()` → `showPriceStats()` (line chart, min/max/avg, latest) → opt [compare] `comparePrices(productId, area)` → `Market.getPriceReports()` → `showComparison()` (bar chart, cheapest market)
- [none] `noDataMessage()`

### 8. Manage Product Information: `dashboard/admin_views.py: products, product_add, product_edit`
`openProductManagement()` → `retrieveProducts()` → `showProductList()` →
- [add] `addProduct()` → `checkDuplicate(name, brand)` (`Product.clean`) → `create()` → `storeData()` → `productAddedMessage()`
- [update] `updateProduct()` → `updateDetails()` → `updateStorage()` → `productUpdatedMessage()`
- [duplicate or invalid] `ErrorMessage()`

### 9. Manage Issue: `dashboard/admin_views.py: complaints, complaint_detail`
`viewComplaints()` → `retrieveOpenComplaints()` → `Notification.markAsRead()` → `showComplaintList()` → `selectComplaint()` → `updateStatus(UNDER_REVIEW)` → `getVerificationCount()` → `showComplaintDetails()` →
- [valid] `resolveComplaint()` → `resolve()` → `PriceReport.changeStatus(BLOCKED)` → `updateStorage()` → `send()` → `issueResolvedMessage()`
- [not valid] `updateStatus(DISMISSED)` → `updateStorage()` → `send()` → `issueDismissedMessage()`

Each workflow has automated tests in `tests/`.
