from social_core.backends.eveonline import EVEOnlineOAuth2


class EveOnlineCustomAuth(EVEOnlineOAuth2):
    """
    The redirected is a parameter we don't really want. 
    """
    ACCESS_TOKEN_URL = "https://login.eveonline.com/v2/oauth/token"
    AUTHORIZATION_URL = "https://login.eveonline.com/v2/oauth/authorize"
    def get_redirect_uri(self, state=None):
        # Override to remove `redirect_state` entirely
        
        return self.strategy.build_absolute_uri(self.redirect_uri)
