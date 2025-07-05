from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from django.utils.timezone import now

from sde.models import System, Type, Station

from eveauth.esi import ESI
from .corporation import Corporation
from .alliance import Alliance


class Character(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=64)
    last_updated = models.DateTimeField(auto_now=True)

    # Extra details, these are default null
    token = models.OneToOneField('social_django.UserSocialAuth', null=True, default=None, on_delete=models.SET_NULL)
    owner = models.ForeignKey(User, null=True, default=None, related_name="characters", on_delete=models.SET_NULL)
    corp = models.ForeignKey(Corporation, null=True, default=None, related_name="characters", on_delete=models.SET_NULL)
    alliance = models.ForeignKey(Alliance, null=True, default=None, related_name="characters", on_delete=models.SET_NULL)

    wallet = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    system = models.ForeignKey(System, null=True, default=None, on_delete=models.SET_NULL)
    ship = models.ForeignKey(Type, null=True, default=None, on_delete=models.SET_NULL)
    home = models.ForeignKey(Station, null=True, default=None, related_name="characters", on_delete=models.SET_NULL)

    fatigue_expire_date = models.DateTimeField(null=True, default=None)
    last_jump_date = models.DateTimeField(null=True, default=None)
    clone_jump_ready = models.DateTimeField(null=True, default=None)

    last_login = models.DateTimeField(null=True, default=None)
    last_logoff = models.DateTimeField(null=True, default=None)

    visible_to = models.IntegerField(null=True, default=None)
    visible_until = models.DateTimeField(null=True, default=None)

    class Meta:
        ordering = ["name"]


    def __str__(self):
        return self.name


    def are_scopes_updated(self):
        if self.token != None:
            for scope in settings.SOCIAL_AUTH_CHARACTER_AUTH_SCOPE:
                if scope not in self.token.extra_data['scopes']:
                    return False
            return True

    def missing_scopes(self):
        missing = []
        if self.token != None:
            for scope in settings.SOCIAL_AUTH_CHARACTER_AUTH_SCOPE:
                if scope not in self.token.extra_data['scopes']:
                    missing.append(scope)
        return missing


    def fatigue(self):
        if self.fatigue_expire_date != None:
            return self.fatigue_expire_date - timezone.now()

    def has_fatigue(self):
        if self.fatigue_expire_date == None:
            return False
        fatigue = self.fatigue_expire_date - timezone.now()
        return fatigue.total_seconds() > 0

    def fatigue_text(self, nf=False):
        if self.has_fatigue():
            delta = self.fatigue()
            out = "%.2i:%.2i:%.2i" % (
                (delta.seconds / 60 / 60) % 24,
                (delta.seconds / 60) % 60,
                delta.seconds % 60
            )

            if delta.days > 0:
                out = "%sD %s" % (str(delta.days), out)

            return out
        else:
            if nf:
                return "NF"
            else:
                return "None"

    def jc_cooldown(self):
        if self.clone_jump_ready != None:
            return self.clone_jump_ready - timezone.now()

    def has_jc_cooldown(self):
        if self.clone_jump_ready == None:
            return False
        cooldown = self.clone_jump_ready - timezone.now()
        return cooldown.total_seconds() > 0

    def jc_cooldown_text(self):
        if self.has_jc_cooldown():
            delta = self.jc_cooldown()
            out = "%.2i:%.2i:%.2i" % (
                (delta.seconds / 60 / 60) % 24,
                (delta.seconds / 60) % 60,
                delta.seconds % 60
            )

            if delta.days > 0:
                out = "%sD %s" % (str(delta.days), out)

            return out
        else:
            return "Ready"

    @staticmethod
    def get_or_create(id):
        try:
            db_char = Character.objects.get(id=id)
        except Character.DoesNotExist:
            api = ESI()
            char_data = api.get(f"/v5/characters/{id}/")
            if not char_data:
                raise ValueError(f"Character {id} not found in ESI")

            # get the corporation
            db_corp = Corporation.get_or_create(char_data['corporation_id'])

            db_char = Character.objects.create(
                id=id,
                name=char_data['name'],
                corp=db_corp,     # << fix here
                last_updated=now(),
            )
            return db_char

        # update stale data
        if db_char.last_updated < now() - timedelta(days=2):
            api = ESI()
            char_data = api.get(f"/v5/characters/{id}/")
            db_char.name = char_data['name']
            db_char.corp = Corporation.get_or_create(char_data['corporation_id'])   # << fix here
            db_char.last_updated = now()
            db_char.save()

        # final safety check
        if db_char.corp is None:   # << fix here
            db_char.corp = Corporation.get_or_create(0)
            db_char.save()

        return db_char
