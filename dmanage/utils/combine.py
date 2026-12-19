# -*- coding: utf-8 -*-

import itertools
from dmanage._compat import pd
from dmanage.utils import objinfo
from dmanage.utils.fancyobj import PrettyDict,PrettyList

__all__ = ["combine_dicts", "decombine_dicts", "combine_dfs","make_param_grid"]
def combine_dicts(dictList):
    outDict = {}
    for dictionary in dictList:
        for key, value in dictionary.items():
            v_new = value if isinstance(value, list) else [value]
            v_old = outDict.get(key, [])
            v_old = v_old if isinstance(v_old, list) else [v_old]
            outDict[key] = v_old + v_new
    return outDict


def decombine_dicts(dictionary):
    n = len(next(iter(dictionary.values())))
    out = [dict() for _ in range(n)]

    for key, values in dictionary.items():
        for i, v in enumerate(values):
            out[i][key] = v
    return out

def combine_dfs(dfList,tagVars=None,axis=1):
    """
    combine dicts. right now it is untested with MultiIndex
    """
    if not objinfo.is_container(dfList) or len(dfList) < 2:
        return dfList
    # make a check here
    #df0 = dfList[0]
    # df1 = dfList[1]
    
    if tagVars is None:
        tagVars = {None:range(0,len(dfList[0].columns))}
        
    base_index = pd.MultiIndex.from_arrays( list(tagVars.values()), names=list(tagVars.keys()))

    if axis == 0:
        iNames = list(tagVars.keys()) + list(dfList[0].index.names)
        index = pd.MultiIndex.from_tuples([(*vals, col) for vals in base_index for col in dfList[0].columns],names=iNames)
        df = pd.concat(dfList,axis=0)
        df.index = index
    elif axis == 1:
        iNames = list(tagVars.keys()) + list(dfList[0].columns.names)
        index = pd.MultiIndex.from_tuples([(*vals, col) for vals in base_index for col in dfList[0].columns],names=iNames)
        df = pd.concat(dfList,axis=1)
        df.columns = index

    return df

def make_param_grid(sweep_params,pretty=False):
    """Generate all combinations of parameters from a dict of iterables."""
    keys = list(sweep_params.keys())
    # Wrap single scalar values in a list so you can mix fixed & swept params
    values = [
        v if isinstance(v, (list, tuple, set)) else [v]
        for v in sweep_params.values()
    ]
    if pretty:
        # return PrettyList(PrettyDict(zip(keys, combo)) for combo in itertools.product(*values))
        return PrettyList(dict(zip(keys, combo)) for combo in itertools.product(*values))
    else:
        return [dict(zip(keys, combo)) for combo in itertools.product(*values)]

if __name__ == "__main__":
        
    sweepVar = {'sweepVarName':[100,200]}
    
    df0 = pd.DataFrame([[0,0],[1,1]],index=['first','second'],columns=['col1','col2'])
    df0.columns.name = 'columns'
    df0.index.name = 'index'
    df1 = pd.DataFrame([[2,2],[3,3]],index=['first','second'],columns=['col1','col2'])
    df1.columns.name = 'columns'
    df1.index.name = 'index'
    dfs = [df0,df1]
    
    # iNames = list(sweepVar.keys()) + list(df0.columns.names)
    # index = pd.MultiIndex.from_product([range(0,2),dfs[0].columns])
    # df = pd.concat(dfs,axis=1)
    # df.columns = index
    
    df = combine_dfs(dfs,var=sweepVar,axis=0)
    print(df)


