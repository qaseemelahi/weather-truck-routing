class ProviderError(Exception):
    """The message is shown to the user as written."""


class NoRouteError(ProviderError):
    """The request was understood but cannot be routed, so trying again will not help."""
