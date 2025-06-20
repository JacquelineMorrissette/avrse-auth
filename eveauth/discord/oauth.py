from social_core.backends.oauth import BaseOAuth2

import requests


class DiscordOAuth2(BaseOAuth2):
    """Discord OAuth authentication backend"""
    name = 'discord'
    BASE_URL = "https://discord.com/api"  # ✅ Updated domain
    AUTHORIZATION_URL = f"{BASE_URL}/oauth2/authorize"
    ACCESS_TOKEN_URL = f"{BASE_URL}/oauth2/token"
    ACCESS_TOKEN_METHOD = 'POST'
    REDIRECT_STATE = False
    SCOPE_SEPARATOR = ' '
    EXTRA_DATA = [
        ('username', 'username'),
        ('discriminator', 'discriminator'),
        ('avatar', 'avatar'),
        ('mfa_enabled', 'mfa_enabled')
    ]

    def get_user_details(self, response):
        """Return user details"""
        return {}

    def user_data(self, access_token, *args, **kwargs):
        """Loads user data from service"""
        headers = {
            "Authorization": f"Bearer {access_token}"
        }
        return requests.get(f"{self.BASE_URL}/users/@me", headers=headers).json()
    