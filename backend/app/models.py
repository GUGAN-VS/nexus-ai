"""Imports every module's tables in one place, so Base.metadata knows all of them.

Alembic (alembic/env.py) and the tests (tests/conftest.py) import this module.
When a module gets a models.py, add it here.
"""

import app.modules.audit.models  # noqa: F401
import app.modules.auth.models  # noqa: F401
import app.modules.documents.models  # noqa: F401
import app.modules.processing.models  # noqa: F401
import app.modules.settings.models  # noqa: F401
import app.modules.sharing.models  # noqa: F401
import app.modules.users.models  # noqa: F401
