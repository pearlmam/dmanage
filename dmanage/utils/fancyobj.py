import inspect
import numpy as np

class PrettyDict(dict):
    def __init__(self, *args, name=None, sig_figs=4, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = name
        self.sig_figs = sig_figs

    def _get_var_name(self):
        skip_names = {"out", "result", "obj", "val", "value", "item", "self"}
        frame = inspect.currentframe()
        try:
            while frame:
                # Only look at actual caller frames outside PrettyDict
                if frame.f_locals.get("self") is not self:
                    func_name = frame.f_code.co_name
                    mod = frame.f_globals.get("__name__", "")

                    if (
                        not mod.startswith(("IPython", "ipykernel", "pprint", "reprlib"))
                        and func_name not in ("_repr_pretty_", "format_dict", "write_format_data", "default")
                    ):
                        for var_name, val in frame.f_locals.items():
                            if (
                                val is self
                                and not var_name.startswith("_")
                                and var_name not in skip_names
                            ):
                                return var_name
                frame = frame.f_back
        finally:
            del frame
        return None

    def _format_value(self, val, indent=0):
        prefix = "  " * indent

        # 1. Convert namedtuples (like LinregressResult) or dataclasses to dicts
        if hasattr(val, "_asdict"):
            val = val._asdict()
        elif hasattr(val, "__dataclass_fields__"):
            val = val.__dict__

        # 2. Recursively format nested dictionaries
        if isinstance(val, dict):
            if not val:
                return "{}"
            max_key_len = max(len(str(k)) for k in val.keys())
            lines = []
            for k, v in val.items():
                key_str = f"{prefix}{str(k):<{max_key_len}}"
                if isinstance(v, dict) or hasattr(v, "_asdict") or hasattr(v, "__dataclass_fields__"):
                    lines.append(f"{key_str}:")
                    lines.append(self._format_value(v, indent + 1))
                else:
                    lines.append(f"{key_str} : {self._format_value(v, indent)}")
            return "\n".join(lines)

        # 3. Format lists, tuples, or 1D numpy arrays
        if isinstance(val, (list, tuple, np.ndarray)):
            if isinstance(val, np.ndarray) and val.ndim > 1:
                return f"<ndarray shape={val.shape} dtype={val.dtype}>"
            formatted_items = [self._format_value(item) for item in val]
            return f"[{', '.join(formatted_items)}]"

        # 4. Format floats and NumPy scalars
        if isinstance(val, (float, np.floating)):
            return f"{float(val):.{self.sig_figs}g}"
        if isinstance(val, (int, np.integer)):
            return str(int(val))

        # 5. Fallback for strings, None, or custom objects
        return str(val)
    
    def to_df(self, flatten=True):
        import pandas as pd
        if not flatten:
            return pd.DataFrame([self])
        
        flat = {}
        for k, v in self.items():
            if hasattr(v, "_asdict"):
                for sub_k, sub_v in v._asdict().items():
                    flat[f"{k}_{sub_k}"] = float(sub_v) if hasattr(sub_v, "__float__") else sub_v
            else:
                flat[k] = float(v) if hasattr(v, "__float__") else v
        return pd.DataFrame([flat])

    def __str__(self):
        body = self._format_value(self)
        title = self.name or self._get_var_name()

        if not title:
            return body

        max_width = max(len(title), *(len(line) for line in body.splitlines()))
        return f"{title}\n{'─' * max_width}\n{body}\n"
    
    def __repr__(self):
        return self.__str__()
    
    
    
class PrettyList(list):
    def __str__(self):
        if not self:
            return "[]"

        blocks = []
        has_multiline = False
        for i, item in enumerate(self):
            item_str = str(item)
            if "\n" in item_str:
                has_multiline = True
                indented = "\n".join(f"  {line}" for line in item_str.splitlines())
                blocks.append(f"[{i}]\n{indented}")
            else:
                blocks.append(f"[{i}] {item_str}")

        sep = "\n\n" if has_multiline else "\n"
        return sep.join(blocks)
    def __repr__(self):
        return self.__str__()