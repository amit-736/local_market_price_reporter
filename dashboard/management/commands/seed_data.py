"""
python manage.py seed_data          # add sample data (skips if it is already there)
python manage.py seed_data --reset  # delete the sample data and create it again

Creates demo accounts, product categories, areas, Dhaka Division markets,
everyday products (each with a photo) and about 45 days of price reports. Every
report has an evidence photo: the product photo with a price tag showing the
reported price. Votes are only added to approved reports, as in the app.
Prices are realistic but invented for demonstration.
"""
import io
import random
import re
from pathlib import Path
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import AccountStatus, Role, User
from complaints.models import Complaint, ComplaintStatus
from dashboard.models import ActivityLog, ReportSummary
from markets.models import Area, Market
from notifications.models import Notification, NotificationType
from price_reports.models import PriceEvidence, PriceReport
from products.models import Category, CategoryIcon, Product, Unit
from verification.models import Comment, Verification

DEMO_DOMAIN = "@lmpr.local"
PHOTO_DIR = Path(__file__).resolve().parents[2] / "seed_photos"  # dashboard/seed_photos/<product-slug>.jpg

CATEGORIES = [
    ("Rice & Grains", CategoryIcon.WHEAT), ("Lentils & Pulses", CategoryIcon.SEEDLING), ("Cooking Oil", CategoryIcon.BOTTLE),
    ("Vegetables", CategoryIcon.CARROT), ("Spices", CategoryIcon.PEPPER), ("Eggs, Fish & Meat", CategoryIcon.EGG),
    ("Sugar & Salt", CategoryIcon.CUBES), ("Dairy", CategoryIcon.COW), ("Fruits", CategoryIcon.APPLE), ("Other", CategoryIcon.BASKET),
]

ACCOUNTS = [
    # email, password, full name, phone, role, status
    ("admin@lmpr.local", "Admin@12345", "Farhana Rahman", "01711000001", Role.ADMIN, AccountStatus.ACTIVE),
    ("staff@lmpr.local", "Staff@12345", "Tanvir Hossain", "01811000002", Role.STAFF, AccountStatus.ACTIVE),
    ("staff2@lmpr.local", "Staff@12345", "Nusrat Jahan", "01911000003", Role.STAFF, AccountStatus.ACTIVE),
    ("user@lmpr.local", "User@12345", "Rakib Hasan", "01611000004", Role.USER, AccountStatus.ACTIVE),
    ("sumaiya@lmpr.local", "User@12345", "Sumaiya Akter", "01511000005", Role.USER, AccountStatus.ACTIVE),
    ("arif@lmpr.local", "User@12345", "Arif Chowdhury", "01311000006", Role.USER, AccountStatus.ACTIVE),
    ("mitu@lmpr.local", "User@12345", "Mitu Das", "01711000007", Role.USER, AccountStatus.ACTIVE),
    ("sohel@lmpr.local", "User@12345", "Sohel Rana", "01811000008", Role.USER, AccountStatus.ACTIVE),
    ("tania@lmpr.local", "User@12345", "Tania Sultana", "01911000009", Role.USER, AccountStatus.ACTIVE),
    ("jamal@lmpr.local", "User@12345", "Jamal Uddin", "01611000010", Role.USER, AccountStatus.ACTIVE),
    ("blocked@lmpr.local", "User@12345", "Spam Account", "01511000011", Role.USER, AccountStatus.BLOCKED),
]

