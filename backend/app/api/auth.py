"""Optional administrator token guard for mutating governance/routing endpoints.

When `ADMIN_API_TOKEN` is empty (default local hackathon development), requests
are allowed so testing works out of the box. When `ADMIN_API_TOKEN` is set in
`.env`, callers must send matching `X-Admin-Token` header.
"""

from __future__ import annotations

import hmac
from typing import Optional

from fastapi import Header, HTTPException, status

from app.config import get_settings


def verify_admin_access(x_admin_token: Optional[str] = Header(default=None)) -> None:
    settings = get_settings()
    expected = (settings.admin_api_token or "").strip()
    if not expected or expected == "change_me_admin_token":
        return  # Development mode: token enforcement disabled until a real secret is configured
    if not x_admin_token or not hmac.compare_digest(x_admin_token.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid X-Admin-Token header is required for administrator actions.",
        )
