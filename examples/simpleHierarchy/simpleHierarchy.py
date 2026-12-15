# -*- coding: utf-8 -*-
import pandas as pd
import numpy as np
import shutil
import os
import matplotlib.pyplot as plt
from pathlib import Path
import time

from dmanage.strata import make_data_group,groupwrap, DataUnit
from dmanage.meta import metastring
from dmanage.ops.backends.pandas import plot


def generate_data(saveloc):
    """Generate example data for the project
    This generates 10 csv files with time and voltage columns. Each file is
    tagged with a metastring, the input voltage is labeled in the filename
    
    Parameters
    ----------
    saveLoc : string
        path to save the data.
    """
    
    # waveform parameters
    f = 1e3                       # frequency
    T = 1/f                       # Period
    t = np.linspace(0,10*T,1000)  # time vector, 10 periods
    gain = 2                      # gain of the circuit (Vout/Vin)
    
    
    # delete the contents of the folder if it exists
    if os.path.exists(saveloc):
        shutil.rmtree(saveloc)  # this command fails if directory doesnt exist
    # create the save directory if it doesn't exist
    if not os.path.exists(saveloc):
        os.makedirs(saveloc)    # this command fails if the directory exists already
        
    Vins = np.linspace(1,10,10)
    for Vin in Vins:
        Vnew = Vin*np.sqrt(2)*gain*np.sin(2*np.pi*f*t)       # output voltage
        
        # save waveform
        savename = 'waveform_Vin-%0.1f.csv'%Vin   # save name defining Vin by the dmanage naming convention
        data = np.stack([t,Vnew]).T   # combine t and V into one 2D array, first col is t and second is V
        waveform = pd.DataFrame(data,columns=['Time','Voltage'])   # create pandas dataframe
        waveform.to_csv(saveloc+savename,index=False)              # save to a file
    return 

class DataFile(DataUnit):
    """
    This is where the waveform processing arrays live. The waveform is the only
    component of the DataUnit, so this implementation uses no components for simplicity.
    The @groupwrap decorators flag the method for DataGroup method wrapping. These
    arrays will be overriden in the DataGroup class for steping through each dataUnit.
    """
    unitType = "file"
    def __init__(self,filepath):
        self.dataUnit = filepath
        self.baseDir = os.path.join(os.path.dirname(filepath),'')
        self.resultDir = self.baseDir + 'processed/'
    
    @classmethod
    def is_valid(cls,path):
        """returns bool if the file is a valid data file. 
        The '.csv' extension test could be more robust.
        """
        return ('.csv' in path)
    
    def savetag(self):
        """extract the metastring from the filename
        """
        filename = Path(self.dataUnit).stem
        return filename.split('_')[-1]
    
    @groupwrap()
    def read_waveform(self):
        df = pd.read_csv(self.dataUnit)
        df = df.set_index('Time')
        return df
    
    def parse_filename(self):
        """returns a dict of the 'Vin' and its value pair
        This utilizes the `dmanage.meta.metastring.parse` function
        no `groupwrap` here because metastring.parse can take a list as an input
        This function will manually be overridden in the DataDirectory
        """
        return metastring.parse(self.dataUnit, 'Vin')
        
    @groupwrap()
    def get_waveform_rms(self):
        df = self.read_waveform()
        return np.sqrt((df['Voltage']**2).mean())
    
    @groupwrap("plot")  
    def plot_waveform(self,savename,saveloc=None,fig=1):
        """Plots and saves the waveform with metadata attached to filename.
        The kind="plot" indicates the type of wrap it is; allows parallel plotting.
        It changes the matplotlib backend to "agg" (headless) and each core 
        gets it's own figure, allowing consistent, glitch-free parallel plotting.
        
        Parameters
        ----------
        savename : string
            This is the basename of the save string, the extension and a metastring 
            will be added.
        saveloc : string, optional
            the location to save the plots. If None is used, the save location will be 
            in self.resultDir. The default is None.
        fig : int, matplotlib fig
            specifies which figure to plot in. The groupwrap of kind="plot 
            requires argument `fig` and it must be used in the plot command to 
            support parrallel plotting (each core plots in it's own figure).
        """
        if saveloc is None:
           saveloc = self.resultDir
        if not os.path.exists(saveloc):
           os.makedirs(saveloc)
        savetag = "_" + self.savetag()
        df = self.read_waveform()
        fig,ax = plot.plot1d(df, fig=fig)
        savename = savename + savetag + '.' + plot.Defs.saveType
        fig.savefig(saveloc + savename, bbox_inches='tight', format=plot.Defs.saveType)

DataDir = make_data_group(DataFile)
class DataDirectory(DataDir):
    def parse_filename(self):
        """overrides the DataUnit method with one that can step through the dataUnits
        """
        return metastring.parse(self.dataUnits, 'Vin')
    
    def plot_waveform(self,savename,saveloc=None,fig=1,**kwargs):
        """overrides groupwraped `plot_waveform`
        This override is not required; however it is used to show the use of super().
        This override provides terminal status output and method execution time.
        Without the override the function would work identically but without the terminal output.
        """
        startTime = time.time()
        print("Plotting Waveforms...",end='')
        super().plot_waveform(savename,saveloc,fig,**kwargs)
        execTime = time.time() - startTime 
        print(f"Done in {execTime:0.2f} seconds")


if __name__ == "__main__":
    # file inputs
    dataLoc = './test_data/'           # save location
    dataFile = 'waveform_Vin-1.0.csv'
    generate_data(dataLoc)             # generate data
    
    ## process the data
    D = DataFile(dataLoc+dataFile)
    D.plot_waveform(savename="DataFileWaveform")  # plot one waveform to test
    
    DD = DataDirectory(dataLoc)
    
    # read the input and output rms voltages
    Vrms = np.array(DD.get_waveform_rms())
    Vin = DD.parse_filename().iloc[:,0].to_numpy()
    
    # Plot the sweep result
    fig = plt.figure(1, figsize=(8,3),clear=True)
    ax = fig.subplots(nrows=1,ncols=1)
    ax.plot(Vin,Vrms)
    ax.grid()
    ax.set(xlabel=r"$V_{in}~\text{[V]}$",
           ylabel=r"$V_{rms}~ \text{[V]}$") # Latex format labels
    
    # plot and save all the waveforms
    DD.plot_waveform('waveform',fig=2,nc=1)
    
    
    
    
    
    
    
    
    
    
    