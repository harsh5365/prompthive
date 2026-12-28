import os
from uuid import UUID

import jwt

from app.modules.access.entities import Account


class Keycloak:
    def __init__(self) -> None:
        public = os.getenv("KEYCLOAK_URL", "http://127.0.0.1:8080")
        internal = os.getenv("KEYCLOAK_INTERNAL_URL", public)
        self.issuer = f"{public}/realms/prompt-manager"
        self.keys = jwt.PyJWKClient(
            f"{internal}/realms/prompt-manager/protocol/openid-connect/certs", timeout=5
        )

    def authenticate(self, token: str) -> Account:
        key = self.keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, key.key, algorithms=["RS256"], issuer=self.issuer,
            audience="prompt-api", options={"require": ["exp", "iat", "sub"]},
        )
        if claims.get("typ") != "Bearer" or claims.get("azp") != "prompt-web":
            raise jwt.InvalidTokenError("Unexpected token type or client")
        try:
            subject = UUID(claims["sub"])
        except (ValueError, TypeError, AttributeError) as error:
            raise jwt.InvalidTokenError("Invalid account ID") from error
        # Subjects are case-sensitive. Reject alternate spellings of the same UUID.
        if str(subject) != claims["sub"]:
            raise jwt.InvalidTokenError("Noncanonical account ID")
        roles = claims.get("realm_access", {}).get("roles", [])
        if not isinstance(roles, list) or not ("admin" in roles or "user" in roles):
            raise PermissionError
        handle = claims.get("preferred_username")
        if not isinstance(handle, str) or "@" in handle:
            handle = None
        return Account(self.issuer, subject, "admin" in roles, handle, claims.get("email_verified") is True)
