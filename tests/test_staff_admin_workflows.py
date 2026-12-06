"""Sequence diagrams 4 (Recheck Information), 5 (Collect Data), 6 (Remove Incorrect Info),
8 (Manage Product Information) and 9 (Manage Issue), plus markets, users and reports."""
import json
from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.urls import reverse

from accounts.models import AccountStatus, Role, User
from complaints.models import Complaint, ComplaintStatus
from dashboard.models import ReportSummary
from markets.models import Area, Market
from notifications.models import Notification, NotificationType
from price_reports.models import PriceEvidence, PriceReport
from products.models import Category, Product
from verification.models import Verification

from .base import BaseTestCase, make_image


class RecheckInformationTests(BaseTestCase):
    def setUp(self):
        self.report = self.pending()
        self.login(self.staff)

    def test_pending_list_and_review_page(self):
        resp = self.client.get(reverse("staff:pending"))
        self.assertContains(resp, "Miniket Rice")
        resp = self.client.get(reverse("staff:review", args=[self.report.pk]))
        self.assertContains(resp, "Validity check")
        self.assertIn("verdict", resp.context["validity"])

    def test_approve_sets_active_and_notifies(self):
        self.client.post(reverse("staff:review", args=[self.report.pk]), {"action": "approve"})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.ACTIVE)
        self.assertEqual(self.report.reviewed_by, self.staff)
        self.assertTrue(Notification.objects.filter(recipient=self.user, notification_type=NotificationType.REPORT_APPROVED).exists())

    def test_reject_needs_reason_then_blocks_and_notifies(self):
        url = reverse("staff:review", args=[self.report.pk])
        self.client.post(url, {"action": "reject", "reason": ""})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.PENDING)
        self.client.post(url, {"action": "reject", "reason": "Price doesn't match the photo."})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.BLOCKED)
        self.assertEqual(self.report.review_note, "Price doesn't match the photo.")
        n = Notification.objects.get(recipient=self.user, notification_type=NotificationType.REPORT_REJECTED)
        self.assertIn("Price doesn't match the photo.", n.message)

    def test_already_reviewed_report_cannot_be_changed(self):
        self.report.change_status(PriceReport.Status.ACTIVE, by=self.admin)
        self.client.post(reverse("staff:review", args=[self.report.pk]), {"action": "reject", "reason": "late"})
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.ACTIVE)


class CollectDataTests(BaseTestCase):
    def data(self, **over):
        d = {"market": self.karwan.pk, "product": self.onion.pk, "price": "75", "report_date": self.today.isoformat(), "description": ""}
        d.update(over)
        return d

    def test_collect_saves_approved_staff_report(self):
        self.login(self.staff)
        resp = self.client.post(reverse("staff:collect"), self.data())
        self.assertEqual(resp.status_code, 302)
        r = PriceReport.objects.get()
        self.assertEqual((r.status, r.source, r.submitted_by), (PriceReport.Status.ACTIVE, PriceReport.Source.STAFF, self.staff))

    def test_duplicate_and_invalid_data_rejected(self):
        self.login(self.staff)
        self.client.post(reverse("staff:collect"), self.data())
        resp = self.client.post(reverse("staff:collect"), self.data())
        self.assertContains(resp, "already collected")
        resp = self.client.post(reverse("staff:collect"), self.data(price="0"))
        self.assertContains(resp, "greater than or equal to 0.01")
        self.assertEqual(PriceReport.objects.count(), 1)

    def test_json_api_used_for_offline_sync(self):
        self.login(self.staff)
        url = reverse("staff:collect_api")
        resp = self.client.post(url, json.dumps(self.data(price="80")), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["ok"])
        resp = self.client.post(url, json.dumps(self.data(product="")), content_type="application/json")
        self.assertEqual(resp.status_code, 422)
        self.assertIn("product", resp.json()["errors"])

    def test_users_cannot_collect(self):
        self.login(self.user)
        self.assertEqual(self.client.post(reverse("staff:collect"), self.data()).status_code, 403)


