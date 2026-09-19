import functools
import inspect

class GeometryStepError(Exception):
    """Exception raised when a specific geometry generation step fails."""
    def __init__(self, failed_step, method_name, step_parameters, raw_exception):
        self.failed_step = failed_step
        self.method_name = method_name
        self.step_parameters = step_parameters
        self.raw_exception = raw_exception
        super().__init__(f"Failed during '{failed_step}': {raw_exception}")

def geometry_step(name, variables=None):
    """
    Decorator to wrap geometry generation methods. 
    Catches any exception, captures the input parameters (or specified variables), 
    and raises a structured GeometryStepError.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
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
                
                raise GeometryStepError(
                    failed_step=name,
                    method_name=func.__name__,
                    step_parameters=params,
                    raw_exception=str(e)
                ) from e
        return wrapper
    return decorator
