from django.db import models

from eveauth.models.templink import Templink

class TemplinkUser(models.Model):
    templink = models.ForeignKey(Templink, related_name="users", on_delete=models.CASCADE)
    name = models.CharField(max_length=64)
    password = models.CharField(max_length=32, db_index=True)
    created = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("templink", "name")

    def mumble_id(self):
        return self.id + 10000000

    def mumble_name(self):
        return "[%s] %s" % (
            self.templink.tag,
            self.name
        )