class RemoveIncorrectInfoTests(BaseTestCase):
    def setUp(self):
        self.report = self.approved(self.rice, self.karwan, "180", by=self.user2)
        self.complaint = Complaint(report=self.report, user=self.user, reason="Price is too high", details="Far above every other shop.")
        self.complaint.submit()
        self.login(self.admin)

    def test_flagged_list_includes_complained_report(self):
        resp = self.client.get(reverse("manage:flagged"))
        self.assertContains(resp, "Miniket Rice")

    def test_flagged_by_votes(self):
        r = self.approved(self.onion, self.mirpur, "300", by=self.user3)
        for u in (self.user, self.user2):
            u.verify_price_report(r, "INACCURATE")
        resp = self.client.get(reverse("manage:flagged"))
        self.assertIn(r.pk, [x.pk for x in resp.context["page_obj"]])

    def test_remove_incorrect_report(self):
        self.client.post(reverse("manage:flagged_detail", args=[self.report.pk]), {"action": "remove"})
        self.report.refresh_from_db()
        self.complaint.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.INACTIVE)
        self.assertEqual(self.complaint.status, ComplaintStatus.RESOLVED)
        self.assertTrue(Notification.objects.filter(recipient=self.user, notification_type=NotificationType.COMPLAINT_RESOLVED).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.user2, notification_type=NotificationType.REPORT_REMOVED).exists())

    def test_keep_correct_report(self):
        self.client.post(reverse("manage:flagged_detail", args=[self.report.pk]), {"action": "keep"})
        self.report.refresh_from_db()
        self.complaint.refresh_from_db()
        self.assertEqual(self.report.status, PriceReport.Status.ACTIVE)
        self.assertEqual(self.complaint.status, ComplaintStatus.DISMISSED)


class ManageIssueTests(BaseTestCase):
    def setUp(self):
        self.report = self.approved(self.rice, self.karwan, "150", by=self.user2)
        self.complaint = Complaint(report=self.report, user=self.user, reason="Price is too high", details="Twice the usual price.")
        self.complaint.submit()
        self.login(self.admin)

    def test_list_marks_notifications_read_and_detail_sets_under_review(self):
        self.assertTrue(Notification.objects.filter(recipient=self.admin, is_read=False).exists())
        self.client.get(reverse("manage:complaints"))
        self.assertFalse(Notification.objects.filter(recipient=self.admin, is_read=False).exists())
        self.client.get(reverse("manage:complaint_detail", args=[self.complaint.pk]))
        self.complaint.refresh_from_db()
        self.assertEqual(self.complaint.status, ComplaintStatus.UNDER_REVIEW)

    def test_resolve_valid_complaint_blocks_report(self):
        self.client.post(reverse("manage:complaint_detail", args=[self.complaint.pk]),
                         {"decision": "resolve", "resolution": "Confirmed wrong; the report was blocked."})
        self.complaint.refresh_from_db()
        self.report.refresh_from_db()
        self.assertEqual(self.complaint.status, ComplaintStatus.RESOLVED)
        self.assertEqual(self.complaint.handled_by, self.admin)
        self.assertEqual(self.report.status, PriceReport.Status.BLOCKED)
        self.assertTrue(Notification.objects.filter(recipient=self.user, notification_type=NotificationType.COMPLAINT_RESOLVED).exists())

    def test_dismiss_invalid_complaint_keeps_report(self):
        self.client.post(reverse("manage:complaint_detail", args=[self.complaint.pk]),
                         {"decision": "dismiss", "resolution": "The photo shows this price."})
        self.complaint.refresh_from_db()
        self.report.refresh_from_db()
        self.assertEqual(self.complaint.status, ComplaintStatus.DISMISSED)
        self.assertEqual(self.report.status, PriceReport.Status.ACTIVE)
        self.assertTrue(Notification.objects.filter(recipient=self.user, notification_type=NotificationType.COMPLAINT_DISMISSED).exists())


class ManageProductInformationTests(BaseTestCase):
    def setUp(self):
        self.login(self.admin)

    def product_data(self, **over):
        d = {"name": "Sugar", "brand": "Local / Loose", "category": self.sugar_salt.pk, "unit": "per kg", "description": "", "is_active": "on"}
        d.update(over)
        return d

    def test_add_product(self):
        resp = self.client.post(reverse("manage:product_add"), self.product_data())
        self.assertRedirects(resp, reverse("manage:products"))
        self.assertTrue(Product.objects.filter(name="Sugar").exists())

    def test_duplicate_product_rejected(self):
        resp = self.client.post(reverse("manage:product_add"), self.product_data(name="miniket rice"))
        self.assertContains(resp, "already exists")
        self.assertEqual(Product.objects.filter(name__iexact="miniket rice").count(), 1)

    def test_update_product(self):
        resp = self.client.post(reverse("manage:product_edit", args=[self.onion.pk]),
                                self.product_data(name="Onion (Deshi)", category=self.veg.pk, is_active=""))
        self.assertRedirects(resp, reverse("manage:products"))
        self.onion.refresh_from_db()
        self.assertEqual(self.onion.name, "Onion (Deshi)")
        self.assertFalse(self.onion.is_active)

    def test_invalid_product_data(self):
        resp = self.client.post(reverse("manage:product_add"), self.product_data(name="", category="Nope"))
        self.assertContains(resp, "This field is required")
        self.assertEqual(Product.objects.count(), 2)