# name, address, area, city, contact, lat, lng, price factor (cheaper < 1 < dearer)
MARKETS = [
    ("Karwan Bazar Kitchen Market", "Karwan Bazar Rd, Tejgaon", "Karwan Bazar", "Dhaka", "01700-111201", 23.750900, 90.393200, 0.95),
    ("Shyambazar Wholesale Market", "Shyambazar, Sutrapur", "Old Dhaka", "Dhaka", "01700-111202", 23.708600, 90.412000, 0.92),
    ("Mohammadpur Krishi Market", "Krishi Market, Mohammadpur", "Mohammadpur", "Dhaka", "01700-111203", 23.765100, 90.355000, 0.98),
    ("Jatrabari Kacha Bazar", "Jatrabari Chowrasta", "Jatrabari", "Dhaka", "01700-111204", 23.710400, 90.434700, 0.97),
    ("Mirpur 1 Kacha Bazar", "Section 1, Mirpur", "Mirpur", "Dhaka", "01700-111205", 23.795700, 90.353700, 1.00),
    ("New Market Kacha Bazar", "Mirpur Rd, New Market", "New Market", "Dhaka", "01700-111206", 23.733000, 90.384600, 1.03),
    ("Shantinagar Bazar", "Shantinagar Mor", "Shantinagar", "Dhaka", "01700-111207", 23.739300, 90.414200, 1.04),
    ("Hatirpool Bazar", "Hatirpool, Kathalbagan", "Hatirpool", "Dhaka", "01700-111208", 23.741000, 90.392600, 1.02),
    ("Gulshan 1 DNCC Market", "Gulshan Circle 1", "Gulshan", "Dhaka", "01700-111209", 23.780600, 90.416600, 1.12),
    ("Tongi Bazar", "Station Rd, Tongi", "Tongi", "Gazipur", "01700-111210", 23.893000, 90.405000, 0.94),
    ("Digu Babu Bazar", "Digu Babu Bazar, Narayanganj Sadar", "Narayanganj Sadar", "Narayanganj", "01700-111211", 23.619000, 90.500000, 0.96),
    ("Savar Bazar", "Savar Bus Stand", "Savar", "Dhaka", "01700-111212", 23.845000, 90.258000, 0.95),
    ("Tangail Park Bazar", "Park Bazar, Tangail Sadar", "Tangail Sadar", "Tangail", "01700-111213", 24.251000, 89.918000, 0.93),
]

# name, brand, category, unit, base price (BDT), trend over the period (+0.10 = rises 10%), description
PRODUCTS = [
    ("Miniket Rice", "Local / Loose", "Rice & Grains", Unit.KG, 72, 0.03, "Popular fine rice sold loose."),
    ("Nazirshail Rice", "Local / Loose", "Rice & Grains", Unit.KG, 80, 0.02, "Premium fine rice."),
    ("Coarse Rice (Mota Chal)", "Local / Loose", "Rice & Grains", Unit.KG, 54, 0.04, "Everyday coarse rice."),
    ("Atta (Loose Flour)", "Local / Loose", "Rice & Grains", Unit.KG, 45, 0.00, "Loose whole-wheat flour."),
    ("Masoor Dal (Coarse)", "Local / Loose", "Lentils & Pulses", Unit.KG, 108, -0.02, "Bold red lentils."),
    ("Masoor Dal (Fine)", "Local / Loose", "Lentils & Pulses", Unit.KG, 135, -0.01, "Fine red lentils."),
    ("Soybean Oil (Bottled)", "Teer", "Cooking Oil", Unit.LITRE, 175, 0.00, "1 litre bottle."),
    ("Soybean Oil (Loose)", "Local / Loose", "Cooking Oil", Unit.LITRE, 158, 0.01, "Loose soybean oil."),
    ("Palm Oil (Loose)", "Local / Loose", "Cooking Oil", Unit.LITRE, 148, 0.01, "Loose palm oil."),
    ("Onion (Local)", "Local / Loose", "Vegetables", Unit.KG, 70, 0.18, "Deshi onion."),
    ("Onion (Imported)", "Local / Loose", "Vegetables", Unit.KG, 58, 0.10, "Indian onion."),
    ("Potato", "Local / Loose", "Vegetables", Unit.KG, 32, -0.12, "Diamond potato."),
    ("Garlic (Local)", "Local / Loose", "Spices", Unit.KG, 210, -0.05, "Deshi garlic."),
    ("Ginger", "Local / Loose", "Spices", Unit.KG, 220, 0.03, "Imported ginger."),
    ("Green Chilli", "Local / Loose", "Vegetables", Unit.KG, 110, -0.20, ""),
    ("Tomato", "Local / Loose", "Vegetables", Unit.KG, 85, -0.25, "Winter tomato."),
    ("Brinjal", "Local / Loose", "Vegetables", Unit.KG, 70, -0.10, ""),
    ("Farm Egg (Brown)", "Local / Loose", "Eggs, Fish & Meat", Unit.DOZEN, 145, 0.04, "Brown layer eggs."),
    ("Broiler Chicken", "Local / Loose", "Eggs, Fish & Meat", Unit.KG, 190, 0.05, "Live weight."),
    ("Beef", "Local / Loose", "Eggs, Fish & Meat", Unit.KG, 750, 0.00, "With bone."),
    ("Rui Fish", "Local / Loose", "Eggs, Fish & Meat", Unit.KG, 360, 0.02, "1-2 kg size."),
    ("Pangas Fish", "Local / Loose", "Eggs, Fish & Meat", Unit.KG, 200, 0.01, "Farmed pangas."),
    ("Sugar", "Local / Loose", "Sugar & Salt", Unit.KG, 125, -0.03, "Loose white sugar."),
    ("Iodized Salt", "ACI Pure", "Sugar & Salt", Unit.KG, 42, 0.00, "1 kg packet."),
    ("Liquid Milk", "Milk Vita", "Dairy", Unit.LITRE, 90, 0.00, "Pasteurised, 1 litre."),
    ("Banana (Sagor)", "Local / Loose", "Fruits", Unit.DOZEN, 110, 0.05, ""),
]

