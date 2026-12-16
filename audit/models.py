import uuid
from django.db import models, transaction
from django.db.models.functions import Lower
from django.utils import timezone
from django.contrib.auth.models import User
class Customer(models.Model):
    name=models.CharField(max_length=160)
    members=models.ManyToManyField(User,related_name='customers')
    def __str__(self): return self.name
class Project(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    name=models.CharField(max_length=160)
    youtube_channel_url=models.TextField(blank=True)
    created=models.DateTimeField(auto_now_add=True)
class Source(models.Model):
    project=models.ForeignKey(Project,on_delete=models.CASCADE,related_name='sources')
    title=models.CharField(max_length=200)
    original_url=models.TextField(blank=True)
    content=models.TextField()
    codes=models.TextField(blank=True)
    youtube_video_id=models.CharField(max_length=11,blank=True)
    api_expires_at=models.DateTimeField(null=True,blank=True,db_index=True)
    created=models.DateTimeField(auto_now_add=True)
class Link(models.Model):
    source=models.ForeignKey(Source,on_delete=models.CASCADE,related_name='links')
    url=models.TextField()
    affiliate_parameters=models.TextField(blank=True)
    manual_status=models.CharField(max_length=32,default='unreviewed')
    notes=models.TextField(blank=True)
    replacement=models.TextField(blank=True)
    reviewed_by=models.CharField(max_length=150,blank=True)
    reviewed_at=models.DateTimeField(null=True)
class Scan(models.Model):
    project=models.ForeignKey(Project,on_delete=models.CASCADE,related_name='scans')
    created=models.DateTimeField(auto_now_add=True)
    finished=models.DateTimeField(null=True)
    state=models.CharField(max_length=24,default='queued')
    purpose=models.CharField(max_length=24,default='audit')
    error=models.TextField(blank=True)
    baseline=models.ForeignKey('self',on_delete=models.SET_NULL,null=True,blank=True)
    corrections_approved=models.BooleanField(default=False)
    targets=models.JSONField(default=dict)
    use_replacements=models.BooleanField(default=False)
    progress=models.PositiveIntegerField(default=0)
    total=models.PositiveIntegerField(default=0)
class Result(models.Model):
    scan=models.ForeignKey(Scan,on_delete=models.CASCADE,related_name='results')
    link=models.ForeignKey(Link,on_delete=models.CASCADE)
    checked_at=models.DateTimeField(auto_now_add=True)
    category=models.CharField(max_length=40)
    status=models.IntegerField(null=True)
    final_url=models.TextField(blank=True)
    chain=models.JSONField(default=list)
    content_evidence=models.JSONField(default=dict)
    reason=models.TextField(blank=True)
    tested_url=models.TextField(blank=True)
    previous_category=models.CharField(max_length=40,blank=True)
    previous_status=models.IntegerField(null=True)
    manual_status=models.CharField(max_length=32,default='unreviewed')
    notes=models.TextField(blank=True)
    replacement=models.TextField(blank=True)
    reviewed_by=models.CharField(max_length=150,blank=True)
    reviewed_at=models.DateTimeField(null=True)
class LoginAttempt(models.Model):
    key=models.CharField(max_length=64,unique=True)
    failures=models.PositiveIntegerField(default=0)
    updated=models.DateTimeField(auto_now=True)

class AccountInvitation(models.Model):
    """Email invitation for new account creation."""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('expired', 'Expired'),
        ('revoked', 'Revoked'),
    )

    customer = models.ForeignKey('Customer', on_delete=models.CASCADE, related_name='invitations')
    email = models.EmailField(max_length=254)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='pending')
    invited_by = models.CharField(max_length=150, blank=True)  # Admin username
    invited_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    token = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        ordering = ['-invited_at']
        constraints = [models.UniqueConstraint(fields=['customer', 'email'], name='unique_customer_email')]

    def __str__(self):
        return f"Invitation to {self.email} for {self.customer.name}"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    def accept_invitation(self, user):
        """Claim once and attach a newly validated, unsaved creator account.

        Callers must validate username/password through UserCreationForm first.
        Never attach a pre-existing account, reuse a username derived from email,
        or promote an invited creator to staff.
        """
        if user.pk is not None or user.is_staff or user.is_superuser:
            raise ValueError("Invitation requires a new, unprivileged account.")
        if user.email.casefold() != self.email.casefold():
            raise ValueError("Invitation email does not match.")
        with transaction.atomic():
            if User.objects.filter(email__iexact=self.email).exists():
                raise ValueError("An account with this email already exists.")
            updated = AccountInvitation.objects.filter(
                pk=self.pk, status='pending', expires_at__gt=timezone.now()
            ).update(status='accepted', accepted_at=timezone.now())
            if updated != 1:
                raise ValueError("Invitation is expired, revoked, or already accepted.")
            user.save()
            self.customer.members.add(user)
        self.status = 'accepted'
        return user

