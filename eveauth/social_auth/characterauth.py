from social_core.backends.eveonline import EVEOnlineOAuth2


# Secondary SSO connection for connecting characters
class EVECharacterAuth(EVEOnlineOAuth2):
    name = 'character_auth'
    ACCESS_TOKEN_URL = "https://login.eveonline.com/v2/oauth/token"
    AUTHORIZATION_URL = "https://login.eveonline.com/v2/oauth/authorize"
    def get_redirect_uri(self, state=None):
        # Override to remove `redirect_state` entirely
        return self.strategy.build_absolute_uri(self.redirect_uri)
