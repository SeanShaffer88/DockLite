"""Shared error type. The CLI turns these into plain stderr messages."""


class DockLiteError(Exception):
    """A user-facing error: print the message, exit non-zero."""
