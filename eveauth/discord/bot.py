import asyncio
from asyncio.log import logger
from asgiref.sync import sync_to_async
import os, sys
import django
import traceback
import discord
from discord.ext import commands
import datetime

sys.path.append("/home/jackie/avrse-auth")
os.environ['DJANGO_SETTINGS_MODULE'] = 'avrseauth.settings'
django.setup()

from django.db.models import Q, Sum
from django.conf import settings
from django.contrib.humanize.templatetags.humanize import intcomma

from eveauth.discord.api import set_bot_active
from eveauth.discord.commands import BotCommands
from eveauth.models.discord_update import DiscordUpdate
from social_django.models import UserSocialAuth


intents = discord.Intents.default()
intents.members = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
poller_task = None

@bot.event
async def on_ready():
    global poller_task
    set_bot_active(True)
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    poller_task = bot.loop.create_task(poll_discord_updates())

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    try:
        tokens = message.content.split()
        if not tokens:
            return

        # TODO: Move this to commands
        if tokens[0] == "!evetime":
            await message.channel.send(datetime.datetime.now(datetime.timezone.utc).strftime("EVETime: %H:%M:%S"))

        social = await _get_social(message.author.id)
        if not social:
            return

        user = await sync_to_async(lambda: social.user, thread_sensitive=True)()
        bot_commands = BotCommands(tokens, user, message)

        admin = await _is_admin(user)

        if tokens[0].startswith("!"):
            if tokens[0].lower() == "!help":
                response = await sync_to_async(lambda: bot_commands.command_help(admin=admin), thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!fatigue":
                response = await sync_to_async(lambda: bot_commands.fatigue(admin=admin), thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!range":
                response = await sync_to_async(bot_commands.jump_range, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!alts" and admin:
                response = await sync_to_async(bot_commands.alts, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!whoin" and admin:
                response = await sync_to_async(bot_commands.whoin, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!whoinrange" and admin:
                response = await sync_to_async(bot_commands.whoinrange, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!supers" and admin:
                response = await sync_to_async(bot_commands.supers, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() in ("!sabres", "!dictors") and admin:
                response = await sync_to_async(bot_commands.sabres, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!sabrefeed" and admin:
                response = await sync_to_async(bot_commands.sabrefeed, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!strip":
                response = await sync_to_async(lambda: bot_commands.strip(admin=admin), thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!jcs" and admin:
                response = await sync_to_async(bot_commands.jcs, thread_sensitive=True)()
                await message.channel.send(response)
            # elif tokens[0].lower() == "!kills" and admin:
            #     response = await sync_to_async(bot_commands.kills, thread_sensitive=True)()
            #     await message.channel.send(response)
            elif tokens[0].lower() == "!locate":
                response = await sync_to_async(lambda: bot_commands.locate(admin=admin), thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!wallet":
                response = await sync_to_async(bot_commands.wallet, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!packaged":
                response = await sync_to_async(bot_commands.packaged_m_three, thread_sensitive=True)()
                await message.channel.send(response)
            elif tokens[0].lower() == "!networth":
                response = await sync_to_async(bot_commands.networth, thread_sensitive=True)()
                await message.channel.send(response)

    except Exception:
        traceback.print_exc()

@bot.event
async def on_member_join(member):
    try:
        social = await _get_social(member.id)
        if not social:
            if member.id not in settings.DISCORD_ALLOWED_BOTS:
                return await member.kick()

        await member.edit(nick=social.user.profile.character.name[:32])
        await _ensure_role(member.guild, member, social.user.profile.corporation.ticker)

        groups = social.user.groups.exclude(Q(name__startswith="Corp: ") | Q(name__startswith="Alliance: ")).all()
        for group in groups:
            await _ensure_role(member.guild, member, group.name)

        access_level = ["Non-member", "Blue", "Member"][social.user.profile.level]
        await _ensure_role(member.guild, member, access_level)

    except Exception:
        traceback.print_exc()


@sync_to_async(thread_sensitive=True)
def _get_social(uid):
    return UserSocialAuth.objects.filter(uid=uid).first()

@sync_to_async(thread_sensitive=True)
def _is_admin(user):
    return user.groups.filter(name__in=["FC", "admin"]).exists()

async def _ensure_role(guild, member, name):
    role = discord.utils.get(guild.roles, name=name)
    if not role:
        role = await guild.create_role(name=name)
    await member.add_roles(role)

@sync_to_async
def get_pending_updates():
    return list(DiscordUpdate.objects.filter(processed=False)[:10])

async def poll_discord_updates():
    await bot.wait_until_ready()

    while True:
        updates = await get_pending_updates()
        print(f"Polled {len(updates)} DiscordUpdate items")
        for update in updates:
            try:
                user_id = update.user_id
                member = bot.guilds[0].get_member(user_id)
                if not member:
                    continue
                if update.action == "update_roles":
                    role_names = update.data.get("roles", [])
                    roles = []
                    for name in role_names:
                        role = discord.utils.get(member.guild.roles, name=name)
                        if not role:
                            role = await member.guild.create_role(name=name)
                        roles.append(role)

                    preserved_roles = [
                        role for role in member.roles
                        if not role.name.startswith("Corp:") and not role.name.startswith("Alliance:")
                    ]

                    # combine + deduplicate
                    combined_roles = preserved_roles + roles
                    unique_roles = list({role.id: role for role in combined_roles}.values())

                    await member.edit(roles=unique_roles)

                    update.processed = True
                    await sync_to_async(update.save)()

            except Exception as e:
                traceback.print_exc()
        await asyncio.sleep(5)


original_close = bot.close

async def patched_close():
    global poller_task
    set_bot_active(False)
    print("Shutting down Discord bot...")

    if poller_task:
        poller_task.cancel()
        try:
            await poller_task
        except asyncio.CancelledError:
            print("Poller task cancelled cleanly.")

    await original_close()

bot.close = patched_close


if __name__ == "__main__":
    bot.run(settings.DISCORD_BOT_TOKEN)
