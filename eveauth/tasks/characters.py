import ujson as json
import requests
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from alerts import embeds
from alerts.models import Webhook

from avrseauth.celery import app

from eveauth.esi import parse_api_date
from eveauth.esi import ESI
from eveauth.models.asset import Asset
from eveauth.models.alliance import Alliance
from eveauth.models.character import Character
from eveauth.models.clone import Clone, CloneImplant
from eveauth.models.corporation import Corporation
from eveauth.models.implant import Implant
from eveauth.models.kill import Kill
from eveauth.models.role import Role
from eveauth.models.skill import Skill, SkillTraining
from eveauth.models.notification import Notification

from sde.models import Station


# Update location for characters with tokens
@app.task(name="spawn_character_location_updates", expires=300)
def spawn_character_location_updates():
    # Celery task: Queue location update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()
    for char in chars:
        update_character_location.delay(char.id)

    print("Spawned character location update tasks for %s chars" % chars.count())


@app.task(name="update_character_location", expires=300)
def update_character_location(character_id):
    # Celery task: Update a character's current system and ship using the EVE ESI API.
    #
    # This task retrieves the character's latest in-game location and active ship, using their
    # access token. It updates the `system_id` and `ship_id` fields in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale location updates if Celery is backed up.
    # Should be called via a dispatcher task like `spawn_character_location_updates`.

    # Get the db objects we need
    db_char = Character.objects.get(id=character_id)
    api = ESI(db_char.token)

    # Location
    location = api.get("/v1/characters/$id/location/")
    db_char.system_id = location["solar_system_id"]

    # Ship
    ship = api.get("/v1/characters/$id/ship/")
    db_char.ship_id = ship["ship_type_id"]

    db_char.save()

    print("Updated location info for character %s" % db_char.name)


@app.task(name="spawn_character_notification_updates", expires=300)
def spawn_character_notification_updates():
    # Celery task: Queue notification update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current notifications and store them.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        if "esi-characters.read_notifications.v1" in char.token.extra_data["scopes"]:
            update_character_notifications.delay(char.id)
            count += 1

    print("Spawned notification updates for %s characters" % count)


@app.task(name="update_character_notifications", expires=300)
def update_character_notifications(character_id):
    # Celery task: Update a character's notifications using the EVE ESI API.
    #
    # This task retrieves the character's notifications, using their
    # access token. It updates the Notifications table in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like spawn_character_notification_updates.

    # Get the db objects we need
    db_char = Character.objects.prefetch_related("token").get(id=character_id)
    api = ESI(db_char.token)

    # Check token has the scope
    if "esi-characters.read_notifications.v1" in db_char.token.extra_data["scopes"]:
        notifications = api.get("/v2/characters/$id/notifications/")

        # Add notifications that don't exist
        existing = set(
            Notification.objects.filter(
                id__in=map(lambda x: x["notification_id"], notifications)
            ).values_list("id", flat=True)
        )

        for notification in notifications:
            notif_id = notification["notification_id"]
            with transaction.atomic():
                db_notification, created = Notification.objects.get_or_create(
                    id=notif_id,
                    defaults={
                        "text": notification["text"],
                        "sender_id": notification["sender_id"],
                        "sender_type": notification["sender_type"],
                        "date": parse_api_date(notification["timestamp"]),
                        "type": notification["type"],
                    },
                )

                # Only add the character if not already associated
                if not db_notification.characters.filter(id=db_char.id).exists():
                    db_notification.characters.add(db_char)
                    created = True

                # StructureUnderAttack webhook
                if db_notification.type == "StructureUnderAttack" and created:
                    if db_notification.date > timezone.now() - timedelta(minutes=30):
                        Webhook.send(
                            "structure_attacked",
                            embeds.structure_attacked(db_notification, api),
                        )


@app.task(name="spawn_update_character_public_info", expires=300)
def spawn_update_character_public_info():
    # Celery task: Queue public update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current corporation and alliance and store them.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_character_public_info.delay(char.id)
        count += 1
    print("Spawned public updates for %s characters" % count)


@app.task(name="update_character_public_info", expires=300)
def update_character_public_info(char_id):
    # Celery task: Update a character's public info using the EVE ESI API.
    #
    # This task retrieves the character's public info, using their
    # access token. It accociates the Alliance and Corporation fields on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `spawn_update_character_public_info`.

    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI()
        char_api = api.get(f"/v4/characters/{char_id}/")

        char.name = char_api["name"]
        char.corp = Corporation.get_or_create(char_api["corporation_id"])
        char.alliance = (
            Alliance.get_or_create(char_api["alliance_id"])
            if "alliance_id" in char_api
            else None
        )
        char.save()
        print("Updated public info for character %s" % char.name)


