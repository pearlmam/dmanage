# -*- coding: utf-8 -*-
import numpy as np
import pandas as pd
# from matplotlib import pyplot as plt
import os
import time
from dmanage.ops.dfmethods import plot
from dmanage.parallel import parallelize_iterator_method
from dmanage.strata import make_data_unit, make_data_group, groupwrap, plot_override, helpers,DataUnit
from dmanage.meta import metastring

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.resolve()))
'''
Use for debug,
print(f"module load: {time.time()}") 

on rpc, DG, parallel_method calls with ncPass=True, this print shows 
whether the module is loaded with every call 
'''
def iteration_method(arg0):
    a = np.linspace(0,100,101)*arg0
    return a.mean().tolist()

class Component3:
    def func(self):
        return 'Component3 Func'

class Component2():
    """To test component of component"""
    def __init__(self):
        self.attr = 'Component2 attribute'
        
    def func(self):
        return 'Component2 Func'
    
    # @Pyro5.api.expose
    @groupwrap()
    def func_override(self):
        return 'Component2 Func overriden'

class Component1():
    """To test component"""
    def __init__(self):
        self.attr = 'Component1 attribute'
        self.Comp = Component2()
        self.toOverride = "Unit Component1"
    
    def func(self):
        return 'Component1 Func'
    
    # @Pyro5.api.expose
    @groupwrap()
    def func_override(self):
        return 'Component1 Func overriden'
    
    @groupwrap()
    def parallel_method(self,arg0,nc=1):
        #print("nc=%d"%nc)
        func = parallelize_iterator_method(iteration_method)
        return func(arg0,nc=nc)
    
    @groupwrap(orAttrs=["toOverride"])
    def pass_orAttrs(self):
       return getattr(self,"toOverride","FAIL")
   
    @groupwrap()
    def do_not_pass_orAttrs(self):
       return getattr(self,"toOverride","FAIL")

# to test group components
class ComponentUnit(DataUnit):
    unitType='testFile'
    @groupwrap()
    def func(self):
        return self.dataUnit
    
componentGroup = make_data_group(ComponentUnit)
class ComponentGroup(componentGroup):
    unitType='testDir'
    pass

class Parent():
    """To test inherited arrays"""
    def __init__(self,*args,**kwargs):
        self.parentAttr = 'Parent attribute'
    
    def parent_func(self):
        return 'Parent Func'
    
    @groupwrap()
    def parent_func_override(self):
        return 'Parent Func overriden'

