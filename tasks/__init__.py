"""Every module in this package that defines a Task subclass is registered by its id."""

import importlib
import inspect
import pkgutil

from mlb.taskbase import Task

TASKS = {}
for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
    module = importlib.import_module(f"{__name__}.{info.name}")
    for _, cls in inspect.getmembers(module, inspect.isclass):
        if issubclass(cls, Task) and cls is not Task and cls.__module__ == module.__name__:
            task = cls()
            assert task.id not in TASKS, f"duplicate task id {task.id}"
            TASKS[task.id] = task
