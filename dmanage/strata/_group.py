#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Created on Mon May 10 16:14:34 2021
SweepDir
@author: marcus
"""
import time
import weakref
import os
import inspect
from dmanage._compat import pd
import natsort
import functools
import matplotlib as mpl
import sys
from pathlib import Path
from contextlib import nullcontext
import dmanage.utils.objinfo as objinfo
import dmanage.utils.combine as combine
from dmanage.parallel import parallelize_iterator_method, parallelize_looped_method

from dmanage.strata import helpers

__all__ = ["make_data_group", "DataGroup"]

# This  wrap scans and passes groupwrap params up to supergroups
def make_data_group(base):
    bases = (base, DataGroup) if issubclass(base, DataGroup) else (DataGroup, base)
    class_attrs = {"child_type": base}

    # Map method_name -> original @groupwrap function across the MRO
    wrapped_meta = {}
    for cls in reversed(base.__mro__):
        if cls is DataGroup or cls is object:
            continue
        for name, val in cls.__dict__.items():
            if hasattr(val, "_override"):
                wrapped_meta[name] = val
            elif isinstance(val, _GroupMethodDescriptor):
                wrapped_meta[name] = val.unit_func

    for method_name, base_func in wrapped_meta.items():
        target_func = getattr(base, method_name)
        if not hasattr(target_func, "_override"):
            target_func._override = getattr(base_func, "_override", None)
            target_func._level = getattr(base_func, "_level", None)
            target_func._kwargs = getattr(base_func, "_kwargs", {})
        class_attrs[method_name] = _GroupMethodDescriptor(target_func, method_name)

    return type(f"{base.__name__}DataGroup", bases, class_attrs)

# # This is a simple wrap that does NOT scan and pass groupwrap params up to supergroups
# def make_data_group(base):
#     bases = (base, DataGroup) if issubclass(base, DataGroup) else (DataGroup, base)
#     class_attrs = {"child_type": base}

#     for method_name, method in inspect.getmembers(base, predicate=inspect.isfunction):
#         if hasattr(method, "_override"):
#             class_attrs[method_name] = _GroupMethodDescriptor(method, method_name)

#     return type(f"{base.__name__}DataGroup", bases, class_attrs)

class DataGroup():
    """ opens a sweep data directory containing VSim data directories for common analysis I use. 
    
    Plotting relevant histories, plotting electrons, sweep data, etc.
    Can generate a data management lookup spreadsheet to visualize the available data directories
    
    """
    
    def __init__(self, baseDir, nc=1,testN=10,*args,**kwargs):
        """
        

        Parameters
        ----------
        baseDir : string 
            path to the data directory.
        nc : int, optional
            number of cores to search the directories for valid folders. The default is 1.

        Raises
        ------
        Exception
            DESCRIPTION.

        Returns
        -------
        None.

        """
        # NEEDS STANDARD NAME FOR ATTRIBUTES, not sweepDir, and deal with baseDir for both Unit and Group???
        # attributes
        
        baseDir = os.path.join(baseDir,'')
        self.baseDir = baseDir
        self.processedDir = 'processed/'
        self.resDir = os.path.join(self.baseDir,self.processedDir)
        self.sweepResDir = os.path.join(self.resDir,'sweep/')
        self.baseNameDepth=3
        # sweep data directories
        #print('Opening %s...'%baseDir, end = ' ')
        #startTime = time.time()
        self.ignoreDirs = [self.processedDir]
        unitType = get_parent_attr(self, 'unitType')
        if not unitType:
            raise TypeError("DataGroup must have parent with a attribute 'unitType' defined as either 'file', 'dir', or 'test'")
        if unitType == 'testFile':
            self.dataUnits = ['file-%02.d.test'%value for value in range(0,testN)]
        elif unitType == 'testDir':
            self.dataUnits = ['dir-%02.d'%value for value in range(0,testN)]
        elif unitType in ['dir','file']:
            self.dataUnits = self.get_dunits(baseDir)
        else:
            raise Exception('Invalid unitType')
        
            
        if len(self.dataUnits) == 0: raise Exception("There are no Data Units in '%s'" % self.baseDir)
        self.dataUnits = natsort.natsorted(self.dataUnits)
        # open one data directory to load any relevant DataUnit info
        super().__init__( os.path.join(baseDir, self.dataUnits[0]),*args,**kwargs)
        #self.baseDir = os.path.join(baseDir,'')   # overwrite baseDir again,
        self.init_args = args
        self.init_kwargs = kwargs
        self._wrap_methods()
        self._unit_state = {}   # to store unit states for subsequent calls
        #executionTime = time.time()-startTime
        #print('Done in %0.3f Seconds'%executionTime)

    # @classmethod
    # def is_valid(cls, path):
    #     path = Path(path)
        
    #     # Automatically walk down the MRO from top (subclass) to bottom (base)
    #     for base in cls.__mro__:
    #         # If this class in the MRO defines its own 'is_valid' 
    #         # and it's not DataGroup itself...
    #         if 'is_valid' in base.__dict__ and base is not DataGroup:
    #             # Call it directly as a function, passing cls and path
    #             if not base.is_valid(path):
    #                 return False
                    
    #     return True

    @staticmethod
    def inheritance_level():
        """qualifier to determine the hierarchy level for wrapping arrays
        no self input parameter because calling it like below gives error:
        base = self.__class__
        level = base.inheritance_level()

        """
        return 'DG'
    
    def _wrap_methods(self):
        """Scan all attributes and wrap arrays of component objects and self arrays"""
        for attr_name, attr_value in vars(self).items():
            if attr_name.startswith("_"):
                continue  # skip internal attributes
            # Detect component-like objects (skip classes, numbers, etc.)
            if inspect.isclass(attr_value) or objinfo.is_literal(attr_value) or objinfo.is_pandas(attr_value):
                continue
            self._wrap_target_methods(attr_value, comp_name=attr_name)
        # self._wrap_target_methods(self, comp_name=None)
        
    def _wrap_target_methods(self,target,comp_name=None):
        # Wrap all public arrays of the component
        for method_name, method in inspect.getmembers(target, predicate=inspect.isroutine):
            # if method_name.startswith("_"):
            #     continue  # skip private arrays?
            if not hasattr(method, "_override"):
                continue  # skip arrays without '_override' attribute
            # if method._override == 'default': # ??? Apply the correct wrapper
            wrapped = make_wrapper(self,comp_name or "self", method_name,self.init_args,self.init_kwargs)
            
            # types.MethodType() includes self in the method call, or something like that
            setattr(target, method_name, wrapped)
    
    def clear_unit_state(self, attrs=None):
        """Free cached DataUnit attributes (all, or specific attribute names)."""
        if attrs is None:
            self._unit_state.clear()
            return
        for state in self._unit_state.values():
            for attr in attrs:
                state.pop(attr, None)
                
    def get_DataUnit(self,dataUnit=0,args=(),kwargs={}):
        base = getattr(self, 'child_type', None)
        if isinstance(dataUnit,int):
            dataUnit = Path(os.path.join(self.baseDir,self.dataUnits[dataUnit]))
        elif isinstance(dataUnit,(str,Path)):
            dataUnit = Path(dataUnit)
        else:
            raise TypeError("'dataUnit' must be int or path-like.")
        
        if Path(self.baseDir) not in dataUnit.parents:
            dataUnit = os.path.join(self.baseDir,dataUnit)
        
        du = base(dataUnit,*args,**kwargs)
        
        # check if proxy and Pyroize, PyroFactory will add _create_pyro_uri 
        # method and _pyroDaemon attribute
        if hasattr(self,'_pyroDaemon'):
            className = self.__class__.__name__
            uriKey = str(dataUnit)
            uriKey = uriKey.replace(self.baseDir,'')
            uriKey = f"{className}[uriKey]"  # the human readable key shows which group created this
            uri = self._create_pyro_uri(du, uriKey)
            # proxy = self._create_pyro_proxy(du)
            return uri
        else:
            return du

    def _get_dunits(self, candidates, baseDir):
        """
        Processor: Filters candidates based on validity and ignore lists.
        """
        valid_units = []
        base_path = Path(baseDir)
        
        is_valid_func = get_parent_attr(self, 'is_valid')
        unitType = get_parent_attr(self, 'unitType')
    
    
        for item in candidates:
            item_path = Path(item)
            
            # 1. Skip if any part of the path is in ignoreDirs
            if any(part in self.ignoreDirs for part in item_path.parts):
                continue
    
            # 2. Run your application-specific validation
            # super is used rather than self.is_valid(item) here so one can use groups of groups, possibly
            if is_valid_func(item):
                try:
                    # Calculate relative path reliably
                    rel_path = item_path.relative_to(base_path)
                    
                    # Format directories with trailing slash if requested
                    if unitType == 'dir':
                        output = str(rel_path) + os.sep
                    else:
                        output = str(rel_path)
                    
                    valid_units.append(output)
                except ValueError:
                    # Handle cases where item is not under baseDir
                    continue
                    
        return valid_units
    
    def get_dunits(self, baseDir=None, nc=1):
        """
        Orchestrator: Gathers candidates and triggers parallel processing.
        """
        if baseDir is None:
            baseDir = self.baseDir
        
        # Prepare the parallel wrapper
        get_dunits_wrapper = parallelize_looped_method(self._get_dunits, ncPass=False)
    
        candidates = []
        unitType = get_parent_attr(self, 'unitType')
        # Efficiently collect only what is needed based on unitType
        for root, dirs, files in os.walk(baseDir, followlinks=True):
            if unitType == 'dir':
                candidates.append(root)
            elif unitType == 'file':
                for f in files:
                    candidates.append(os.path.join(root, f))
            else:
                # Handle 'both' or custom logic if needed
                candidates.append(root)
                for f in files:
                    candidates.append(os.path.join(root, f))
    
        # Chunk the candidates and process in parallel
        return get_dunits_wrapper(candidates, baseDir,nc=nc)
            
    # this is here mainly for testing?? The user may want to pickle dataGroups, but for strata testing we dont? 
    def __getstate__(self):
        raise TypeError("Datagroup should not be pickled. Parallelism should only pickle DataUnit")
        
    def __reduce__(self):
        raise TypeError("DataGroup should not be pickled. Parallelism should only pickle DataUnit.")

    def __reduce_ex__(self, protocol):
        raise TypeError("DataGroup should not be pickled. Parallelism should only pickle DataUnit.")
            
######################
##   Wrapper funcs
######################


class _GroupMethodDescriptor:
    def __init__(self, unit_func, method_name):
        self.unit_func = unit_func
        self.method_name = method_name
        functools.update_wrapper(self, unit_func)

    def __get__(self, instance, owner=None):
        if instance is None:
            return self.unit_func

        cache = instance.__dict__.setdefault("_method_wrappers", {})
        if self.method_name not in cache:
            cache[self.method_name] = make_wrapper(
                instance,
                "self",
                self.method_name,
                getattr(instance, "init_args", ()),
                getattr(instance, "init_kwargs", {}),
                func=self.unit_func,
            )
        return cache[self.method_name]


class make_wrapper:
    def __init__(self, instance, component_name, method_name, init_args, init_kwargs, func=None):
        """
        For use with DataGroup objects to wrap DataUnit methods with parallel for loop
        This should never pickle the calling DataGroup objects. The DataGroup or DataGroup Component
        instance is stored here, but is removed during a call before pickling.
        If this causes problems, remove the ``self._instance_ref``. The instance ref
        is stored so instance attributes can be passed to the DataUnit instantiation.
        
        """
        #### copy func characteristics to wrapper
        if func is None:
            func = get_component_method(instance, component_name, method_name)

        functools.update_wrapper(self, func)
        del self.__wrapped__   # delete actual function to remove DataGroup connection. no pickling groups!!!
        
        #### add the correct sig to this method
        # sig = inspect.signature(func)  
        sig = helpers.enable_override(func, instance)
        # Strip 'self' if func was unbound when inspected
        params = list(sig.parameters.values())
        if params and params[0].name == 'self':
            sig = sig.replace(parameters=params[1:])
            
        self.originalSig = sig       # original signature used with method call, useful for override kind hook
            
        new_param = inspect.Parameter('dataUnit', inspect.Parameter.POSITIONAL_OR_KEYWORD)
        new_params = [new_param] + list(sig.parameters.values())
        new_sig = sig.replace(parameters=new_params)
        self.__signature__ = new_sig # allows signature to be called on self and return proper inputs
        
        self._instance_ref = weakref.ref(instance)
        
        #### setup parameters
        self.init_args = init_args
        self.init_kwargs = init_kwargs
        self.dataUnits = [os.path.join(instance.baseDir,dataUnit) for dataUnit in instance.dataUnits]
        self.base = getattr(instance, 'child_type', None) # get_base(instance,iLevel='du')
        self.component_name = component_name
        self.method_name = method_name
        self.orKind = getattr(func,'_override',None)
        self.orLevel = getattr(func,'_level',None)
        
        # .copy() prevents .pop() from mutating func._kwargs for future DataGroup instances. NEEDED?
        self.orArgs = getattr(func, '_kwargs', {}).copy()
        self.orAttrsList = self.orArgs.pop('orAttrs', [])
        self.orAttrs = {}
        
        # unit attributes to store for subsequent calls
        self.saveAttrs = self.orArgs.pop('saveAttrs', None)   # None, '*', or ['attr1', ...]
        self.loadAttrs = self.orArgs.pop('loadAttrs', True)   # True/False
    
    def _extract_state(self, du):
        """Extract requested attributes from the DataUnit to send back to DataGroup."""
        if not self.saveAttrs:
            return None
        if self.saveAttrs == '*':
            return {
                k: v for k, v in vars(du).items()
                if not k.startswith('_')
            }
        return {
            attr: getattr(du, attr)
            for attr in self.saveAttrs
            if hasattr(du, attr)
        }    
    
    def _refresh_orAttrs(self):
        """Fetch current Group attributes at call-time in the main process."""
        instance = self._instance_ref() if self._instance_ref else None
        if instance is None:
            return
        self.orAttrs = {
            attr: getattr(instance, attr)
            for attr in self.orAttrsList
            if hasattr(instance, attr)
        }
    
    def _on_method_call(self, dataUnit, *args, **kwargs):
        """iteration method: loads DU and returns result of the component method"""
        
        # Unpack per-unit cached unit state if passed as a tuple
        if isinstance(dataUnit, tuple):
            dataUnit, cached_attrs = dataUnit
        else:
            cached_attrs = None
        
        bound = self.originalSig.bind(*args, **kwargs)
        du = self.base(dataUnit, *self.init_args, **self.init_kwargs)
        
        # Restore previous DataUnit state
        if cached_attrs:
            du.set_orAttrs("self",cached_attrs)
        
        # override with group attributes
        du.set_orAttrs(self.component_name, self.orAttrs)
        
        du_func = get_component_method(du, self.component_name, self.method_name)
        # print(du_func)
        # Pre-call hooks
        is_plot = self.orKind and 'plot' in self.orKind.lower()

        if is_plot:
            bound.arguments['fig'] = os.getpid()
        
        # method call
        result = du_func(*bound.args, **bound.kwargs) if du_func is not None else None
        
        # Post-call hooks
        if is_plot:
            time.sleep(0.05)  # Yields GIL/thread so Spyder can catch Ctrl+C
            
        # Return extracted state alongside the result if saving is enabled
        if self.saveAttrs:
            return result, self._extract_state(du)
        return result

    
    def __call__(self, *args, **kwargs):
        # 1. Snapshot live Group attributes while _instance_ref is still attached
        self._refresh_orAttrs()
        ncPass = kwargs.pop('ncPass', False)
        
        # load unit state
        instance = self._instance_ref() if self._instance_ref else None
        unit_state_store = instance._unit_state if instance is not None else {}
        
        if self.loadAttrs and unit_state_store:
            items = [(du_path, unit_state_store.get(du_path)) for du_path in self.dataUnits]
        else:
            items = self.dataUnits
        
        if 'plot' in self.orKind.lower():
            backend = mpl.get_backend()
            mpl.use('agg')

        # Temporarily detach _instance_ref so update_wrapper/pickle never see it
        ref = self.__dict__.pop('_instance_ref', None)
        try:
            method = parallelize_iterator_method(
                self._on_method_call, ncPass=ncPass, bind_func=self
            )
            raw_results = method(items, *args, **kwargs)
        finally:
            if ref is not None:
                self._instance_ref = ref
            if 'plot' in self.orKind.lower():
                mpl.use(backend)
        
        if self.saveAttrs:
            results = []
            for du_path, (res, new_state) in zip(self.dataUnits, raw_results):
                results.append(res)
                if new_state:
                    unit_state_store.setdefault(du_path, {}).update(new_state)
        else:
            results = raw_results
            
        if self.orKind == 'DataFrame':
            results = pd.concat(results, **self.orArgs)
        elif self.orKind == 'dict':
            results = combine.combine_dicts(results)

        return results
    
###########################
##     Helper funcs
#############################

def get_base(instance,iLevel='du'):
    #super(instance,instance).__init__()
    
    # step through inheretanceLevels
    base = instance.__class__
    level = base.inheritance_level()
    while not (level.lower() == iLevel.lower()):
        if len(base.__bases__) < 1:
            raise Exception("Inheritance chain does not include level '%s'"%level)
        for b in base.__bases__:
            base = b
            level = base.inheritance_level()
            if (level.lower() == iLevel.lower()):
                break
        # base = base.__bases__[0]
        # level = base.inheritance_level()
    return base

# def get_component_method(obj,component_name, method_name):
#     if component_name == 'self':
#         # the "component" is actually self
#         component = obj
#     else: 
#         #The method is within a component
#         component = getattr(obj,component_name,None)
#     if component is not None:
#         func = getattr(component,method_name,None)
#     else:
#         func=None
#     return func

def get_component_method(instance, component_name, method_name):
    target = instance if component_name in (None, "self") else getattr(instance, component_name)
    return getattr(target, method_name, None)

def get_parent_attr(obj, method_name):
    # Skip the first element [1:] so we don't grab the runtime class itself
    for cls in type(obj).__mro__[1:]:
        method = getattr(cls, method_name, None)
        # Make sure we actually found a *different* attribute definition 
        # (i.e. it's defined on this ancestor class, not just inherited)
        if method and method_name in cls.__dict__:
            return method
    return None
