class ProviderError(Exception):
    """The message is shown to the user as written."""


class NoRouteError(ProviderError):
    """The request was understood but cannot be routed, so trying again will not help."""


class DailyLimitError(ProviderError):
    """The weather service will refuse every request until its daily count starts again."""
