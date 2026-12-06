"""
Accounts: User, Staff and Admin (class diagram).

Staff and Admin are generalized from User. They are stored in the same table
(one login system, as in the Log In sequence diagram) and told apart by the
`role` field. `Staff` and `Admin` are proxy models that add the operations
the class diagram gives each role.
"""
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models, transaction
from django.utils import timezone


class AccountStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    BLOCKED = "BLOCKED", "Blocked"
    INACTIVE = "INACTIVE", "Inactive"


class Role(models.TextChoices):
    USER = "USER", "User"
    STAFF = "STAFF", "Staff"
    ADMIN = "ADMIN", "Admin"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("role", Role.USER)
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["role"] = Role.ADMIN
        extra["is_staff"] = True
        extra["is_superuser"] = True
        extra.setdefault("full_name", "System Administrator")
        return self._create_user(email, password, **extra)


class RoleManager(UserManager):
    def __init__(self, role):
        super().__init__()
        self.role = role

    def get_queryset(self):
        return super().get_queryset().filter(role=self.role)


class User(AbstractUser):
    """Class diagram: User (userId, fullName, email, passwordHash, phone, createdAt, accountStatus)."""

    username = None
    first_name = None
    last_name = None

    full_name = models.CharField(max_length=120)
    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)
    account_status = models.CharField(max_length=10, choices=AccountStatus.choices, default=AccountStatus.ACTIVE)
    created_at = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} <{self.email}>"

    # ---- role helpers ---------------------------------------------------
    @property
    def user_id(self):
        return self.pk

    @property
    def is_admin_role(self):
        return self.role == Role.ADMIN

    @property
    def is_staff_role(self):
        """Staff pages are open to Staff and to Admin (Admin has every privilege)."""
        return self.role in (Role.STAFF, Role.ADMIN)

    @property
    def is_account_active(self):
        return self.account_status == AccountStatus.ACTIVE

    @property
    def initials(self):
        parts = [p for p in self.full_name.split() if p]
        return ("".join(p[0] for p in parts[:2]) or self.email[0]).upper()

    def _as(self, cls):
        import copy

        obj = copy.copy(self)
        obj.__class__ = cls
        return obj

    def as_staff(self):
        """This user seen as a Staff object (Admins get the Admin object, which extends Staff)."""
        if self.role == Role.ADMIN:
            return self._as(Admin)
        if self.role == Role.STAFF:
            return self._as(Staff)
        return None

    def as_admin(self):
        return self._as(Admin) if self.role == Role.ADMIN else None

    # ---- class diagram operations ---------------------------------------
    @classmethod
    def register(cls, full_name, email, password, phone=""):
        return cls.objects.create_user(email=email, password=password, full_name=full_name, phone=phone)

    def update_profile(self, full_name, phone):
        self.full_name = full_name
        self.phone = phone
        self.save(update_fields=["full_name", "phone"])
        return True

    @staticmethod
    def search_products(keyword):
        from products.models import Product

        return Product.search(keyword)

    def submit_price_report(self, product, market, price, description, report_date=None, evidence_files=()):
        """Upload Information sequence: submit() -> addEvidence() -> storeData()."""
        from price_reports.models import PriceEvidence, PriceReport

        with transaction.atomic():
            report = PriceReport(
                submitted_by=self,
                product=product,
                market=market,
                price=price,
                description=description,
                report_date=report_date or timezone.localdate(),
            )
            report.submit()
            for f in evidence_files:
                evidence = PriceEvidence(report=report)
                evidence.upload(f)
                report.add_evidence(evidence)
        return report

    def add_comment(self, report, content):
        from verification.models import Comment

        return Comment.objects.create(report=report, user=self, content=content)

    def verify_price_report(self, report, decision, comment=""):
        from verification.models import Verification

        vote = Verification(report=report, user=self, decision=decision, comment=comment)
        vote.save_vote()
        return vote

    def report_incorrect_price(self, report, reason, details):
        from complaints.models import Complaint

        complaint = Complaint(report=report, user=self, reason=reason, details=details)
        complaint.submit()
        return complaint

    @staticmethod
    def view_price_history(product):
        return product.get_price_history()

    @staticmethod
    def compare_prices(product, area=""):
        from price_reports.models import PriceReport

        qs = PriceReport.objects.approved().filter(product=product).select_related("market")
        if area:
            qs = qs.filter(market__area__name__iexact=area)
        return qs


class Staff(User):
    """Class diagram: Staff (generalized from User)."""

    objects = RoleManager(Role.STAFF)

    class Meta:
        proxy = True
        verbose_name = "staff member"

    def review_price_report(self, report):
        return report.status == report.Status.PENDING

    @staticmethod
    def check_evidence(report):
        return list(report.evidence.all())

    def approve_price_report(self, report):
        from notifications.models import Notification, NotificationType

        report.change_status(report.Status.ACTIVE, by=self)
        Notification.send(
            report.submitted_by,
            f"Your price report for {report.product.name} at {report.market.name} was approved.",
            NotificationType.REPORT_APPROVED,
            link=report.get_absolute_url(),
        )
        return True

    def reject_price_report(self, report, reason):
        from notifications.models import Notification, NotificationType

        report.change_status(report.Status.BLOCKED, by=self, note=reason)
        Notification.send(
            report.submitted_by,
            f"Your price report for {report.product.name} at {report.market.name} was rejected: {reason}",
            NotificationType.REPORT_REJECTED,
            link=report.get_absolute_url(),
        )
        return True

    def collect_market_data(self, product, market, price, report_date=None, description=""):
        """Collect Data sequence: staff-collected prices are stored as approved (ACTIVE)."""
        from price_reports.models import PriceReport

        report = PriceReport(
            submitted_by=self,
            product=product,
            market=market,
            price=price,
            description=description or "Collected by staff at the market.",
            report_date=report_date or timezone.localdate(),
            source=PriceReport.Source.STAFF,
        )
        report.submit()
        report.change_status(PriceReport.Status.ACTIVE, by=self)
        return report


