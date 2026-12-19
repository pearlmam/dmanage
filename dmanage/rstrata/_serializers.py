# -*- coding: utf-8 -*-
from dmanage._compat import HAS_PYRO5

_URI_REGISTERED = False

# Defined at module level so both rstrata._client and _server can import
# the exact same class identity without triggering Pyro5 registration.
URIHook = type("URIHook", (str,), {})


def uri_to_dict(uri):
    return {"__class__": "URIDict", "uri": str(uri)}


def register_uri_serializers():
    """Register URIHook -> ProxyWrap hooks (used only by rstrata)."""
    global _URI_REGISTERED
    if _URI_REGISTERED or not HAS_PYRO5:
        return

    import Pyro5.api
    from dmanage.rstrata._client import ProxyWrap

    def dict_to_uri(classname, d):
        return ProxyWrap(str(d["uri"]))

    Pyro5.api.register_class_to_dict(URIHook, uri_to_dict)
    Pyro5.api.register_dict_to_class("URIDict", dict_to_uri)

    _URI_REGISTERED = True


def register_serializers():
    """Single entry point for rstrata: registers core, dispatch, and URI hooks."""
    from dmanage.utils.serializers import register_core_serializers
    # from dmanage.dispatch._serializers import register_pretty_serializers

    register_core_serializers()
    # register_pretty_serializers()
    register_uri_serializers()