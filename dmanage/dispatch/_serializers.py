# -*- coding: utf-8 -*-
from dmanage._compat import HAS_PYRO5

_PRETTY_REGISTERED = False


def dispatch_dict_to_dict(obj):
    return {
        "__class__": "DispatchDict",
        "data": dict(obj),
        "headers": list(obj.headers),
        "max_line_len": obj.max_line_len,
        "maxcolwidths": obj.maxcolwidths,
        # Note: tablefmt=horizontal_only is a tabulate TableFormat object,
        # which isn't directly serializable by Serpent. Omit or handle separately
        # if you ever change it from the default.
    }


def dict_to_dispatch_dict(classname, d):
    import Pyro5.api
    import Pyro5.serializers
    from dmanage.dispatch._job import DispatchDict

    serializer = Pyro5.serializers.serializers[Pyro5.api.config.SERIALIZER]
    data = serializer.recreate_classes(d["data"])
    pd_obj = DispatchDict(data, headers=tuple(d["headers"]))
    pd_obj.max_line_len = d["max_line_len"]
    pd_obj.maxcolwidths = d["maxcolwidths"]
    return pd_obj


def dispatch_list_to_dict(obj):
    return {
        "__class__": "DispatchList",
        "items": list(obj),
        "separator": obj.separator,
    }


def dict_to_dispatch_list(classname, d):
    import Pyro5.api
    import Pyro5.serializers
    from dmanage.dispatch._job import DispatchList

    serializer = Pyro5.serializers.serializers[Pyro5.api.config.SERIALIZER]
    items = serializer.recreate_classes(d["items"])
    return DispatchList(items, separator=d["separator"])


def register_dispatch_serializers():
    """Register DispatchDict and DispatchList hooks (used by dispatch and rstrata)."""
    global _PRETTY_REGISTERED
    if _PRETTY_REGISTERED or not HAS_PYRO5:
        return

    import Pyro5.api
    from dmanage.dispatch._job import DispatchDict, DispatchList

    Pyro5.api.register_class_to_dict(DispatchDict, dispatch_dict_to_dict)
    Pyro5.api.register_dict_to_class("DispatchDict", dict_to_dispatch_dict)
    Pyro5.api.register_class_to_dict(DispatchList, dispatch_list_to_dict)
    Pyro5.api.register_dict_to_class("DispatchList", dict_to_dispatch_list)

    _PRETTY_REGISTERED = True


def register_serializers():
    """Single entry point for dispatch: registers core and dispatch hooks."""
    from dmanage.utils.serializers import register_core_serializers

    register_core_serializers()
    register_dispatch_serializers()