class Admin(Staff):
    """Class diagram: Admin (generalized from User). Inherits the Staff abilities as well."""

    objects = RoleManager(Role.ADMIN)

    class Meta:
        proxy = True
        verbose_name = "administrator"

    # Markets
    @staticmethod
    def add_market(**fields):
        from markets.models import Market

        return Market.objects.create(**fields)

    @staticmethod
    def update_market(market, **fields):
        return market.update_details(**fields)

    @staticmethod
    def deactivate_market(market):
        market.is_active = False
        market.save(update_fields=["is_active"])
        return True

    @staticmethod
    def add_area(name, city="Dhaka"):
        from markets.models import Area

        area = Area(name=name, city=city)
        area.full_clean()
        area.save()
        return area

    # Products
    @staticmethod
    def add_category(name, icon="fa-basket-shopping"):
        from products.models import Category

        category = Category(name=name, icon=icon)
        category.full_clean()
        category.save()
        return category

    @staticmethod
    def add_product(name, brand, category, unit, description="", image=None):
        from products.models import Product

        product = Product(name=name, brand=brand, category=category, unit=unit, description=description)
        if image:
            product.image = image
        product.full_clean()
        product.save()
        return product

    @staticmethod
    def update_product(product, **fields):
        return product.update_details(**fields)

    # Price reports
    def remove_incorrect_report(self, report):
        """Remove Incorrect Info sequence: changeStatus(INACTIVE), complaints RESOLVED, notify."""
        from complaints.models import Complaint
        from notifications.models import Notification, NotificationType

        with transaction.atomic():
            report.change_status(report.Status.INACTIVE, by=self, note="Removed by admin as incorrect.")
            open_complaints = report.complaints.filter(status__in=Complaint.OPEN_STATES)
            for c in open_complaints:
                c.resolve("The reported price was found to be incorrect and has been removed.", by=self)
                Notification.send(
                    c.user,
                    f"Thanks for your complaint. The incorrect price for {report.product.name} was removed.",
                    NotificationType.COMPLAINT_RESOLVED,
                    link=c.get_absolute_url(),
                )
            Notification.send(
                report.submitted_by,
                f"Your price report for {report.product.name} at {report.market.name} was removed as incorrect.",
                NotificationType.REPORT_REMOVED,
                link=report.get_absolute_url(),
            )
        return True

    def delete_price_report(self, report):
        """Permanently delete a price report with its photos, votes, comments and complaints."""
        from notifications.models import Notification, NotificationType

        label = f"#{report.pk} ({report.product.name} at {report.market.name}, ৳{report.price})"
        owner = report.submitted_by
        with transaction.atomic():
            for ev in list(report.evidence.all()):
                ev.delete()  # also removes the photo file
            report.delete()
            if owner.pk != self.pk:
                Notification.send(owner, f"Your price report {label} was deleted by an administrator.",
                                  NotificationType.REPORT_REMOVED)
        return label

    def keep_report(self, report):
        """Remove Incorrect Info, [report is correct] branch: complaints DISMISSED."""
        from complaints.models import Complaint
        from notifications.models import Notification, NotificationType

        for c in report.complaints.filter(status__in=Complaint.OPEN_STATES):
            c.dismiss("After review the reported price was found to be correct.", by=self)
            Notification.send(
                c.user,
                f"Your complaint about {report.product.name} was reviewed; the price was found correct.",
                NotificationType.COMPLAINT_DISMISSED,
                link=c.get_absolute_url(),
            )
        return True

    # Users
    @staticmethod
    def manage_user(user, status=None, role=None):
        fields = []
        if status:
            user.account_status = status
            fields.append("account_status")
        if role:
            user.role = role
            user.is_staff = role == Role.ADMIN
            fields += ["role", "is_staff"]
        if fields:
            user.save(update_fields=fields)
        return True

    # Complaints
    def resolve_complaint(self, complaint, resolution):
        """Manage Issue, [complaint is valid]: resolve, block the report, notify."""
        from notifications.models import Notification, NotificationType

        with transaction.atomic():
            complaint.resolve(resolution, by=self)
            report = complaint.report
            if report.status != report.Status.BLOCKED:
                report.change_status(report.Status.BLOCKED, by=self, note=f"Blocked after complaint #{complaint.pk}.")
            Notification.send(
                complaint.user,
                f"Your complaint #{complaint.pk} was resolved: {resolution}",
                NotificationType.COMPLAINT_RESOLVED,
                link=complaint.get_absolute_url(),
            )
            Notification.send(
                report.submitted_by,
                f"Your price report for {report.product.name} was blocked after a complaint was upheld.",
                NotificationType.REPORT_REJECTED,
                link=report.get_absolute_url(),
            )
        return True

    def dismiss_complaint(self, complaint, resolution):
        """Manage Issue, [complaint is not valid]: dismiss and keep the report unchanged."""
        from notifications.models import Notification, NotificationType

        complaint.dismiss(resolution, by=self)
        Notification.send(
            complaint.user,
            f"Your complaint #{complaint.pk} was dismissed: {resolution}",
            NotificationType.COMPLAINT_DISMISSED,
            link=complaint.get_absolute_url(),
        )
        return True

    # Reports
    def generate_report(self, start_date, end_date):
        from dashboard.models import ReportSummary

        return ReportSummary.build(start_date, end_date, generated_by=self)
