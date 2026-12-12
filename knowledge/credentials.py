"""Credentials that must never be stored in the operational SQLite database."""

from __future__ import annotations

import keyring
from keyring.errors import PasswordDeleteError

GITHUB_KEYRING_SERVICE = "synapse-knowledge-local-github"
GITHUB_KEYRING_ACCOUNT = "shared-token"


class GitHubCredentials:
    def _available(self) -> bool:
        try:
            return keyring.get_keyring().priority > 0
        except Exception:
            return False

    def configured(self, source_id: str) -> bool:
        if not self._available():
            return False
        try:
            return bool(
                self.get_global()
                or keyring.get_password(GITHUB_KEYRING_SERVICE, source_id)
            )
        except Exception:
            return False

    def get(self, source_id: str) -> str | None:
        if not self._available():
            return None
        try:
            return (
                self.get_global()
                or keyring.get_password(GITHUB_KEYRING_SERVICE, source_id)
            )
        except Exception:
            return None

    def get_global(self) -> str | None:
        if not self._available():
            return None
        try:
            return keyring.get_password(GITHUB_KEYRING_SERVICE, GITHUB_KEYRING_ACCOUNT)
        except Exception:
            return None

    def global_configured(self) -> bool:
        return bool(self.get_global())

    def set_global(self, token: str) -> None:
        self.set(GITHUB_KEYRING_ACCOUNT, token)

    def delete_global(self) -> None:
        self.delete(GITHUB_KEYRING_ACCOUNT)

    def set(self, source_id: str, token: str) -> None:
        secret = token.strip()
        if (
            not secret
            or len(secret) > 1024
            or any(character.isspace() or ord(character) < 32 for character in secret)
        ):
            raise ValueError("Le PAT GitHub doit être une valeur non vide sur une seule ligne.")
        if not self._available():
            raise RuntimeError(
                "Le trousseau système est inaccessible; le PAT GitHub n’a pas été enregistré."
            )
        try:
            keyring.set_password(GITHUB_KEYRING_SERVICE, source_id, secret)
        except Exception as exc:
            raise RuntimeError(
                "Le trousseau système est inaccessible; le PAT GitHub n’a pas été enregistré."
            ) from exc

    def delete(self, source_id: str) -> None:
        if not self._available():
            raise RuntimeError("Le trousseau système est inaccessible.")
        try:
            keyring.delete_password(GITHUB_KEYRING_SERVICE, source_id)
        except PasswordDeleteError:
            pass
        except Exception as exc:
            raise RuntimeError(
                "Le PAT GitHub n’a pas pu être supprimé du trousseau système."
            ) from exc

    def status(self) -> dict[str, bool]:
        return {"keyring_available": self._available()}
