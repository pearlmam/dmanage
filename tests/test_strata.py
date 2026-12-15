#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pandas.testing import assert_frame_equal
import pytest
import os
from helpers.strata_objects import (
    Component1,
    Component2,
    Component3,
    ComponentGroup,
    MyDataGroup,
    MyDataUnit,
    Parent,
    MySuperGroup,
    MyNewDataUnit,
    MyNewDataGroup,
)

unitPath = "file-99.test"
groupPath = "groupDirectory"
superPath = "superDirectory"
testN = 10
kwargsDU = {"dataPath": unitPath}
kwargsDG = {"baseDir": groupPath, "testN": testN}
MAX_NC = min(4, os.cpu_count() or 1)

parent = Parent()
comp1 = Component1()
comp2 = Component2()
comp3 = Component3()
compGroup = ComponentGroup(unitPath +'/subGroup')

from dmanage.parallel import Pool # Adjust import to your dispatch module

def test_debug_start_method():
    p = Pool(1)
    print(f"\nACTIVE START METHOD: {p._ctx.get_start_method()}")
    p.close()
    p.join()


class TestAll:
    def test_dataUnit(self):
        DU = MyDataUnit(unitPath)
        DU.gen_DataFrame()
        assert DU.Comp.func() == comp1.func()
        assert DU.parent_func() == parent.parent_func()
        assert DU.Comp.Comp.func() == comp2.func()
        assert DU.CompGroup.func() == compGroup.func()

    def test_dataGroup(self):
        DU = MyDataUnit(unitPath)
        DG = MyDataGroup(groupPath, testN=testN)

        # DataFrame list comparison
        expected_dfs = [DU.gen_DataFrame()] * testN
        for resultDG, resultDU in zip(DG.gen_DataFrame(), expected_dfs):
            assert_frame_equal(resultDG, resultDU, check_names=False, check_dtype=False)

        assert DG.Comp.func() == DU.Comp.func()
        assert DG.Comp.func_override() == [DU.Comp.func_override()] * testN
        assert DG.parent_func() == DU.parent_func()
        assert DG.parent_func_override() == [DU.parent_func_override()] * testN

        # Parallel execution checks
        for resultDG, resultDU in zip(DG.gen_DataFrame(nc=MAX_NC), expected_dfs):
            assert_frame_equal(resultDG, resultDU, check_names=False, check_dtype=False)

        assert DG.Comp.func_override(nc=MAX_NC) == [DU.Comp.func_override()] * testN
        assert DG.parent_func_override(nc=MAX_NC) == [DU.parent_func_override()] * testN
        assert DG.access_private_method(nc=MAX_NC) == [DU._private_method()] * testN

        # Unwrapped component test, CURRENTLY NOT WORKING, TO DO
        with pytest.raises(AssertionError):
            assert DG.Comp.Comp.func_override() == [DU.Comp.Comp.func_override()] * testN

        assert DG.Comp.Comp.func() == DU.Comp.Comp.func()
        
        # pass override attributes
        assert DG.pass_orAttrs() != [DU.pass_orAttrs()] * testN
        assert DG.do_not_pass_orAttrs() == [DU.do_not_pass_orAttrs()] * testN
        
        assert DG.Comp.pass_orAttrs() != [DU.Comp.pass_orAttrs()] * testN
        assert DG.Comp.do_not_pass_orAttrs() == [DU.Comp.do_not_pass_orAttrs()] * testN
        
        # pass unit state attributes to subsequent calls
        per_var0 = DU.persistent_var
        vol_var0 = DU.volatile_var
        per_var1,vol_var1 = DU.pass_unit_state()
        per_var2,vol_var2 = DU.pass_unit_state()
        assert (per_var0 != per_var1) and (per_var1 != per_var2)
        assert (vol_var0 != vol_var1) and (vol_var1 != vol_var2)
        assert DG.pass_unit_state() == [(per_var1,vol_var1)] * testN
        assert DG.pass_unit_state() == [(per_var2,vol_var1)] * testN
        
        result = DU.check_mro_super()
        assert DG.check_mro_super() == [result + "MODIFIED"]  * testN
        
        DG.CompGroup.func()  # this needs way to groupwrap on this level. TO DO
        
        
        
    def test_dataObject_sectioning(self):
        DU = MyNewDataUnit(unitPath)
        DG = MyNewDataGroup(groupPath,testN=testN)
        expected_dfs = [DU.gen_DataFrame()] * testN
        for resultDG, resultDU in zip(DG.gen_DataFrame(), expected_dfs):
            assert_frame_equal(resultDG, resultDU, check_names=False, check_dtype=False)
        assert DG.parallel_method(range(0,10),ncPass=True,nc=4) == [DU.parallel_method(range(0,10),nc=4)]* testN
        
    def test_superGroup(self):
        SG = MySuperGroup(superPath, testN=testN)
        DG = MyDataGroup(groupPath, testN=testN)
        DU = MyDataUnit(unitPath)
        expected_result = [DG.gen_DataFrame(0)]*testN
        result = SG.gen_DataFrame(0)
        assert len(result) == len(expected_result)
        for resultSG, resultDG in zip(result, expected_result):
            assert len(resultSG) == len(resultDG)
            for dfSG, dfDG in zip(resultSG, resultDG):
                assert_frame_equal(dfSG, dfDG, check_names=False, check_dtype=False)

if __name__ == "__main__":
    # Runs the test suite directly with pytest
    pytest.main([__file__, "-v", "-s"])

    # Optional: Manual plot calls for interactive visual inspection
    # DU = MyDataUnit(unitPath)
    # DG = MyDataGroup(groupPath, testN=testN)
    # DG.gen_DataFrame(0)
    # SG = MySuperGroup(superPath, testN=testN)
    # SG.gen_DataFrame(0)
    # SG.override_wrapped_in_group()
    # SG.override_unwrapped_in_group()
    # print(DU.check_mro_super())
    # print(DG.check_mro_super())
    # print(DG.no_groupwrap())
    # print("1. MRO:", [c.__name__ for c in type(SG).__mro__])
    # print("2. Wrapper dict:", list(type(DG).__mro__[2].__dict__.keys()))  # adjust index to *GroupWrapper
    # print("3. Instance dict:", list(DG.__dict__.keys()))
    # print("4. Resolved method:", DG.check_mro_super)
    
    
    
    