@app.task(name="spawn_update_character_wallet", expires=300)
def spawn_update_character_wallet():
    # Celery task: Queue character wallet update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current wallet balance and store it.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_character_wallet.delay(char.id)
        count += 1


@app.task(name="update_characer_wallet", expires=300)
def update_character_wallet(char_id):
    # Celery task: Update a character's wallet balance using the EVE ESI API.
    #
    # This task retrieves the character's wallet balance, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `spawn_update_character_wallet`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        char.wallet = api.get("/v1/characters/$id/wallet/")
        char.save()


@app.task(name="spawn_update_character_roles", expires=300)
def spawn_update_character_roles():
    # Celery task: Queue roles update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_character_roles.delay(char.id)
        count += 1


@app.task(name="update_character_roles", expires=300)
def update_character_roles(char_id):
    # Celery task: Update a character's roles using the EVE ESI API.
    #
    # This task retrieves the character's roles, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def update_character_roles(char_id):`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        roles = api.get("/v2/characters/$id/roles/")
        char.roles.all().delete()

        for role in roles.get("roles", []):
            Role(character=char, name=role).save()


@app.task(name="spawn_update_character_skills", expires=300)
def spawn_update_character_skills():
    # Celery task: Queue skills update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_character_skills.delay(char.id)
        count += 1


@app.task(name="update_character_skills", expires=300)
def update_character_skills(char_id):
    # Celery task: Update a character's skills using the EVE ESI API.
    #
    # This task retrieves the character's skills, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def update_character_skills(char_id):`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        skills = api.get("/v4/characters/$id/skills/")
        Skill.objects.filter(character=char).delete()

        Skill.objects.bulk_create(
            [
                Skill(
                    character=char,
                    type_id=s["skill_id"],
                    trained_skill_level=s["trained_skill_level"],
                    active_skill_level=s["active_skill_level"],
                    skillpoints_in_skill=s["skillpoints_in_skill"],
                )
                for s in skills["skills"]
            ]
        )

        skill_queue = api.get("/v2/characters/$id/skillqueue/")
        SkillTraining.objects.filter(character=char).delete()

        SkillTraining.objects.bulk_create(
            [
                SkillTraining(
                    character=char,
                    type_id=st["skill_id"],
                    start_sp=st["training_start_sp"],
                    end_sp=st["level_end_sp"],
                    training_to_level=st["finished_level"],
                    position=st["queue_position"],
                    starts=(
                        parse_api_date(st["start_date"]) if "start_date" in st else None
                    ),
                    ends=(
                        parse_api_date(st["finish_date"])
                        if "finish_date" in st
                        else None
                    ),
                )
                for st in skill_queue
            ]
        )


@app.task(name="spawn_update_assets", expires=300)
def spawn_update_assets():
    # Celery task: Queue assets update jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_assets.delay(char.id)
        count += 1


@app.task(name="update_assets", expires=300)
def update_assets(char_id):
    # Celery task: Update a character's assets using the EVE ESI API.
    #
    # This task retrieves the character's assets, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def spawn_update_character_skills(char_id):`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        Asset.objects.filter(character=char).delete()
        page = 1
        while True:
            assets = api.get("/v3/characters/$id/assets/", get_vars={"page": page})
            if not assets:
                break

            for asset in assets:
                db_asset = Asset(
                    character=char,
                    id=asset["item_id"],
                    type_id=asset["type_id"],
                    flag=asset["location_flag"],
                    quantity=asset["quantity"],
                    raw_quantity=asset["quantity"],
                    singleton=asset["is_singleton"],
                )

                if asset["location_flag"] == "Hangar":
                    station = Station.get_or_create(asset["location_id"], api)
                    db_asset.system = station.system
                else:
                    db_asset.parent_id = asset["location_id"]
                db_asset.save()
            page += 1

    update_asset_names_and_systems.delay(char.id)


