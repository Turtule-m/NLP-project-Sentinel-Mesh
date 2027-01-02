class Refused(Exception):
    """A message breaks a rule. The text says which one."""


class Unreachable(Exception):
    """The other node is stopped or does not answer."""
