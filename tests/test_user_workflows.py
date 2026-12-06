"""Sequence diagrams 2 (Upload Information), 3 (Review Product) and 7 (View Price Stats)."""
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from complaints.models import Complaint, ComplaintStatus
from notifications.models import Notification, NotificationType
from price_reports.models import PriceEvidence, PriceReport
from verification.models import Comment, Verification

from .base import BaseTestCase, make_image


class UploadInformationTests(BaseTestCase):
    def form(self, **over):
        data = {"product": self.rice.pk, "area": self.area_karwan.pk, "market": self.karwan.pk, "price": "72",
                "report_date": self.today.isoformat(), "description": "Shop near the north gate",
                "evidence": [make_image("tag.jpg")]}
        data.update(over)
        return data

    def test_submit_page_lists_every_active_product(self):
        self.login(self.user)
        resp = self.client.get(reverse("price_reports:submit"))
        self.assertContains(resp, "Miniket Rice")
        self.assertContains(resp, "Onion (Local)")
        self.assertContains(resp, 'name="product"', count=2)
        self.onion.is_active = False
        self.onion.save()
        resp = self.client.get(reverse("price_reports:submit"))
        self.assertNotContains(resp, "Onion (Local)")

    def test_photo_is_required(self):
        self.login(self.user)
        resp = self.client.post(reverse("price_reports:submit"), self.form(evidence=[]))
        self.assertContains(resp, "Add at least one photo")
        self.assertFalse(PriceReport.objects.exists())

    def test_area_is_required_and_must_match_market(self):
        self.login(self.user)
        resp = self.client.post(reverse("price_reports:submit"), self.form(area=""))
        self.assertContains(resp, "Choose the area of the market.")
        resp = self.client.post(reverse("price_reports:submit"), self.form(area=self.area_mirpur.pk))
        self.assertContains(resp, "isn&#x27;t in Mirpur")
        self.assertFalse(PriceReport.objects.exists())

    def test_market_link_preselects_area(self):
        self.login(self.user)
        resp = self.client.get(reverse("price_reports:submit"), {"market": self.mirpur.pk, "product": self.onion.pk})
        self.assertContains(resp, f'<option value="{self.area_mirpur.pk}" selected>')
        self.assertContains(resp, f'value="{self.onion.pk}" checked')

    def test_valid_report_with_evidence_is_saved_pending(self):
        self.login(self.user)
        data = self.form()
        data["evidence"] = [make_image("a.jpg"), make_image("b.png", "PNG")]
        resp = self.client.post(reverse("price_reports:submit"), data)
        report = PriceReport.objects.get()
        self.assertRedirects(resp, report.get_absolute_url())
        self.assertEqual(report.status, PriceReport.Status.PENDING)
        self.assertEqual(report.submitted_by, self.user)
        self.assertEqual(report.price, Decimal("72"))
        self.assertEqual(report.evidence.count(), 2)
        self.assertTrue(all(e.file.storage.exists(e.file.name) for e in report.evidence.all()))
        msgs = [str(m) for m in resp.wsgi_request._messages]
        self.assertTrue(any("waiting for staff review" in m for m in msgs))

    def test_missing_or_invalid_fields_show_errors(self):
        self.login(self.user)
        resp = self.client.post(reverse("price_reports:submit"), self.form(price="", market=""))
        self.assertContains(resp, "Enter the price you saw.")
        self.assertContains(resp, "Choose the market")
        future = (self.today + timedelta(days=2)).isoformat()
        resp = self.client.post(reverse("price_reports:submit"), self.form(report_date=future, price="-5"))
        self.assertContains(resp, "can&#x27;t be in the future")
        self.assertFalse(PriceReport.objects.exists())

    def test_non_image_evidence_rejected(self):
        self.login(self.user)
        data = self.form()
        data["evidence"] = [SimpleUploadedFile("receipt.jpg", b"not really an image", content_type="image/jpeg")]
        resp = self.client.post(reverse("price_reports:submit"), data)
        self.assertContains(resp, "not a readable image")
        self.assertFalse(PriceReport.objects.exists())
        self.assertFalse(PriceEvidence.objects.exists())

    def test_too_many_photos_rejected(self):
        self.login(self.user)
        data = self.form()
        data["evidence"] = [make_image(f"{i}.jpg") for i in range(4)]
        resp = self.client.post(reverse("price_reports:submit"), data)
        self.assertContains(resp, "at most 3 photos")

    def test_inactive_market_or_product_cannot_be_used(self):
        self.login(self.user)
        self.mirpur.is_active = False
        self.mirpur.save()
        resp = self.client.post(reverse("price_reports:submit"), self.form(market=self.mirpur.pk))
        self.assertContains(resp, "Select a valid choice")
        self.assertFalse(PriceReport.objects.exists())


