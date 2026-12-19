
''' Example configuration file for dmanage.remote.rpc features'''

import Pyro5
import sys
from pathlib import Path
import dmanage.config
sys.path.insert(0, str(Path(__file__).parent.resolve()))
from strata_objects import Parent,MyDataGroup,MyDataUnit,MyNewDataGroup,MyNewDataUnit,MySuperGroup

ONLY_EXPOSED = False
Pyro5.api.config.PICKLE_ENABLE = True  # Enabling pickle is a massive security risk
Pyro5.api.config.SERIALIZER = "serpent"# serpent,json?,pickle,dill
dmanage.config.PARALLEL_BACKEND = "multiprocessing" # This is the local serializer used in multiprocessing, safe!
dmanage.config.PARALLEL_START_METHOD = "fork" # this is faster but can cause issues with threading

EXPOSED_OBJECTS = {
    "Parent":Parent,
    "MySuperGroup":MySuperGroup,
    "MyDataGroup":MyDataGroup,
    "MyDataUnit":MyDataUnit,
    "MyNewDataGroup":MyNewDataGroup,
    "MyNewDataUnit":MyNewDataUnit,
    }

