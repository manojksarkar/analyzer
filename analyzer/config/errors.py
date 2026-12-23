"""The one error a bad setting raises."""


class ConfigError(Exception):
    """A setting is missing, unknown or invalid. `key` names it: a dotted path in the document
    config, or an environment variable."""

    def __init__(self, key: str | None, message: str) -> None:
        super().__init__(key, message)
        self.key = key
        self.message = message

    def __str__(self) -> str:
        if self.key:
            return f"config key '{self.key}': {self.message}"
        return f"config: {self.message}"
