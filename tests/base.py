import io
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from accounts.models import AccountStatus, Role, User
from markets.models import Area, Market
from price_reports.models import PriceReport
from products.models import Category, Product, Unit

TEMP_MEDIA = tempfile.mkdtemp(prefix="lmpr-test-media-")


def make_image(name="tag.jpg", fmt="JPEG", size=(64, 48)):
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 230, 200)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


@override_settings(MEDIA_ROOT=TEMP_MEDIA, ALLOWED_HOSTS=["testserver"])
class BaseTestCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(email="admin@test.bd", password="Admin@12345", full_name="Admin One")
        cls.staff = User.objects.create_user(email="staff@test.bd", password="Staff@12345", full_name="Staff One", role=Role.STAFF)
        cls.user = User.objects.create_user(email="user@test.bd", password="User@12345", full_name="Rakib Hasan", phone="01711111111")
        cls.user2 = User.objects.create_user(email="user2@test.bd", password="User@12345", full_name="Sumaiya Akter")
        cls.user3 = User.objects.create_user(email="user3@test.bd", password="User@12345", full_name="Arif Chowdhury")
        cls.blocked = User.objects.create_user(email="blocked@test.bd", password="User@12345", full_name="Blocked Person",
                                               account_status=AccountStatus.BLOCKED)
        cls.grains = Category.objects.create(name="Rice & Grains", icon="fa-wheat-awn")
        cls.veg = Category.objects.create(name="Vegetables", icon="fa-carrot")
        cls.sugar_salt = Category.objects.create(name="Sugar & Salt", icon="fa-cubes-stacked")
        cls.rice = Product.objects.create(name="Miniket Rice", brand="Local / Loose", category=cls.grains, unit=Unit.KG)
        cls.onion = Product.objects.create(name="Onion (Local)", brand="Local / Loose", category=cls.veg, unit=Unit.KG)
        cls.area_karwan = Area.objects.create(name="Karwan Bazar", city="Dhaka")
        cls.area_mirpur = Area.objects.create(name="Mirpur", city="Dhaka")
        cls.area_savar = Area.objects.create(name="Savar", city="Dhaka")
        cls.karwan = Market.objects.create(name="Karwan Bazar", address="Tejgaon", area=cls.area_karwan, city="Dhaka",
                                           latitude=Decimal("23.750900"), longitude=Decimal("90.393200"))
        cls.mirpur = Market.objects.create(name="Mirpur 1 Bazar", address="Mirpur 1", area=cls.area_mirpur, city="Dhaka",
                                           latitude=Decimal("23.795700"), longitude=Decimal("90.353700"))
        cls.today = timezone.localdate()

    def approved(self, product, market, price, days_ago=1, by=None):
        r = PriceReport.objects.create(submitted_by=by or self.user2, product=product, market=market, price=Decimal(price),
                                       description="seen", report_date=self.today - timedelta(days=days_ago),
                                       status=PriceReport.Status.ACTIVE)
        return r

    def pending(self, product=None, market=None, price="70", by=None, days_ago=0):
        return PriceReport.objects.create(submitted_by=by or self.user, product=product or self.rice, market=market or self.karwan,
                                          price=Decimal(price), description="seen at the gate",
                                          report_date=self.today - timedelta(days=days_ago))

    def login(self, user):
        self.client.force_login(user)