class ReviewProductTests(BaseTestCase):
    def setUp(self):
        self.report = self.approved(self.rice, self.karwan, "72", by=self.user2)

    def test_product_page_lists_reports(self):
        self.pending(by=self.user2, price="74")
        self.login(self.user)
        resp = self.client.get(reverse("products:detail", args=[self.rice.pk]))
        self.assertContains(resp, "Karwan Bazar")
        self.assertContains(resp, "Pending review")
        self.assertContains(resp, "Votes open after approval")

    def test_cannot_vote_before_approval(self):
        pending = self.pending(by=self.user2)
        self.login(self.user)
        resp = self.client.post(reverse("price_reports:vote", args=[pending.pk]), {"decision": "ACCURATE"}, follow=True)
        self.assertContains(resp, "once staff have approved this report")
        self.assertFalse(Verification.objects.filter(report=pending).exists())
        resp = self.client.get(pending.get_absolute_url())
        self.assertContains(resp, "Voting opens after staff approve this report")
        self.assertNotContains(resp, "Save my vote")
        # Once approved, the same user can vote.
        self.staff.as_staff().approve_price_report(pending)
        self.client.post(reverse("price_reports:vote", args=[pending.pk]), {"decision": "ACCURATE"})
        self.assertEqual(Verification.objects.filter(report=pending).count(), 1)

    def test_vote_once_only(self):
        self.login(self.user)
        url = reverse("price_reports:vote", args=[self.report.pk])
        self.client.post(url, {"decision": "ACCURATE"})
        self.client.post(url, {"decision": "INACCURATE"})
        self.assertEqual(Verification.objects.filter(report=self.report).count(), 1)
        self.assertEqual(self.report.get_verification_count()["accurate"], 1)

    def test_cannot_vote_on_own_report(self):
        self.login(self.user2)
        self.client.post(reverse("price_reports:vote", args=[self.report.pk]), {"decision": "ACCURATE"})
        self.assertFalse(Verification.objects.exists())

    def test_comment_add_edit_delete(self):
        self.login(self.user)
        self.client.post(reverse("price_reports:comment", args=[self.report.pk]), {"content": "Same price yesterday."})
        c = Comment.objects.get()
        self.client.post(reverse("price_reports:comment_edit", args=[c.pk]), {"content": "Same price today."})
        c.refresh_from_db()
        self.assertEqual(c.content, "Same price today.")
        self.login(self.user3)
        self.assertEqual(self.client.post(reverse("price_reports:comment_delete", args=[c.pk])).status_code, 403)
        self.login(self.user)
        self.client.post(reverse("price_reports:comment_delete", args=[c.pk]))
        self.assertFalse(Comment.objects.exists())

    def test_complaint_notifies_admin(self):
        """reportIncorrectPrice() -> submit() -> send() -> notifyAdmin()"""
        self.login(self.user)
        resp = self.client.post(reverse("complaints:new", args=[self.report.pk]),
                                {"reason": "Price is too high", "details": "Everyone else sells at 60 taka."})
        self.assertRedirects(resp, reverse("complaints:mine"))
        c = Complaint.objects.get()
        self.assertEqual(c.status, ComplaintStatus.OPEN)
        n = Notification.objects.get(recipient=self.admin)
        self.assertEqual(n.notification_type, NotificationType.COMPLAINT_SUBMITTED)
        # A second open complaint from the same user is not created
        self.client.post(reverse("complaints:new", args=[self.report.pk]),
                         {"reason": "Other", "details": "Still wrong, I checked again."})
        self.assertEqual(Complaint.objects.count(), 1)

    def test_cannot_complain_about_own_report(self):
        self.login(self.user2)
        self.client.post(reverse("complaints:new", args=[self.report.pk]), {"reason": "Other", "details": "Testing my own report"})
        self.assertFalse(Complaint.objects.exists())


class ViewPriceStatsTests(BaseTestCase):
    def test_stats_use_approved_reports_only(self):
        self.approved(self.rice, self.karwan, "70", days_ago=2)
        self.approved(self.rice, self.mirpur, "80", days_ago=1)
        self.pending(price="500")  # must not affect the numbers
        self.login(self.user)
        resp = self.client.get(reverse("products:history", args=[self.rice.pk]))
        s = resp.context["summary"]
        self.assertEqual(s["count"], 2)
        self.assertEqual(s["low"], Decimal("70"))
        self.assertEqual(s["high"], Decimal("80"))
        self.assertEqual(s["avg"], Decimal("75"))
        self.assertEqual(len(resp.context["timeline"]["labels"]), 2)

    def test_market_filter(self):
        self.approved(self.rice, self.karwan, "70")
        self.approved(self.rice, self.mirpur, "80")
        self.login(self.user)
        resp = self.client.get(reverse("products:history", args=[self.rice.pk]), {"market": self.mirpur.pk})
        self.assertEqual(resp.context["summary"]["count"], 1)

    def test_no_data_message(self):
        self.login(self.user)
        resp = self.client.get(reverse("products:history", args=[self.onion.pk]))
        self.assertContains(resp, "No price reports found")

    def test_compare_finds_cheapest_market_and_area_filter(self):
        self.approved(self.rice, self.karwan, "68")
        self.approved(self.rice, self.karwan, "70")
        self.approved(self.rice, self.mirpur, "78")
        self.login(self.user)
        resp = self.client.get(reverse("products:compare", args=[self.rice.pk]))
        self.assertEqual(resp.context["cheapest"]["market__name"], "Karwan Bazar")
        self.assertEqual(resp.context["rows"][0]["avg"], Decimal("69"))
        resp = self.client.get(reverse("products:compare", args=[self.rice.pk]), {"area": "Mirpur"})
        self.assertEqual([r["market__name"] for r in resp.context["rows"]], ["Mirpur 1 Bazar"])

    def test_product_search(self):
        self.login(self.user)
        resp = self.client.get(reverse("products:list"), {"q": "onion"})
        self.assertContains(resp, "Onion (Local)")
        self.assertNotContains(resp, "Miniket Rice")
