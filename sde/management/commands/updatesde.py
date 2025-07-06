from django.core.management.base import BaseCommand

from django.db import connections

from sde.models import *
from sde.model_updater import ModelUpdater


class Command(BaseCommand):
    help = "Imports the SDE from fuzzworks sqlite database to our main database"

    def handle(self, *args, **options):
        # Get cursor for sde db
        with connections['sde'].cursor() as cursor:
            updater = ModelUpdater(cursor)
            updater.update_model(MarketGroup, "invMarketGroups", batch_size=1000)
            updater.update_model(Category, "invCategories", batch_size=1000)
            updater.update_model(Group, "invGroups", batch_size=1000)
            updater.update_model(Type, "invTypes", batch_size=1000)
            updater.update_model(AttributeCategory, "dgmAttributeCategories", batch_size=1000)
            updater.update_model(AttributeType, "dgmAttributeTypes", batch_size=1000)
            updater.update_model(TypeAttribute, "dgmTypeAttributes", no_key=True, batch_size=1000)
            updater.update_model(Region, "mapRegions", batch_size=1000)
            updater.update_model(Constellation, "mapConstellations", batch_size=1000)
            updater.update_model(System, "mapSolarSystems", batch_size=1000)
            updater.update_model(Station, "staStations", batch_size=1000)
            updater.update_model(InvVolume, "invVolumes", no_key=True, batch_size=1000)
