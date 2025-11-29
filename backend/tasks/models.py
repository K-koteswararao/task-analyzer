from django.db import models

# Create your models here.

from django.db import models

class Task(models.Model):
    remote_id = models.CharField(max_length=200, blank=True, null=True)
    title = models.CharField(max_length=500)
    due_date = models.DateTimeField(blank=True, null=True)
    estimated_hours = models.FloatField(blank=True, null=True)
    importance = models.FloatField(default=5.0)
    dependencies = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

