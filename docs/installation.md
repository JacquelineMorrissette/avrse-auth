# Installation

## Requirements

* **PostgreSQL**
* **Redis:** message queue for the backend jobs
* **Memcache:** Caches ESI requests (can used Redis for this too with django-redis and skip Memcache)
* **Python 3.9**
* **Virtualenv**

And of course a WSGI server to serve the content but I'll leave that up to you. If you're unfamiliar with that then [this tutorial](http://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html) should give you all the info you're looking for. For testing purposes, running `./manage.py 0:80` will for now.


## Creating the Environment

First we need to create a virtualenv to run the application.

* Create a folder to install the auth system into
* Clone the repo by running `git clone https://github.com/JacquelinMorrissette/avrse-auth`
* `cd avrse-auth`
* Run `python3 -m venv <env nam>`
* `source <env nam>/bin/activate`
* `pip install -r requirements.txt` If this generates any errors it'll just be because of missing packages on your server you can install with apt/yum/etc. If you get an error with zeroc-ice (the library used to talk to mumble) try `sudo apt-get install libssl-dev`
* `cp avrseauth/local_settings.sample.py avrseauth/local_settings.py`
* `cp eveauth/config.yaml.sample eveauth/config.yaml`
* Run `./manage.py check` and it should identify no issues

## EVE Developer Applications

You'll need to create 2 profiles at [https://developers.eveonline.com/](https://developers.eveonline.com/), one for logging in and one for character information. Log in and click "Create New Application". First create an application for the login system.

* **Name:** Anything you like, this this is the name your user will see on the SSO page.
* **Description:** Anything you like, no one sees this.
* **Connection Type:** Authentication & API Access
* **Permissions:** Find publicData and add it to the Requested Scopes List
* **Callback URL:** This the URL the system redirects back to. It should be `http(s)://<your url>/complete/eveonline/`, for example the TISHU auth uses `https://avrse.men/complete/eveonline/`

When complete you'll get a Client ID and Secret Key, write these down somewhere.

Now create another one for characters with the following info:

* **Name:** Anything you like, this this is the name your user will see on the SSO page.
* **Description:** Anything you like, no one sees this.
* **Connection Type:** Authentication & API Access
* **Permissions:** All of them (yes this means a lot of clicking)
* **Callback URL:** should be `http(s)://<your url>/complete/character_auth/`, for example the TISHU auth uses `https://avrse.men/complete/character_auth/`

Again write down the Client ID and Secret Key.

## 🚀 Setting Up Your Discord Application for Bot + SSO
You'll need to create a Discord Application to:
1. Enable **Discord OAuth2 SSO** for your users.
2. Add your bot to a server for automation or moderation.

Start here:
👉 https://discord.com/developers/applications

### 1. Create the Application
- Go to Applications
- Click "**New Application**"
- Give it a name (this will be visible to users when authenticating and is also your bot's default name).
- Click **Create**

### 2. Configure OAuth2 (for SSO)
Go to the **OAuth2 > General** tab:
- Redirects: Add the callback URI used by your app for SSO. For example:
    `https://yourdomain.com/complete/discord/`
    This must match exactly, including protocol (https:// vs http://).
- Client ID and Client Secret: Save these securely. You’ll need them for Django social-auth or any OAuth2 integration.
- Scopes: For SSO login, you will typically use: `identify`
Optionally add guilds if you want to see what servers the user is in. (No built in functionality for this currently)

### 3. Set Application Icon and Description
Optional, but recommended:
- Go to the **General Information** tab.
- Upload an icon — this will be shown on the OAuth2 consent screen and as the bot's avatar.
- Add a brief description for the app.

### 4. Create and Configure the Bot
- Go to the Bot tab.
- Click "**Add Bot**" → Confirm.
Once the bot is created:
- Click to Reveal Token → copy and store this securely.
- Enable the following Privileged Gateway Intents if your bot needs them:
    - ✅ PRESENCE INTENT
    - ✅ SERVER MEMBERS INTENT
    - ✅ MESSAGE CONTENT INTENT (optional; required only for reading message text)

### 5. Add the Bot to Your Discord Server
To invite your bot:
- Construct this URL, replacing <CLIENT_ID>: `https://discord.com/oauth2/authorize?client_id=<CLIENT_ID>&scope=bot&permissions=268435456`
    You can customize the permissions number using Discord's permissions calculator, but 268435456 gives basic admin-like powers for dev/testing (Manage Messages, Read Message History, etc.).
- Visit the link, select your server (you must be the owner or have Manage Server permission), and click **Authorize**.

### ✅ Summary of What to Save
🔧 For Bot + SSO Configuration
- Redirect URI → used in your OAuth2 provider setup. 
Example: `https://yourdomain.com/complete/discord/`
- Bot Invite URL → paste into your browser to invite the bot to a server.
Example: `https://discord.com/oauth2/authorize?client_id=<CLIENT_ID>&scope=bot&permissions=268435456`

| Discord Setting   | Django Setting               | Purpose                                        |
| ----------------- | ---------------------------- | ---------------------------------------------- |
| **Client ID**     | `SOCIAL_AUTH_DISCORD_KEY`    | Used for OAuth2 login + bot invite link        |
| **Client Secret** | `SOCIAL_AUTH_DISCORD_SECRET` | Used for OAuth2 login                          |
| **OAuth2 Scopes** | `SOCIAL_AUTH_DISCORD_SCOPE`  | SSO scopes – typically `identify email`        |
| **Bot Token**     | `DISCORD_BOT_TOKEN`          | Auth token your bot uses to connect to Discord |

> 💡 You might also want to set SOCIAL_AUTH_DISCORD_REDIRECT_URI explicitly if you're in a multi-environment setup (e.g. local vs prod).


## Discord Server Configuration

### 👥 Server Ownership & Bot Permissions
🔐 Use a separate Discord account to own the server.
This avoids headaches down the line — even with full permissions, **the bot cannot assign roles to the server owne**r. Having a dummy admin account own the server means:
- You avoid permission issues.
- You don't need to clutter your main account with every channel.

### 🛡️ Bot Permissions & Setup
✅ The bot needs Administrator permissions.
The cleanest setup:
1. Create a role (e.g. Bot) with Administrator permission.
2. Assign that role to the bot.
3. Done.

You can optionally restrict channel access through role/channel permissions — just don’t mess with the core permissions or the bot won’t be able to do its job.

### 🔄 How Role Syncing Works
Once a user connects via Discord SSO, the bot automatically:
- Creates roles (if they don’t exist).
- Assigns roles to the user based on their auth data.
It handles:
1. Membership Tier
    - Member, Blue, or Non-member — used to control channel visibility (e.g. #pings, #allies-pings, #lobby, #og-games).
1. Corporation Ticker
    - e.g. HRDKX, based on their corp from ESI.
1. Auth Groups
    - Any group with “Send to Discord” enabled will be mirrored as a role.

### 🧼 Recommended Setup Tips
- Manually create Member, Blue, and Non-member roles ahead of time (case-sensitive).
    - This lets you pre-configure permissions, channel grouping, and order.
- Let the bot manage everything else (corp tickers, auth groups).
    - It’ll feel messy at scale, but that’s normal — the bot is designed to handle dynamic membership automatically.
- Think of it this way:
    If a user has a group on auth, they’ll have the matching role in Discord.
    `auth group == discord role`

This gives you tons of flexibility while still keeping permissions clean and centralized.

## Configuration Files

### avrseauth/local_settings.py

This is the main settings file you'll be editing. Let's go through all the settings you'll change.

* **SECRET_KEY:** This is a cryptographic salt, just face roll the keyboard or use a random string generator.
* **AUTH_NAME:** This is the name that shows up at the top left of the all the pages and in the page title.
* **DATABASES:** Refer to [django documentation](https://docs.djangoproject.com/en/1.11/ref/settings/#databases)
* **CACHES:** Refer to [django documentation](https://docs.djangoproject.com/en/1.11/ref/settings/#caches)
* **CELERY_APP_NAME:** Don't worry about this unless you're running multiple installtions on the same server
* **BROKER_URL:** Don't worry about this unless you're running multiple installtions on the same server
* **SOCIAL_AUTH_EVEONLINE_[KEY/SECRET]:** The login client id/secret we got on the eve developers site
* **SOCIAL_AUTH_CHARACTER_AUTH_[KEY/SECRET]:** The characters client id/secret we got on the eve developers site
* **SOCIAL_AUTH_DISCORD_[KEY/SECRET]:** The client id/secret we got on the discord developers site. **If the KEY is blank all discord functionality is disabled and all options hidden on the auth site**
* **DISCORD_BOT_TOKEN:** The token we got on the discord developers site
* **DISCORD_INVITE_KEY:** The key from the invite link for your discord server e.g. EjnJX
* **DISCORD_ACCESS_LEVEL:** This is the minimum access level you need to join discord, 0/1/2 = Non-member/Blue/Member
* **DISCORD_ALLOWED_BOTS:** This is for putting the user ID of any other bots you might add to your discord server so that the main bot doesn't kick them.
* **ESI_URL:** The URL used for all ESI requests
* **ESI_DATASOURCE:** don't touch this
* **ESI_RETRIES:** don't touch this
* **FORUM_ADDRESS:** The address of the IPB forum. **If this is blank all forum functionality is disabled. Do this if you don't want to use forum integration.**
* **FORUM_ACCESS_GROUPS:** The group IDs to assign for each access level
* **members/blues:** This is a **list of alliance/corp/character ids** that are valid for each access level. For example if GOTG were using this auth system, you would add the alliance IDs for Darkness/Slyce/etc to members, then possibly friendly Pure Blind entities as blues. If someone is in both members and blues, members will take priority. 

### eveauth/config.yaml

This is just a basic config for the discord bot. All you need to do is put the same discord bot token you put in DISCORD_BOT_TOKEN above in the token field


## Setup Commands

As with any django application commands are all run using `./manage.py`. For first set up you can blindly run these commands if you've followed all the above steps. If errors occurred you've probably configured something wrong.

```
./manage.py collectstatic
./manage.py migrate
./manage.py updatescopes
./manage.py fetchsde
./manage.py updatesde
```

### collectstatic

Django command that copies all the static files (CSS and images) to a folder so that they can be served by nginx/apache/etc.

### migrate

Migrate is just the standard django database migration command. Any time database changes are made, this is the command that runs them.

### updatescopes

Downloads the latest copy of the ESI spec and saves a list of all the available scopes in the database. This isn't actually use right now.

### fetchsde

Downloads a copy of the latest SDE from [fuzzworks](https://www.fuzzwork.co.uk/dump/)

### updatesde

Imports the data from that SDE you just downloaded to the database.


## Background Processes

I'll leave it to you to decide how to how run these, but in short there's a few things you need to leave running in the background at all times. I'll show you the commands to run these but I would highly recommend running them using something like supervisor.

### Discord Bot
`cd eveauth; ./discord.sh` will run the bot. If the bot crashes it will reconnect after about 15s. If it doesn't you can just restart it. This happens from time to time with certain commands but I'm slowly fixing them.

### Celery

Celery is the main task runner that handles all the account checking/API scraping. With the exception of the inline update when you first add a character, all API requests are run through this. It's highly resilient and won't crash, but you should pay attention to it's logs to make sure API requests are going through. This where you'll see errors if there's a problem.

`celery -A avrseauth worker -B -c 8`

The -c parameter is how many threads to run. Anything from 4-16 is a good number. 8 is a good place to start.
