"""Local synthetic dashboard configuration; secrets supplied externally."""
import os
SECRET_KEY=os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI=os.environ["SUPERSET_METADATA_URI"]
if len(SECRET_KEY)<32:
    raise RuntimeError("Supply a strong unique secret")
WTF_CSRF_ENABLED=True
PUBLIC_ROLE_LIKE=None
