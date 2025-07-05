import discord
from discord.ext import commands
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
client = bot  # just for clarity

bot_status = {"active": False}

def is_bot_active():
    return bot_status["active"]

def set_bot_active(state: bool):
    bot_status["active"] = state


class DiscordAPI:

    def __init__(self):
        self.client = client
        self.guild = None

    async def init(self):
        await self.client.wait_until_ready()
        self.guild = discord.utils.get(
            self.client.guilds,
            id=int(settings.DISCORD_GUILD_ID)
        )
        if self.guild is None:
            logger.error("Guild with ID %s not found!", settings.DISCORD_GUILD_ID)

    def is_user_in_guild(self, user_id):
        return self.guild.get_member(int(user_id)) is not None

    async def kick_member(self, user_id):
        try:
            member = self.guild.get_member(int(user_id))
            if member:
                await member.kick(reason="User no longer had correct access")
                return True
        except Exception as e:
            logger.exception(f"Error kicking member {user_id}: {e}")
        return False

    async def set_name(self, user_id, name):
        try:
            member = self.guild.get_member(int(user_id))
            if member:
                await member.edit(nick=name)
                return True
        except Exception as e:
            logger.exception(f"Error setting nickname for {user_id}: {e}")
        return False

    async def update_roles(self, user_id, role_names):
        try:
            member = self.guild.get_member(int(user_id))
            if not member:
                return False

            # Create missing roles
            existing_roles = {role.name: role for role in self.guild.roles}
            roles_to_add = []
            for name in role_names:
                if name not in existing_roles:
                    new_role = await self.guild.create_role(name=name)
                    existing_roles[name] = new_role
                roles_to_add.append(existing_roles[name])

            # preserve other roles
            preserve_roles = [
                role for role in member.roles
                if not role.name.startswith("Corp:") and not role.name.startswith("Alliance:")
            ]
            new_roles = preserve_roles + roles_to_add

            await member.edit(roles=new_roles)
            return True
        except Exception as e:
            logger.exception(f"Error updating roles for {user_id}: {e}")
            return False