@app.task(name="update_asset_names_and_systems", expires=300)
def update_asset_names_and_systems(char_id):
    # Celery task: Update a character's assets names using the EVE ESI API.
    #
    # This task retrieves the character's assets, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up..
    with transaction.atomic():
        db_char = Character.objects.get(id=char_id)
        api = ESI(db_char.token)
        items = list(
            Asset.objects.filter(
                character=db_char, type__group__category_id=6
            ).values_list("id", flat=True)
        )
        asset_names = api.post(
            "/v1/characters/$id/assets/names/", data=json.dumps(items)
        )

        for asset in asset_names:
            db_asset = Asset.objects.get(id=asset["item_id"])
            db_asset.name = asset["name"]
            db_asset.save()

        for db_asset in Asset.objects.filter(character=db_char, system__isnull=True):
            try:
                if db_asset.parent:
                    db_asset.system = db_asset.parent.system
            except Asset.DoesNotExist:
                pass
            db_asset.save()


@app.task(name="spawn_update_implants", expires=300)
def spawn_update_implants():
    # Celery task: Queue update implants jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_implants.delay(char.id)
        count += 1


@app.task(name="update_implants", expires=300)
def update_implants(char_id):
    # Celery task: Update a character's impants using the EVE ESI API.
    #
    # This task retrieves the character's impants, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def spawn_update_implants(char_id):`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        implants = api.get("/v1/characters/$id/implants/")
        char.implants.all().delete()
        for implant in implants:
            Implant(character=char, type_id=implant).save()


@app.task(name="spawn_update_clones", expires=300)
def spawn_update_clones():
    # Celery task: Queue update clones jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(token__isnull=False).all()

    count = 0
    for char in chars:
        update_implants.delay(char.id)
        count += 1


@app.task(name="update_clones", expires=300)
def update_clones(char_id):
    # Celery task: Update a character's clones using the EVE ESI API.
    #
    # This task retrieves the character's clone, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def spawn_update_clones(char_id):`.
    with transaction.atomic():
        char = Character.objects.get(id=char_id)
        api = ESI(char.token)
        info_sync = char.skills.filter(type_id=33399).first()
        info_sync = timedelta(hours=info_sync.trained_skill_level if info_sync else 0)

        clones = api.get("/v3/characters/$id/clones/")
        char.home = Station.get_or_create(clones["home_location"]["location_id"], api)

        if "last_clone_jump_date" in clones:
            char.clone_jump_ready = (
                parse_api_date(clones["last_clone_jump_date"])
                - info_sync
                + timedelta(hours=24)
            )

        char.save()

        char.clones.all().delete()
        for clone in clones["jump_clones"]:
            name = clone.get("name", "")
            db_clone = Clone(
                id=clone["jump_clone_id"],
                character=char,
                name=name,
                location=Station.get_or_create(clone["location_id"], api),
            )
            db_clone.save()

            for implant in clone["implants"]:
                CloneImplant(clone=db_clone, type_id=implant).save()


@app.task(name="spawn_kill_updates", expires=300)
def spawn_kill_updates():
    # Celery task: Queue update updates jobs for all characters with valid tokens.
    #
    # This task runs periodically (e.g. hourly) and dispatches a separate task for each character
    # that has a valid token. These tasks will fetch the character's current system and ship.
    #
    # The task expires after 5 minutes to prevent stale updates from overlapping or queueing up
    # if Celery is delayed or overloaded.
    chars = Character.objects.filter(owner__isnull=False)
    for char in chars.all():
        update_kills.delay(char.id)
    print("Spawned kill updates for %s characters" % chars.count())


@app.task(name="update_kills", expires=300)
def update_kills(char_id):
    # Celery task: Update a character's kills using the EVE ESI API.
    #
    # This task retrieves the character's impants, using their
    # access token. It accociates the wallet field on a character in the database accordingly.
    #
    # It expires after 5 minutes to avoid applying stale updates if Celery is backed up.
    # Should be called via a dispatcher task like `def spawn_kill_updates(char_id):`.
    char = Character.objects.get(id=char_id)
    kills = requests.get("https://zkillboard.com/api/characterID/%s/" % char_id).json()
    with transaction.atomic():
        new = 0
        for kill in kills:
            if "victim" in kill and "character_id" in kill["victim"]:
                db_kill, created = Kill.objects.get_or_create(
                    id=kill["killmail_id"],
                    defaults={
                        "victim": Character.get_or_create(
                            kill["victim"]["character_id"]
                        ),
                        "ship_id": kill["victim"]["ship_type_id"],
                        "system_id": kill["solar_system_id"],
                        "price": kill["zkb"]["totalValue"],
                        "date": parse_api_date(kill["killmail_time"]),
                    },
                )

                if created:
                    new = new + 1
                    for attacker in kill["attackers"]:
                        if "character_id" in attacker:
                            db_kill.killers.add(
                                Character.get_or_create(attacker["character_id"])
                            )

    print("Added %s new kills for %s" % (new, char.name))
