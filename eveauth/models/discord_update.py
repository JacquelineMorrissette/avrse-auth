from django.db import models

class DiscordUpdate(models.Model):
    ACTION_CHOICES = [
        ('update_roles', 'Update Roles'),
        ('kick_member', 'Kick Member'),
        ('set_name', 'Set Name'),
    ]

    user_id = models.BigIntegerField()
    action = models.CharField(max_length=32, choices=ACTION_CHOICES)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at']