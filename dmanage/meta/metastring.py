# -*- coding: utf-8 -*-
import natsort
import numpy as np
import re
import decimal
from datetime import datetime
from pathlib import Path, PureWindowsPath
import numbers

from dmanage import _compat
from dmanage._compat import pd
from dmanage.utils.objinfo import is_iterable
from dmanage.parallel import parallelize_iterator_method

__all__ = ["compose","parse","smartString"]

def adjusted_scientific_notation(val,num_decimals=2,exponent_pad=1):
    exponent_template = "{:0>%d}" % exponent_pad
    mantissa_template = "{:.%df}" % num_decimals
    
    order_of_magnitude = decimal.Decimal(val).adjusted()
    nearest_lower_third = 3*(order_of_magnitude//3)
    adjusted_mantissa = val*10**(-nearest_lower_third)
    adjusted_mantissa_string = mantissa_template.format(adjusted_mantissa)
    adjusted_exponent_string = "+-"[nearest_lower_third<0] + exponent_template.format(abs(nearest_lower_third))
    return adjusted_mantissa_string+"E"+adjusted_exponent_string

def smartString(val,numDecimals=3):
    if isinstance(val, np.generic):  # catches np.bool_, np.float64, etc.
        val = val.item()
    if (val == 1 or val == 0) and isinstance(val,(bool,int)):
        string = str(int(val))   # write booleans as '0' or '1'
    elif -3 < decimal.Decimal(val).adjusted() < 3:
        mantissa_template = "{:.%df}" % numDecimals
        string = mantissa_template.format(val)
    else:
        string = adjusted_scientific_notation(val,num_decimals=numDecimals,exponent_pad=1)
        # string = "{0: >10}".format(string)
    
    return string

def compose(
    dataStruct,
    equiv='-',
    sep='_',
    item_sep=',',
    order=False,
    fmt=None,
    numDecimals=3,
    max_list_len=None,
):
    if len(dataStruct) < 1:
        return ''

    # Check object type strings to avoid importing pandas
    obj_type = type(dataStruct).__name__
    obj_module = getattr(type(dataStruct), '__module__', '')

    if obj_module.startswith('pandas'):
        if obj_type == 'DataFrame':
            dataStruct = dataStruct.iloc[0].to_dict()
        elif obj_type == 'Series':
            dataStruct = dataStruct.to_dict()

    def _should_skip_seq(val):
        if not isinstance(val, (list, tuple, set)):
            return False
        if not val:
            return True
        if max_list_len is not None and len(val) > max_list_len:
            return True
        return False

    def _format_val(value, f):
        if isinstance(value, Path):
            return value.stem
        if isinstance(value, str):
            return value
        if isinstance(value, (list, tuple, set)):
            if not value:
                return ''
            items = natsort.natsorted(value) if (order or isinstance(value, set)) else value
            return item_sep.join(_format_val(v, f) for v in items)
        if f is not None:
            return (f % value).replace('E+', 'E').replace('e+', 'e')
        if isinstance(value, numbers.Integral) and not isinstance(value, bool):
            return str(int(value))
        return smartString(value, numDecimals).replace('E+', 'E').replace('e+', 'e')

    is_seq_fmt = isinstance(fmt, (list, tuple))
    parts = []

    if isinstance(dataStruct, dict):
        keys = natsort.natsorted(list(dataStruct.keys())) if order else list(dataStruct.keys())
        for i, key in enumerate(keys):
            val = dataStruct[key]
            if _should_skip_seq(val):
                continue

            if isinstance(fmt, dict):
                f = fmt.get(key)
            elif is_seq_fmt:
                f = fmt[i] if i < len(fmt) else None
            else:
                f = fmt

            val_str = _format_val(val, f)
            parts.append(f"{key}{equiv}{val_str}")

    elif isinstance(dataStruct, list):
        items = natsort.natsorted(dataStruct) if order else dataStruct
        for i, item in enumerate(items):
            if _should_skip_seq(item):
                continue

            if is_seq_fmt:
                f = fmt[i] if i < len(fmt) else None
            elif isinstance(fmt, dict):
                f = None
            else:
                f = fmt

            parts.append(_format_val(item, f))

    return sep.join(parts)

def parse(files, checkVars=None, equiv='-', sep=('/', '_'), item_sep=',', fmt=None, nc=1):
    """Parse variable values from one or more file paths.

    Parameters
    ----------
    files : str or iterable of str
        File path or collection of file paths.
    checkVars : list, optional
        Variable identifiers to extract (e.g. ['L-', 'T-', 'exp-', 'ND-']
        or ['L', 'T', 'exp', 'ND']).
    equiv : str, default '-'
        Separator between variable name and value.
    sep : str or iterable of str, default ('/', '_')
        Separator(s) between key-value tokens in the path.
    item_sep : str or None, default ','
        Separator for list-valued tokens (e.g. 'layers-16,32').
        Set to None to disable list splitting.
    fmt : type, callable, str, dict, or sequence, optional
        Formatting/casting rule(s) passed to `format_value`.
    nc : int, default 1
        Number of cores for `parallelize_iterator_method`.

    Returns
    -------
    pandas.DataFrame or list of dict
    """
    if isinstance(files, (str, Path)) or not is_iterable(files):
        files = [files]

    parse_filename_ = parallelize_iterator_method(_parse)
    results = parse_filename_(
        files,
        checkVars,
        equiv=equiv,
        sep=sep,
        item_sep=item_sep,
        fmt=fmt,
        nc=nc,
    )

    if getattr(_compat, "HAS_PANDAS", False):
        return pd.DataFrame(results)
    return results


def _get_col_rule(fmt, col, idx, fmt_map, fmt_list):
    """Select the formatting rule for a column."""
    if isinstance(fmt, dict):
        return fmt.get(col)
    if fmt_map is not None:
        return fmt_map.get(col)
    if fmt_list is not None:
        return fmt_list[idx] if idx < len(fmt_list) else None
    return fmt


def _cast_value(value_str, rule, item_sep):
    """Format a single value string, or split and format a list value."""
    def _cast_one(v):
        try:
            return format_value(v, rule)
        except (ValueError, TypeError):
            return v

    if item_sep and item_sep in value_str:
        return [_cast_one(v) for v in value_str.split(item_sep)]
    return _cast_one(value_str)

def _parse(file, checkVars=None, equiv='-', sep=('/', '_'), item_sep=',', fmt=None):
    # If the input is a raw Windows string on a POSIX machine, strip extension safely
    if isinstance(file, str) and '\\' in file and '/' not in file:
        p = PureWindowsPath(file)
        file_name = str(p.parent / p.stem)
    else:
        p = Path(file)
        file_name = str(p) if p.is_dir() else str(p.parent / p.stem)

    if isinstance(sep, str) or not hasattr(sep, '__iter__'):
        sep = [sep]
    else:
        sep = list(sep)

    # If '/' or '\\' is used as a separator, match both so cross-platform paths always split
    if '/' in sep and '\\' not in sep:
        sep.append('\\')
    elif '\\' in sep and '/' not in sep:
        sep.append('/')

    if checkVars is not None:
        if isinstance(checkVars, str) or not hasattr(checkVars, '__iter__'):
            checkVars = [checkVars]
        checkVars = [str(v).rstrip(equiv) for v in checkVars]

    is_fmt_seq = hasattr(fmt, '__iter__') and not isinstance(fmt, (str, bytes, dict, type))
    fmt_list = list(fmt) if is_fmt_seq else None
    fmt_map = (
        {var: fmt_list[i] for i, var in enumerate(checkVars) if i < len(fmt_list)}
        if (fmt_list is not None and checkVars is not None)
        else None
    )

    regex_pattern = '|'.join(map(re.escape, sep))
    parts = re.split(regex_pattern, file_name)

    row = {}
    discovery_idx = 0
    for part in parts:
        if equiv not in part:
            continue

        col, value_str = part.split(equiv, 1)
        if checkVars is not None and col not in checkVars:
            continue

        rule = _get_col_rule(fmt, col, discovery_idx, fmt_map, fmt_list)
        row[col] = _cast_value(value_str, rule, item_sep)
        discovery_idx += 1

    return row


def format_value(val_str, rule):
    regex_number = re.compile(r'-?\ *[0-9]+\.?[0-9]*(?:[Ee]\ *-?\ *[0-9]+)?')

    # Forced string
    if rule in (str, 'str'):
        return val_str

    # Forced numeric types
    if rule in (int, 'int'):
        nums = regex_number.findall(val_str)
        return int(float(nums[0])) if nums else int(val_str)
    if rule in (float, 'float'):
        nums = regex_number.findall(val_str)
        return float(nums[0]) if nums else float(val_str)

    # Forced datetime by strptime pattern or ISO
    if isinstance(rule, str) and '%' in rule:
        return datetime.strptime(val_str, rule)
    if rule in (datetime, 'datetime', 'iso'):
        return datetime.fromisoformat(val_str)

    # Automatic / Default Mode (rule is None)
    if len(val_str) >= 8 and '-' in val_str:
        try:
            return datetime.fromisoformat(val_str)
        except ValueError:
            pass

    if val_str and not val_str[0].isalpha():
        nums = regex_number.findall(val_str)
        if nums and nums[0] and val_str.count('.') <= 1:
            num_str = nums[0].replace(' ', '')
            if '.' not in num_str and 'e' not in num_str.lower():
                return int(num_str)
            return float(num_str)

    return val_str

if __name__ == "__main__":
    # fileName = '/path/to/file/name_L-10mW_T--100C_exp-1ms_V--100.0e-3_ND-0_target-seeds/'
    # checkVars=['target','L','T','exp','ND']
    
    # DF = parse(fileName, checkVars=None, nc=1)
    # print(DF)
    # fileNames = ['/path/to/file/name_L-10mW_T-2.0e-2_exp-1ms_V--100e-3_ND-0_target-seeds.tiff']*10
    # DF = parse(fileNames, checkVars=None, nc=1)
    # print(DF)

    a = {'var0':12e-3,'var1':12e-6}
    
    b = compose(a,fmt='%.6f')
    print(b)