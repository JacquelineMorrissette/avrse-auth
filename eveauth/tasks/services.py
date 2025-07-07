from django.contrib.auth.models import User

from avrseauth.celery import app
from eveauth.models.discord_update import DiscordUpdate


#########################################
# Discord
#########################################

def update_discord(user_id):
    user = User.objects.get(id=user_id)
    current_roles = [group.name for group in user.groups.all()]
    social = user.social_auth.filter(provider="discord").first()
    if not social:
        return
    discord_id = int(social.uid)

    # get their last queued update
    last_update = (
        DiscordUpdate.objects.filter(user_id=discord_id, action="update_roles")
        .order_by("-created_at")
        .first()
    )

    previous_roles = last_update.data.get("roles", []) if last_update else []

    if set(current_roles) != set(previous_roles):
        DiscordUpdate.objects.create(
            user_id=discord_id,
            action="update_roles",
            data={"roles": current_roles}
        )
    else:
        print(f"No discord role change for user {user.username}, skipping update.")