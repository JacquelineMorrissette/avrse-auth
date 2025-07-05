from datetime import timedelta

from django.contrib.auth.models import Group
from django.db import models
from django.utils.timezone import now

from eveauth.esi import ESI


class Corporation(models.Model):
    id = models.IntegerField(primary_key=True)
    name = models.CharField(max_length=64)
    ticker = models.CharField(max_length=5)
    group = models.ForeignKey(Group, null=True, on_delete=models.SET_NULL)
    last_updated = models.DateTimeField(auto_now=True)


    def __str__(self):
        return self.name


    @staticmethod
    def get_or_create(corporation_id):

        db_corp, created = Corporation.objects.get_or_create(id=corporation_id)
        api = ESI()

        # Always fetch fresh data if new or stale
        if created or db_corp.last_updated < now() - timedelta(days=2):
            data = api.get(f"/v4/corporations/{corporation_id}/")
            db_corp.name = data['name']
            db_corp.ticker = data['ticker']
            db_corp.last_updated = now()

            # ensure group exists
            group_name = f"Corp: {db_corp.name}"
            if db_corp.group is None:
                group, _ = Group.objects.get_or_create(name=group_name)
                db_corp.group = group
            else:
                # sync the name of existing group
                db_corp.group.name = group_name
                db_corp.group.save()

            db_corp.save()

        # final safety check
        if db_corp.group is None:
            group, _ = Group.objects.get_or_create(name=f"Corp: {db_corp.name}")
            db_corp.group = group
            db_corp.save()

        return db_corp