class AccountResetToken(models.Model):
    """Password reset token for account recovery."""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
    )

    email = models.EmailField(max_length=254)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='pending')
    token = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Reset token for {self.email}"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at


class AdminActionLog(models.Model):
    """Audit trail for administrative actions."""
    ACTION_TYPES = (
        ('user_created', 'User Created'),
        ('user_disabled', 'User Disabled'),
        ('membership_added', 'Membership Added'),
        ('membership_removed', 'Membership Removed'),
        ('invitation_sent', 'Invitation Sent'),
        ('password_reset_requested', 'Password Reset Requested'),
        ('role_changed', 'Role Changed'),
        ('data_exported', 'Data Exported'),
        ('settings_changed', 'Settings Changed'),
    )

    action_type = models.CharField(max_length=32, choices=ACTION_TYPES)
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='admin_actions')
    target_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='target_admin_actions')
    target_customer = models.ForeignKey('Customer', on_delete=models.SET_NULL, null=True, blank=True)
    details = models.TextField()
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    user_agent = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['action_type', 'created_at'])]

    def __str__(self):
        return f"{self.action_type} by {self.performed_by.username}"


class UserMFA(models.Model):
    """Multi-Factor Authentication settings for users."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='mfa')
    enabled = models.BooleanField(default=False)
    secret_key = models.CharField(max_length=128, blank=True)  # TOTP secret
    backup_codes = models.JSONField(blank=True, default=list)  # One-time use backup codes
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"MFA for {self.user.username}"


class AccountStatus(models.Model):
    """Track account status and disable reasons."""
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('disabled', 'Disabled - pending review'),
        ('suspended', 'Suspended - policy violation'),
        ('locked', 'Locked - too many failed attempts'),
    )

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='account_status')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='active')
    disabled_reason = models.TextField(blank=True)
    locked_until = models.DateTimeField(null=True, blank=True)
    flagged_by_admin = models.BooleanField(default=False)
    flagged_at = models.DateTimeField(null=True, blank=True)
    flagged_by = models.CharField(max_length=150, blank=True)  # Admin username

    class Meta:
        ordering = ['-flagged_at']

    def __str__(self):
        return f"{self.user.username} - {self.get_status_display()}"


class CustomerMembership(models.Model):
    """Track customer membership changes for audit."""
    customer = models.ForeignKey('Customer', on_delete=models.CASCADE, related_name='membership_history')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=32, choices=(
        ('added', 'Added'),
        ('removed', 'Removed'),
    ))
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='membership_changes')
    details = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} {'added' if self.action == 'added' else 'removed'} from {self.customer.name}"



class DiscountCode(models.Model):
    STATUS_CHOICES=(('unverified','Unverified'),('verified','Working — manually verified'),('expired','Expired or invalid — manually verified'),('needs_owner','Owner decision needed'))
    project=models.ForeignKey(Project,on_delete=models.CASCADE,related_name='discount_codes')
    code=models.CharField(max_length=80)
    merchant_url=models.TextField(blank=True)
    status=models.CharField(max_length=24,choices=STATUS_CHOICES,default='unverified')
    evidence=models.TextField(blank=True)
    reviewed_by=models.CharField(max_length=150,blank=True)
    reviewed_at=models.DateTimeField(null=True,blank=True)
    sources=models.ManyToManyField(Source,related_name='discount_codes',blank=True)
    created=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(Lower('code'),'project',name='unique_project_discount_code')]
    def __str__(self): return self.code

class YouTubePreview(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    project=models.ForeignKey(Project,on_delete=models.CASCADE)
    user=models.ForeignKey(User,on_delete=models.CASCADE)
    payload=models.JSONField(default=dict)
    expires_at=models.DateTimeField(db_index=True)

class SiteBranding(models.Model):
    """Single-installation customer branding. Never store executable CSS/HTML."""
    product_name = models.CharField(max_length=80, default="Creator Link Audit")
    organization_name = models.CharField(max_length=100, default="Your organization")
    tagline = models.CharField(max_length=140, blank=True)
    brand_mark = models.CharField(max_length=4, default="◈")
    primary_color = models.CharField(max_length=7, default="#155e50")
    header_color = models.CharField(max_length=7, default="#123d36")
    footer_text = models.CharField(max_length=200, blank=True)
    logo_png = models.BinaryField(blank=True, default=bytes)

    def save(self, *args, **kwargs):
        self.pk = 1
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.product_name

class CustomerBranding(models.Model):
    """Opt-in customer report branding; never selected from untrusted query parameters."""
    customer = models.OneToOneField(Customer, on_delete=models.CASCADE, related_name="report_branding")
    product_name = models.CharField(max_length=80)
    organization_name = models.CharField(max_length=100)
    tagline = models.CharField(max_length=140, blank=True)
    brand_mark = models.CharField(max_length=4, default="◈")
    primary_color = models.CharField(max_length=7, default="#155e50")
    header_color = models.CharField(max_length=7, default="#123d36")
    footer_text = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"Report brand for {self.customer.name}"
