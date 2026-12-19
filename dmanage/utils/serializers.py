# -*- coding: utf-8 -*-
from pathlib import Path, PurePath
from dmanage._compat import HAS_PANDAS, HAS_PYRO5, pd

__all__ = [
    "register_core_serializers",
    "register_all_serializers",
]

_CORE_REGISTERED = False
_ORIENT = "tight"


# --- Path Hooks (converts Path -> str over RPC) ---
def path_to_dict(path_obj):
    return {"__class__": "PathStr", "path": str(path_obj)}


def dict_to_path_str(classname, d):
    return Path(d["path"])


# --- Pandas Hooks ---
def df_to_dict(df):
    return {"__class__": "DataFrameDict", "DataFrame": df.to_dict(orient=_ORIENT)}


def dict_to_df(classname, d):
    import Pyro5.api
    import Pyro5.serializers

    serializer = Pyro5.serializers.serializers[Pyro5.api.config.SERIALIZER]
    data = serializer.recreate_classes(d["DataFrame"])
    return pd.DataFrame.from_dict(data, orient=_ORIENT)


def series_to_dict(series):
    return {
        "__class__": "SeriesDict",
        "Series": series.to_frame().to_dict(orient=_ORIENT),
    }


def dict_to_series(classname, d):
    import Pyro5.api
    import Pyro5.serializers

    serializer = Pyro5.serializers.serializers[Pyro5.api.config.SERIALIZER]
    data = serializer.recreate_classes(d["Series"])
    return pd.DataFrame.from_dict(data, orient=_ORIENT).iloc[:, 0]


# --- Registration Functions ---
def register_core_serializers():
    """Register Path and Pandas hooks (used by both dispatch and rstrata)."""
    global _CORE_REGISTERED
    if _CORE_REGISTERED or not HAS_PYRO5:
        return

    import Pyro5.api

    Pyro5.api.config.SERIALIZER = "serpent"

    # Paths
    Pyro5.api.register_class_to_dict(PurePath, path_to_dict)
    Pyro5.api.register_class_to_dict(Path, path_to_dict)
    Pyro5.api.register_dict_to_class("PathStr", dict_to_path_str)

    # Pandas (only if installed)
    if HAS_PANDAS:
        Pyro5.api.register_class_to_dict(pd.core.frame.DataFrame, df_to_dict)
        Pyro5.api.register_dict_to_class("DataFrameDict", dict_to_df)
        Pyro5.api.register_class_to_dict(pd.core.frame.Series, series_to_dict)
        Pyro5.api.register_dict_to_class("SeriesDict", dict_to_series)

    _CORE_REGISTERED = True


def register_all_serializers():
    """Register all Pyro5 RPC hooks (core + dispatch + rstrata)."""
    from dmanage.dispatch._serializers import register_dispatch_serializers
    from dmanage.rstrata._serializers import register_uri_serializers

    register_core_serializers()
    register_dispatch_serializers()
    register_uri_serializers()