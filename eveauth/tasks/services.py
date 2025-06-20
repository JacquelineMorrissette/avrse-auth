from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from avrseauth.celery import app
from eveauth.discord.api import DiscordAPI, is_bot_active


#########################################
# Discord
#########################################
@app.task(name="update_discord", expires=3600)
def update_discord(user_id):
    if not is_bot_active():
        return

    user = User.objects.get(id=user_id)
    print("Updating discord for %s" % user.username)

    social_discord = user.social_auth.filter(provider="discord").first()
    if social_discord != None:
        api = DiscordAPI()

        # Check if the user is on discord
        if api.is_user_in_guild(social_discord.uid):
            # Check if we should kick the user
            if user.profile.level < settings.DISCORD_ACCESS_LEVEL:
                api.kick_member(social_discord.uid)
                return

            # Update the users name
            api.set_name(social_discord.uid, user.profile.character.name)

            # Update the users roles
            roles = [
                user.profile.corporation.ticker,
                ["Non-member", "Blue", "Member"][user.profile.level]
            ]
            groups = user.groups.exclude(
                Q(name__startswith="Corp: ") | Q(name__startswith="Alliance: ")
            ).all()
            for group in groups:
                roles.append(group.name)
            print("Updating roles: %s" % str(roles))
            api.update_roles(social_discord.uid, roles)
