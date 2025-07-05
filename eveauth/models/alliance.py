from django.utils.timezone import now, timedelta
from django.contrib.auth.models import Group
from django.db import models

class Alliance(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=64)
    ticker = models.CharField(max_length=5)
    group = models.ForeignKey(Group, null=True, on_delete=models.SET_NULL)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    @staticmethod
    def get_or_create(alliance_id):
        from eveauth.esi import ESI
        api = ESI()

        db_alliance, created = Alliance.objects.get_or_create(id=alliance_id)

        if created:
            data = api.get(f"/v3/alliances/{alliance_id}/")
            db_alliance.name = data["name"]
            db_alliance.ticker = data["ticker"]
            group = Group.objects.create(name=f"Alliance: {db_alliance.name}")
            db_alliance.group = group
            db_alliance.save()

        elif db_alliance.last_updated < now() - timedelta(days=2):
            data = api.get(f"/v3/alliances/{alliance_id}/")
            db_alliance.name = data["name"]
            db_alliance.ticker = data["ticker"]
            db_alliance.save()

            # Safely update group name
            if db_alliance.group is None:
                group, _ = Group.objects.get_or_create(name=f"Alliance: {db_alliance.name}")
                db_alliance.group = group
                db_alliance.save()
            else:
                db_alliance.group.name = f"Alliance: {db_alliance.name}"
                db_alliance.group.save()

        return db_alliance