class MarketUserReportTests(BaseTestCase):
    def setUp(self):
        self.login(self.admin)

    def test_add_market_inside_dhaka_only(self):
        base = {"name": "Savar Bazar", "address": "Bus stand", "area": self.area_savar.pk, "city": "Dhaka", "contact_number": "01700-111212", "is_active": "on"}
        resp = self.client.post(reverse("manage:market_add"), dict(base, latitude="22.3569", longitude="91.7832"))  # Chattogram
        self.assertContains(resp, "inside Dhaka Division")
        self.client.post(reverse("manage:market_add"), dict(base, latitude="23.845000", longitude="90.258000"))
        self.assertTrue(Market.objects.filter(name="Savar Bazar").exists())

    def test_deactivate_market(self):
        self.client.post(reverse("manage:market_toggle", args=[self.mirpur.pk]))
        self.mirpur.refresh_from_db()
        self.assertFalse(self.mirpur.is_active)

    def test_block_user_and_cannot_block_self(self):
        self.client.post(reverse("manage:user_edit", args=[self.user3.pk]), {"role": "USER", "account_status": "BLOCKED"})
        self.user3.refresh_from_db()
        self.assertEqual(self.user3.account_status, AccountStatus.BLOCKED)
        self.client.post(reverse("manage:user_edit", args=[self.admin.pk]), {"role": "USER", "account_status": "ACTIVE"})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, Role.ADMIN)

    def test_create_staff_account_can_log_in(self):
        self.client.post(reverse("manage:user_add"), {"full_name": "New Staff", "email": "ns@test.bd", "phone": "",
                                                      "role": "STAFF", "password": "Staff#Strong2026"})
        u = User.objects.get(email="ns@test.bd")
        self.assertEqual(u.role, Role.STAFF)
        self.client.logout()
        resp = self.client.post(reverse("accounts:login"), {"email": "ns@test.bd", "password": "Staff#Strong2026"})
        self.assertRedirects(resp, reverse("staff:dashboard"))

    def test_generate_report_and_exports(self):
        self.approved(self.rice, self.karwan, "70", days_ago=3)
        self.approved(self.rice, self.mirpur, "80", days_ago=2)
        PriceReport.objects.create(submitted_by=self.user, product=self.onion, market=self.karwan, price=Decimal("60"),
                                   report_date=self.today, status=PriceReport.Status.BLOCKED)
        resp = self.client.post(reverse("manage:generate"), {"start_date": (self.today - timedelta(days=10)).isoformat(),
                                                             "end_date": self.today.isoformat()})
        s = ReportSummary.objects.get()
        self.assertRedirects(resp, reverse("manage:summary", args=[s.pk]))
        self.assertEqual((s.total_reports, s.approved_reports, s.blocked_reports), (3, 2, 1))
        self.assertEqual(s.average_reported_price, Decimal("75.00"))
        csv = self.client.get(reverse("manage:summary_csv", args=[s.pk]))
        self.assertEqual(csv["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Miniket Rice", csv.content.decode("utf-8"))
        pdf = self.client.get(reverse("manage:summary_pdf", args=[s.pk]))
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_report_dates_validated(self):
        resp = self.client.post(reverse("manage:generate"), {"start_date": self.today.isoformat(),
                                                             "end_date": (self.today - timedelta(days=5)).isoformat()})
        self.assertContains(resp, "on or after the start date")
        self.assertFalse(ReportSummary.objects.exists())

    def test_dashboard_counts_come_from_database(self):
        self.pending()
        resp = self.client.get(reverse("manage:dashboard"))
        s = resp.context["stats"]
        self.assertEqual(s["users"], User.objects.count())
        self.assertEqual(s["pending_reports"], 1)
        self.assertEqual(s["markets"], 2)


class NotificationTests(BaseTestCase):
    def test_mark_read_and_open(self):
        n = Notification.send(self.user, "Hello", link=reverse("products:list"))
        Notification.send(self.user, "Second")
        self.login(self.user)
        resp = self.client.get(reverse("notifications:open", args=[n.pk]))
        self.assertRedirects(resp, reverse("products:list"))
        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.client.post(reverse("notifications:read_all"))
        self.assertFalse(self.user.notifications.filter(is_read=False).exists())

    def test_cannot_open_someone_elses_notification(self):
        n = Notification.send(self.user2, "Private")
        self.login(self.user)
        self.assertEqual(self.client.get(reverse("notifications:open", args=[n.pk])).status_code, 404)


class SeedCommandTests(BaseTestCase):
    def test_seed_data_creates_demo_accounts_and_reports(self):
        call_command("seed_data", "--reset", verbosity=0)
        for email in ("admin@lmpr.local", "staff@lmpr.local", "user@lmpr.local"):
            self.assertTrue(User.objects.filter(email=email).exists())
        self.assertGreater(PriceReport.objects.approved().count(), 500)
        self.assertTrue(PriceReport.objects.pending().exists())
        self.assertTrue(Complaint.objects.exists())
        self.assertTrue(User.objects.get(email="admin@lmpr.local").check_password("Admin@12345"))
        # Every demo report has a photo, every product has a photo, and nobody voted on a pending report.
        self.assertFalse(PriceReport.objects.filter(evidence__isnull=True).exists())
        self.assertFalse(Product.objects.filter(image="").exists())
        self.assertFalse(Verification.objects.filter(report__status=PriceReport.Status.PENDING).exists())


class AdminCatalogueTests(BaseTestCase):
    """Admins can create categories and areas, see the staff list and delete any price report."""

    def setUp(self):
        self.login(self.admin)

    def test_create_category_and_use_it_for_a_product(self):
        resp = self.client.post(reverse("manage:categories"), {"name": "Bakery", "icon": "fa-bread-slice", "is_active": "on"})
        self.assertRedirects(resp, reverse("manage:categories"))
        bakery = Category.objects.get(name="Bakery")
        resp = self.client.post(reverse("manage:categories"), {"name": "bakery", "icon": "fa-bread-slice", "is_active": "on"})
        self.assertContains(resp, "already exists")
        resp = self.client.post(reverse("manage:product_add"), {"name": "Bread", "brand": "Local / Loose", "category": bakery.pk,
                                                                 "unit": "per packet", "description": "", "is_active": "on",
                                                                 "image": make_image("bread.jpg")})
        self.assertRedirects(resp, reverse("manage:products"))
        bread = Product.objects.get(name="Bread")
        self.assertEqual(bread.category, bakery)
        self.assertTrue(bread.image.name.startswith("products/"))

    def test_create_area_and_add_market_in_it(self):
        resp = self.client.post(reverse("manage:areas"), {"name": "Uttara", "city": "Dhaka", "is_active": "on"})
        self.assertRedirects(resp, reverse("manage:areas"))
        uttara = Area.objects.get(name="Uttara")
        resp = self.client.post(reverse("manage:market_add"), {"name": "Uttara Sector 7 Bazar", "address": "Sector 7", "area": uttara.pk,
                                                                "latitude": "23.868000", "longitude": "90.398000", "is_active": "on"})
        self.assertRedirects(resp, reverse("manage:markets"))
        m = Market.objects.get(name="Uttara Sector 7 Bazar")
        self.assertEqual((m.area, m.city), (uttara, "Dhaka"))
        # The new area is offered on the submit page.
        self.assertContains(self.client.get(reverse("price_reports:submit")), "Uttara")

    def test_staff_list(self):
        resp = self.client.get(reverse("manage:staff"))
        self.assertContains(resp, "Staff One")
        self.assertContains(resp, "Admin One")
        self.assertNotContains(resp, "Rakib Hasan")
        resp = self.client.get(reverse("manage:staff"), {"role": "STAFF"})
        self.assertNotContains(resp, "admin@test.bd")
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse("manage:staff")).status_code, 403)

    def test_admin_can_delete_any_report(self):
        r = self.approved(self.rice, self.karwan, "72", by=self.user)
        Verification.objects.create(report=r, user=self.user2, decision="ACCURATE")
        resp = self.client.post(reverse("manage:report_delete", args=[r.pk]))
        self.assertRedirects(resp, reverse("manage:reports"))
        self.assertFalse(PriceReport.objects.filter(pk=r.pk).exists())
        self.assertFalse(Verification.objects.exists())
        self.assertTrue(Notification.objects.filter(recipient=self.user, notification_type=NotificationType.REPORT_REMOVED).exists())
        # GET is refused and other roles can't delete.
        r2 = self.pending()
        self.assertEqual(self.client.get(reverse("manage:report_delete", args=[r2.pk])).status_code, 405)
        self.login(self.staff)
        self.assertEqual(self.client.post(reverse("manage:report_delete", args=[r2.pk])).status_code, 403)
        self.assertTrue(PriceReport.objects.filter(pk=r2.pk).exists())

    def test_deleting_report_keeps_shared_photo_files(self):
        r1, r2 = self.pending(), self.pending(price="71")
        e1 = PriceEvidence(report=r1)
        e1.upload(make_image("shared.jpg"))
        e2 = PriceEvidence.objects.create(report=r2, file=e1.file.name)
        self.client.post(reverse("manage:report_delete", args=[r1.pk]))
        self.assertTrue(e2.file.storage.exists(e2.file.name))
