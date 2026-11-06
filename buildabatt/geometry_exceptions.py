import functools
import inspect
import sys
import linecache
import re

from buildabatt.diagnostics import _current_step

class GeometryStepError(Exception):
    """Exception raised when a specific geometry generation step fails."""
    def __init__(self, failed_step, method_name, step_parameters, raw_exception, exact_action=None, exact_parameters=None):
        self.failed_step = failed_step
        self.method_name = method_name
        self.step_parameters = step_parameters
        self.raw_exception = raw_exception
        self.exact_action = exact_action
        self.exact_parameters = exact_parameters or {}
        # Non-fatal warnings collected before the failure (filled in by the pipeline).
        self.warnings = []
        super().__init__(f"Failed during '{failed_step}': {raw_exception}")

    def to_dict(self):
        return {
            "failed_step": self.failed_step,
            "method": self.method_name,
            "step_parameters": self.step_parameters,
            "exact_action": self.exact_action,
            "exact_parameters": self.exact_parameters,
            "raw_exception": self.raw_exception,
        }

def _is_primitive(val):
    if val is None:
        return True
    if isinstance(val, (int, float, str, bool)):
        return True
    if isinstance(val, (list, tuple)) and len(val) <= 10:
        return all(isinstance(x, (int, float, str, bool)) for x in val)
    return False

def geometry_step(name, variables=None):
    """
    Decorator to wrap geometry generation methods. 
    Catches any exception, captures the input parameters (or specified variables), 
    and raises a structured GeometryStepError.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            step_token = _current_step.set(name)
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if isinstance(e, GeometryStepError):
                    raise e

                sig = inspect.signature(func)
                bound_args = sig.bind(*args, **kwargs)
                bound_args.apply_defaults()
                
                params = {}
                if variables is not None:
                    # Attempt to extract requested variables from arguments or 'self'
                    for var in variables:
                        if var in bound_args.arguments:
                            params[var] = bound_args.arguments[var]
                        elif 'kwargs' in bound_args.arguments and var in bound_args.arguments['kwargs']:
                            params[var] = bound_args.arguments['kwargs'][var]
                        elif 'self' in bound_args.arguments and hasattr(bound_args.arguments['self'], var):
                            params[var] = getattr(bound_args.arguments['self'], var)
                        elif 'cls' in bound_args.arguments and hasattr(bound_args.arguments['cls'], var):
                            params[var] = getattr(bound_args.arguments['cls'], var)
                else:
                    # Fallback to extracting all parameters, ignoring 'self' and 'cls'
                    params = {k: v for k, v in bound_args.arguments.items() if k not in ('self', 'cls')}
                
                exact_action = None
                exact_parameters = {}
                
                # Traceback parsing
                tb = sys.exc_info()[2]
                target_frame = None
                target_lineno = None
                
                # Walk down the traceback to find the innermost frame from our code
                while tb:
                    filename = tb.tb_frame.f_code.co_filename
                    if 'generator.py' in filename or 'manifold_patterns.py' in filename:
                        target_frame = tb.tb_frame
                        target_lineno = tb.tb_lineno
                    tb = tb.tb_next
                
                if target_frame and target_lineno:
                    filename = target_frame.f_code.co_filename
                    exact_action = linecache.getline(filename, target_lineno).strip()
                    f_locals = target_frame.f_locals
                    
                    # Extract raw local primitive variables used in this frame
                    for k, v in f_locals.items():
                        if k not in ('self', 'cls', 'kwargs') and _is_primitive(v):
                            exact_parameters[k] = v
                            
                    # Parse self.attribute from the exact_action line
                    if 'self' in f_locals:
                        self_obj = f_locals['self']
                        for match in re.finditer(r'self\.([a-zA-Z0-9_]+)', exact_action):
                            attr = match.group(1)
                            if hasattr(self_obj, attr):
                                val = getattr(self_obj, attr)
                                if _is_primitive(val):
                                    exact_parameters[attr] = val

                raise GeometryStepError(
                    failed_step=name,
                    method_name=func.__name__,
                    step_parameters=params,
                    raw_exception=str(e),
                    exact_action=exact_action,
                    exact_parameters=exact_parameters
                ) from e
            finally:
                _current_step.reset(step_token)
        return wrapper
    return decorator
