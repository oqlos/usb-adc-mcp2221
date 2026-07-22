"""Public exceptions raised by the MCP2221A adapter."""


class MCP2221Error(RuntimeError):
    """Base error for adapter configuration and I/O failures."""


class MCP2221UnavailableError(MCP2221Error):
    """The HID interface or its runtime dependencies are unavailable."""
