# -*- coding: utf-8 -*-
try:
    import Pyro5.api
except ImportError:
    raise ImportError(
        "Module 'Pyro5' must be installed to use the rpc package. Use "
        "'pip install dmanage[Pyro5]' or 'pip install dmanage[Pyro5-with-pickle]'"
    )

from ._client import ProxyFactory, ProxyWrap, client_ssh_setup, client_ssh_close
from ._server import PyroFactory, start_factory
from ._utils import Pyroize
from ._serializers import register_serializers

# Auto-register core (Path, pandas), dispatch (PrettyDict, PrettyList),
# and rstrata (URIHook -> ProxyWrap) Pyro5 hooks on import.
register_serializers()

# Friendly public aliases
connect = ProxyFactory
serve = start_factory

__all__ = [
    "connect",
    "serve",
    "ProxyFactory",
    "ProxyWrap",
    "PyroFactory",
    "Pyroize",
    "start_factory",
    "client_ssh_setup",
    "client_ssh_close",
    "register_serializers",
]