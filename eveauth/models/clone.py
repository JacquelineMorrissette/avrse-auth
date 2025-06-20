from django.db import models

from .character import Character
from sde.models import Station, Type


class Clone(models.Model):
    id = models.BigIntegerField(primary_key=True)
    character = models.ForeignKey(Character, related_name="clones", on_delete=models.CASCADE)
    name = models.CharField(max_length=100, default="")
    location = models.ForeignKey(Station, related_name="jump_clones", on_delete=models.CASCADE)

    def __str__(self):
        return "%s:%s" % (
            self.name,
            self.location.name
        )


class CloneImplant(models.Model):
    clone = models.ForeignKey(Clone, related_name="implants", on_delete=models.CASCADE)
    type = models.ForeignKey(Type, on_delete=models.PROTECT)

    @property
    def slot(self):
        return self.type.attributes.get(attribute_id=331).value


    def __str__(self):
        return "%s:%s" % (
            self.slot,
            self.type.name
        )