# dataUnit = make_data_unit(Parent)
class MyDataUnit(DataUnit,Parent):
    """Class to share and proxy"""
    unitType='testFile'
    def __init__(self,dataPath='file-00.test'):
        super().__init__(dataPath)
        self.Comp = Component1() 
        self.CompGroup = ComponentGroup(Path(dataPath)/'subGroup')
        self.resDir = './data/'
        self.toOverride = "Unit"
        self.persistent_var = 0
        self.volatile_var = 0
        
    def is_valid(self):
        return '.test' in self.dataPath
    
    @groupwrap()
    def parallel_method(self,arg0,nc=1):
        # this method can cause issues rpc, DG calls with ncPass=True 
        #print("nc=%d"%nc)
        func = parallelize_iterator_method(iteration_method)
        result = func(arg0,nc=nc)
        return result
    
    @groupwrap('plot')
    def plot(self,saveloc=None,fig=1):
        if saveloc is None:
            saveloc = './data/'
        DF = self.gen_DataFrame(variant=1,size=100)
        fig,ax = plot.plot1d(DF, fig=fig)
        savename = 'testplot'
        savetag = self.gen_tag()
        os.makedirs(saveloc,exist_ok=True)
        fig.savefig('%s%s_%s.png'%(saveloc,savename,savetag))
        return fig,ax
    
    @groupwrap('savePlot')  # this enables helper.save_plot use with groups
    def plot2(self,fig=1,*args,**kwargs):
        DF = self.gen_DataFrame(variant=1,size=100)
        fig,ax = plot.plot1d(DF, fig=fig)
        helpers.savePlot(self, fig, args, kwargs)
        return fig,ax
    
    @plot_override   # doesnt work well with dataGroups, it looses the looperize wrap...
    def plot3(self,fig=1,*args,**kwargs):
        DF = self.gen_DataFrame(variant=1,size=100)
        fig,ax = plot.plot1d(DF, fig=fig)
        return fig,ax
    
    def no_groupwrap(self):
        return "Not Wrapped"
    
    def gen_tag(self,tagVars='file',format=None):
        tag = '%03i' % metastring.parse(self.dataUnit, checkVars=tagVars)[tagVars][0]
        return tag
    
    @groupwrap()
    def gen_DataFrame(self,variant=0,size=10):
        """To test DataFrame transfer"""
        if variant == 0:
            data = pd.DataFrame({'A':1.2,'B':["I'm a string '%d'"%x for x in range(size)],'C':True,'D':[x for x in range(size)]})
        elif variant == 1:
            index = np.linspace(0,100,size)
            values = index*2
            data = pd.DataFrame({'current':values},index=index)
            data.index.name = 'voltage'
        else: # variant == 2:
            # MultiIndex DataFrame
            time = np.linspace(0,100,size)
            x = np.linspace(0,1,size)
            X,T = np.meshgrid(x,time)
            voltage = -X**2+0.5+T
            data = pd.DataFrame(voltage,columns=x,index=time)
            data.columns.name = 'x'
            data.index.name = 'Time'
            data = data.stack()
            data.name = 'voltage'
            data = pd.DataFrame(data)
        return data
    
    @groupwrap()
    def gen_Series(self,variant=0,size=10):
        if variant == 0:
            data = pd.Series(np.linspace(0,10,size).tolist(),name='data')
            
        elif variant == 1:
            """To test Series transfer"""
            time = np.linspace(0,100,size)
            x = np.linspace(0,1,size)
            X,T = np.meshgrid(x,time)
            voltage = -X**2+0.5+T
            data = pd.DataFrame(voltage,columns=x,index=time)
            data.columns.name = 'x'
            data.index.name = 'Time'
            data = data.stack()
            data.name = 'voltage'
        else: # variant == 2:
            data = pd.Series(np.linspace(0,10,size).tolist())
            
        #data = pd.DataFrame(data)
        #print(data)
        return data
    
    @groupwrap()
    def gen_numpy(self,size=10):
        """Numpy should only work with dill and pickle serialization"""
        data = np.linspace(0,10,size)
        # data = {'A':data}
        return data
    
    @groupwrap()
    def _private_method(self):
        return 'Private Method'
    
    @groupwrap(orAttrs=["toOverride"])
    def pass_orAttrs(self):
       return getattr(self,"toOverride","FAIL")
    
    @groupwrap()
    def check_mro_super(self,):
        return "Unit"
    
    @groupwrap()
    def do_not_pass_orAttrs(self):
       return getattr(self,"toOverride","FAIL")
    
    @groupwrap(saveAttrs=["persistent_var"])
    def pass_unit_state(self,):
        self.persistent_var = self.persistent_var + 1
        self.volatile_var = self.volatile_var + 1
        return self.persistent_var,self.volatile_var
    
    def add_component(self):
        self.AddedComp = Component3()
        
    @groupwrap()
    def override_wrapped_in_group(self):
        return self.dataUnit
    
    @groupwrap()
    def override_unwrapped_in_group(self):
        return self.dataUnit
        
dataGroup = make_data_group(MyDataUnit)
class MyDataGroup(dataGroup):
    unitType='testDir'
    def __init__(self,baseDir,**kwargs):
        super().__init__(baseDir,**kwargs)
        self.toOverride = "Group"
        self.Comp.toOverride = "Group Component1"
    
    def is_valid(self):
        return 'dir-' in self.dataPath
    
    def access_private_method(self,nc=1):
        # should be wrapped
        return self._private_method(nc=nc)
    
    # NO override here to process sweep data
    def process_df_sweep(self):
        dfList = self.gen_DataFrame()
        # do something with all the data
        return True
    
    def check_mro_super(self,):
        results = super().check_mro_super() 
        return [result + "MODIFIED" for result in results]
    
    @groupwrap()
    def override_wrapped_in_group(self):
        results = super().override_wrapped_in_group()
        # print(f"{self}: {results}")
        return [result + "/DG" for result in results]
    
    def override_unwrapped_in_group(self):
        results = super().override_unwrapped_in_group()
        # print(f"{self}: {results}")
        # return [result + "/DG" for result in results]
        return [result + "/DG" for result in results]

SuperGroup = make_data_group(MyDataGroup)
class MySuperGroup(SuperGroup):
    unitType='testDir'
    def __init__(self,baseDir,**kwargs):
        super().__init__(baseDir,**kwargs)
        
    

# to test DataUnit sectioning
class UnitSection1(MyDataUnit):
    @groupwrap()
    def process_df(self):
        df = self.gen_DataFrame(1)
        newIndex = ['row %d'%i for i in range(0,len(df))]
        df.index = newIndex
        return df
    
class UnitSection2(MyDataUnit):
    @groupwrap()
    def process_series(self):
        series = self.gen_Series(1)
        newIndex = ['row %d'%i for i in range(0,len(series))]
        series.index = newIndex
        return series  
    
class MyNewDataUnit(UnitSection1,UnitSection2):
    unitType='testFile'
    pass

NewDataGroup = make_data_group(MyNewDataUnit)
class MyNewDataGroup(NewDataGroup):
    def __init__(self,baseDir,**kwargs):
        super().__init__(baseDir,**kwargs)

if __name__ == "__main__":
    
    pass
    # print(NDG.process_series(nc=1))
    
    
    
    