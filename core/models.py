from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, email, password, **extra):
        return self.create_user(email, password, role="admin", is_staff=True, is_superuser=True, **extra)

class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=80)
    role = models.CharField(max_length=5, default="fan")
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]
    objects = UserManager()

class Match(models.Model):
    id = models.CharField(primary_key=True, max_length=40)
    title = models.CharField(max_length=120)

class Ball(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE)
    seq = models.PositiveIntegerField()
    cycle = models.PositiveIntegerField(default=1)
    innings = models.PositiveSmallIntegerField()
    over = models.PositiveSmallIntegerField()
    runs = models.PositiveSmallIntegerField(default=0)
    extra = models.CharField(max_length=10, blank=True)  # wide / noball / bye
    wicket = models.BooleanField(default=False)
    batter = models.CharField(max_length=60)
    bowler = models.CharField(max_length=60)
    commentary = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["seq"]
        constraints = [models.UniqueConstraint(fields=["match", "seq"], name="uniq_match_seq")]

class Prediction(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    cycle = models.PositiveIntegerField()
    innings = models.PositiveSmallIntegerField()
    over = models.PositiveSmallIntegerField()
    bucket = models.CharField(max_length=4)
    points = models.PositiveSmallIntegerField(null=True)  # null until scored

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["match", "user", "cycle", "innings", "over"], name="uniq_prediction")]

class ChatMessage(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.CharField(max_length=300)
    visible = models.BooleanField(default=False)  # True once moderation passes
    created = models.DateTimeField(auto_now_add=True)