COMMENTS_OK = [
    "Same price at the shop near the gate this morning.",
    "I bought it here yesterday for this price.",
    "Matches what I saw. Some shops ask a little more.",
    "Price is correct, but only a few shops had good quality stock.",
]
COMMENTS_BAD = [
    "This looks far too high. Most shops were much cheaper.",
    "I think this is a typo. Nobody is selling at this price.",
    "Not what I saw at this market today.",
]

DAYS = 45


def round_price(p):
    if p >= 300:
        return Decimal(int(round(p / 10.0)) * 10)
    if p >= 100:
        return Decimal(int(round(p / 5.0)) * 5)
    return Decimal(int(round(p)))


def slugify_name(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _font(size):
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)  # Pillow 10.1+
    except TypeError:
        return ImageFont.load_default()


def evidence_photo(base, price, unit, seed):
    """The product photo, slightly re-framed, with a hand-written style price tag for this report."""
    from PIL import Image, ImageDraw, ImageEnhance

    rnd = random.Random(seed)
    w, h = base.size
    zoom = rnd.uniform(0.80, 0.95)
    cw, ch = int(w * zoom), int(h * zoom)
    x0, y0 = rnd.randint(0, w - cw), rnd.randint(0, h - ch)
    img = base.crop((x0, y0, x0 + cw, y0 + ch)).resize((480, 360), Image.LANCZOS)
    img = ImageEnhance.Brightness(img).enhance(rnd.uniform(0.88, 1.08))

    tag = Image.new("RGBA", (170, 104), (0, 0, 0, 0))
    d = ImageDraw.Draw(tag)
    d.rounded_rectangle([2, 2, 167, 101], 10, fill=(255, 253, 240, 255), outline=(60, 60, 60, 255), width=3)
    d.ellipse([12, 12, 24, 24], outline=(90, 90, 90, 255), width=3)  # string hole
    d.text((88, 48), f"Tk {price:.0f}", font=_font(38), fill=(170, 20, 30, 255), anchor="mm")
    d.text((88, 82), unit, font=_font(17), fill=(60, 60, 60, 255), anchor="mm")
    tag = tag.rotate(rnd.uniform(-12, 12), expand=True, resample=Image.BICUBIC)
    shadow = Image.new("RGBA", tag.size, (0, 0, 0, 70))
    shadow.putalpha(tag.getchannel("A").point(lambda a: int(a * 0.3)))
    tx, ty = rnd.randint(270, 300), rnd.randint(200, 240)
    img = img.convert("RGBA")
    img.alpha_composite(shadow, (tx + 5, ty + 6))
    img.alpha_composite(tag, (tx, ty))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=72, optimize=True)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Create demo accounts, markets, products and sample price data."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing sample data first.")

    def handle(self, *args, **opts):
        if opts["reset"]:
            self.reset()
        elif Product.objects.exists() or Market.objects.exists():
            self.stdout.write(self.style.WARNING("Sample data already exists. Run with --reset to recreate it."))
            return
        random.seed(2026)
        with transaction.atomic():
            users = self.create_users()
            markets = self.create_markets()
            products = self.create_products()
            self.create_reports(users, markets, products)
        self.stdout.write(self.style.SUCCESS("Sample data created."))
        self.stdout.write("Log in with:  admin@lmpr.local / Admin@12345   staff@lmpr.local / Staff@12345   user@lmpr.local / User@12345")

    # ------------------------------------------------------------------
    def reset(self):
        for e in PriceEvidence.objects.all():
            e.delete()
        for p in Product.objects.exclude(image=""):
            p.image.delete(save=False)
        Complaint.objects.all().delete()
        Verification.objects.all().delete()
        Comment.objects.all().delete()
        Notification.objects.all().delete()
        ReportSummary.objects.all().delete()
        ActivityLog.objects.all().delete()
        PriceReport.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()
        Market.objects.all().delete()
        Area.objects.all().delete()
        User.objects.filter(email__endswith=DEMO_DOMAIN).delete()
        self.stdout.write("Existing sample data deleted.")

    def create_users(self):
        users = {}
        for email, pw, name, phone, role, status in ACCOUNTS:
            u = User.objects.filter(email=email).first()
            if u is None:
                if role == Role.ADMIN:
                    u = User.objects.create_superuser(email=email, password=pw, full_name=name, phone=phone)
                else:
                    u = User.objects.create_user(email=email, password=pw, full_name=name, phone=phone, role=role)
            u.account_status = status
            u.created_at = timezone.now() - timedelta(days=random.randint(50, 120))
            u.save()
            users[email] = u
        return users

    def create_markets(self):
        out = []
        for name, addr, area, city, phone, lat, lng, factor in MARKETS:
            a, _ = Area.objects.get_or_create(name=area, defaults={"city": city})
            m = Market.objects.create(name=name, address=addr, area=a, city=city, contact_number=phone,
                                      latitude=Decimal(str(lat)), longitude=Decimal(str(lng)))
            m.factor = factor
            out.append(m)
        wari, _ = Area.objects.get_or_create(name="Wari", defaults={"city": "Dhaka"})
        Market.objects.create(name="Kaptan Bazar (closed for renovation)", address="Kaptan Bazar, Wari", area=wari, city="Dhaka",
                              is_active=False, latitude=Decimal("23.718600"), longitude=Decimal("90.416900"))
        Area.objects.get_or_create(name="Uttara", defaults={"city": "Dhaka"})  # an area with no market yet
        return out

    def create_products(self):
        cats = {name: Category.objects.get_or_create(name=name, defaults={"icon": icon})[0] for name, icon in CATEGORIES}
        out = []
        for name, brand, cat, unit, base, trend, desc in PRODUCTS:
            p = Product(name=name, brand=brand, category=cats[cat], unit=unit, description=desc)
            self.attach_photo(p)
            p.save()
            p.base, p.trend = base, trend
            out.append(p)
        k = Product(name="Kerosene", brand="Local / Loose", category=cats["Other"], unit=Unit.LITRE,
                    description="No longer tracked.", is_active=False)
        self.attach_photo(k)
        k.save()
        return out

    def attach_photo(self, product):
        path = PHOTO_DIR / f"{slugify_name(product.name)}.jpg"
        if path.exists():
            product.image.save(path.name, ContentFile(path.read_bytes()), save=False)

    def create_reports(self, users, markets, products):
        today = timezone.localdate()
        staff = [users["staff@lmpr.local"], users["staff2@lmpr.local"]]
        admin = users["admin@lmpr.local"]
        community = [u for e, u in users.items() if u.role == Role.USER and u.account_status == AccountStatus.ACTIVE]
        voters_pool = community + staff
        S = PriceReport.Status
        reports, outliers = [], []
        tz = timezone.get_current_timezone()

        for day in range(DAYS, -1, -1):
            date = today - timedelta(days=day)
            progress = (DAYS - day) / DAYS
            for p in products:
                n_reports = random.choice([0, 1, 1, 2]) if day > 3 else random.choice([0, 1])
                for m in random.sample(markets, n_reports):
                    price = p.base * (1 + p.trend * progress) * m.factor * random.uniform(0.96, 1.04)
                    is_outlier = day > 1 and random.random() < 0.012
                    if is_outlier:
                        price *= random.choice([1.9, 2.3, 0.45])
                    by_staff = random.random() < 0.3 and not is_outlier
                    submitter = random.choice(staff) if by_staff else random.choice(community)
                    when = timezone.make_aware(datetime.combine(date, time(random.randint(7, 20), random.randint(0, 59))), tz)
                    if day <= 2 and not by_staff:
                        status = S.PENDING
                    elif by_staff:
                        status = S.ACTIVE
                    elif is_outlier:
                        status = S.ACTIVE if random.random() < 0.7 else S.PENDING
                    else:
                        status = random.choices([S.ACTIVE, S.BLOCKED, S.PENDING], [92, 5, 3])[0]
                    r = PriceReport.objects.create(
                        submitted_by=submitter, product=p, market=m, price=round_price(price),
                        description=random.choice([
                            f"Checked at a shop near the main entrance of {m.name}.",
                            "Price written on the shop's board.",
                            "Asked two shops, both said the same price.",
                            "Bought it myself this morning.",
                            "Price in the middle row of the market.",
                        ]) if not by_staff else "Collected by staff at the market.",
                        report_date=date, submitted_at=when, status=status,
                        source=PriceReport.Source.STAFF if by_staff else PriceReport.Source.USER,
                    )
                    if status != S.PENDING:
                        reviewer = submitter if by_staff else random.choice(staff)
                        r.reviewed_by = reviewer
                        r.reviewed_at = when + timedelta(hours=random.randint(1, 20))
                        if status == S.BLOCKED:
                            r.review_note = random.choice(["Price doesn't match the photo of the price tag.",
                                                           "Much higher than every other report that day.",
                                                           "Wrong market selected."])
                        r.save()
                    reports.append(r)
                    if is_outlier:
                        outliers.append(r)
                    self.add_evidence(r)

        # Votes and comments: people can only vote on approved reports
        for r in reports:
            if r.source == PriceReport.Source.STAFF or r.status != S.ACTIVE:
                continue
            if r in outliers:
                n, p_ok = random.randint(2, 4), 0.15
            else:
                if random.random() > 0.45:
                    continue
                n, p_ok = random.randint(1, 3), 0.9
            voters = [v for v in random.sample(voters_pool, min(n + 1, len(voters_pool))) if v.pk != r.submitted_by_id][:n]
            for v in voters:
                ok = random.random() < p_ok
                Verification.objects.create(report=r, user=v, decision="ACCURATE" if ok else "INACCURATE",
                                            verified_at=r.submitted_at + timedelta(hours=random.randint(1, 30)),
                                            comment=random.choice(COMMENTS_OK if ok else COMMENTS_BAD) if random.random() < 0.3 else "")
                if random.random() < 0.25:
                    Comment.objects.create(report=r, user=v, content=random.choice(COMMENTS_OK if ok else COMMENTS_BAD),
                                           created_at=r.submitted_at + timedelta(hours=random.randint(1, 40)))

        # Complaints on outliers: some open, some handled
        for i, r in enumerate(outliers[:8]):
            complainer = next(u for u in community if u.pk != r.submitted_by_id)
            c = Complaint(report=r, user=complainer,
                          reason="Price is too high" if r.price > r.product.price_reports.approved().first().price else "Price is too low",
                          details=f"The price of {r.product.name} at {r.market.name} looks wrong. Other shops were selling at a normal price that day.")
            c.created_at = r.submitted_at + timedelta(hours=6)
            if i < 4:
                c.submit()  # OPEN: notifies the admins
                if i == 3:
                    c.update_status(ComplaintStatus.UNDER_REVIEW, by=admin)
            elif i < 6:
                c.save()
                admin.as_admin().resolve_complaint(c, "Thanks. The price was clearly wrong, so the report was blocked.")
            else:
                c.save()
                admin.as_admin().dismiss_complaint(c, "We checked the photo and the price was correct on that day.")

        # Notifications for reviewed community reports (recent ones)
        recent_reviewed = PriceReport.objects.filter(source=PriceReport.Source.USER, status__in=[S.ACTIVE, S.BLOCKED],
                                                     report_date__gte=today - timedelta(days=6))
        for r in recent_reviewed:
            if r.status == S.ACTIVE:
                msg, t = f"Your price report for {r.product.name} at {r.market.name} was approved.", NotificationType.REPORT_APPROVED
            else:
                msg, t = f"Your price report for {r.product.name} at {r.market.name} was rejected: {r.review_note}", NotificationType.REPORT_REJECTED
            n = Notification.send(r.submitted_by, msg, t, link=r.get_absolute_url())
            n.created_at = r.reviewed_at or r.submitted_at
            n.is_read = random.random() < 0.5
            n.save()

        # Activity log
        for r in PriceReport.objects.order_by("-submitted_at")[:25]:
            ActivityLog.objects.create(actor=r.submitted_by, action="report_submitted", created_at=r.submitted_at,
                                       description=f"{r.submitted_by.full_name} reported {r.product.name} at ৳{r.price} in {r.market.name}.")
        self.stdout.write(f"  {len(reports)} price reports, {Verification.objects.count()} votes, "
                          f"{Comment.objects.count()} comments, {Complaint.objects.count()} complaints, "
                          f"{PriceEvidence.objects.count()} evidence photos.")

    def add_evidence(self, report):
        from PIL import Image

        if not report.product.image:
            return
        cache = self.__dict__.setdefault("_photo_cache", {})
        base = cache.get(report.product_id)
        if base is None:
            with Image.open(report.product.image.path) as im:
                base = cache[report.product_id] = im.convert("RGB")
        data = evidence_photo(base, report.price, report.product.unit, report.pk)
        ev = PriceEvidence(report=report, file_type="JPEG", caption="Product and price tag")
        ev.file.save(f"tag-{report.pk}.jpg", ContentFile(data), save=False)
        ev.uploaded_at = report.submitted_at
        ev.save()
