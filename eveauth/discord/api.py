import discord
from discord.ext import commands
from django.conf import settings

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
        # Wait until bot is ready and guilds are cached
        await self.client.wait_until_ready()
        self.guild = self.client.guilds[0]  # or filter by ID

    def is_user_in_guild(self, user_id):
        return self.guild.get_member(int(user_id)) is not None

    async def kick_member(self, user_id):
        try:
            member = self.guild.get_member(int(user_id))
            if member:
                await member.kick(reason="User no longer had correct access")
                return True
        except:
            pass
        return False

    async def set_name(self, user_id, name):
        try:
            member = self.guild.get_member(int(user_id))
            if member:
                await member.edit(nick=name)
                return True
        except:
            pass
        return False

    async def update_roles(self, user_id, role_names):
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

        await member.edit(roles=roles_to_add)
        return True