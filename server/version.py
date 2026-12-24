"""
The version of the Linux server: the systemd unit, the setup and the
server as this repository ships them. Bump it on release and tag the
release commit v<version>.

It is kept apart from secretspace_server.py on purpose: that file is the same
in SecretSpace-Server-Windows, which has its own version.py. From 5.0.0 on,
all six SecretSpace apps share one version number.
"""

__version__ = "5.1.10"
