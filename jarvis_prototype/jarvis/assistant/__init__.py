"""Assistant package: importing it registers all skills."""
from . import skills  # noqa: F401  (registers skills via decorators)
from . import extra_skills  # noqa: F401  (registers optional built-in skills)
from .core import Session, handle

__all__ = ["Session", "handle"]
