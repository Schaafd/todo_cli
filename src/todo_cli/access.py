"""Local verification of a subscription exported explicitly by Task Zen.

No Apple credentials, task text or activation server are involved. The JSON
wrapper is untrusted. Only the transaction checked by Apple's library can
grant access, and only through its signed expiration date.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from time import time as now
from typing import TYPE_CHECKING, Any

from .core.errors import ValidationError
from .safe_files import read_regular, require_directory, require_regular

if TYPE_CHECKING:
    from .config import ConfigModel

BUNDLE = "com.schaafd.TaskZen"
STORE_ID = 6846625691
GROUP = "22698818"
PLANS = {BUNDLE + ".plus.monthly": "Monthly", BUNDLE + ".plus.yearly": "Yearly"}
LIMIT = 64 * 1024
SCHEMA = "task-zen-plus-1"
RETRY = "In Task Zen, open Settings → Task Zen Plus → Use in Terminal. Save a new file and run todo-zen plus import FILE."


@dataclass(frozen=True)
class Access:
    plan: str
    ends: float


class PurchaseStore:
    """Retail always uses Apple production. No profile, flag or file selects a store."""

    client_name = "task-zen"
    search_name = "Task Zen Search"

    def client_command(self) -> tuple[Path, list[str]] | None:
        """A private distribution can pin companion processes to its own launcher."""
        return None

    def environment(self) -> Any:
        from appstoreserverlibrary.models.Environment import Environment

        return Environment.PRODUCTION

    def path(self) -> Path:
        home = Path.home()
        base = home / "Library/Application Support" if sys.platform == "darwin" else home / ".local/share"
        return base / "Task Zen" / "Purchases" / "plus.json"

    def check_scope(self, root: Path) -> None:
        """A retail purchase can be used with any of the owner's workspaces."""


store = PurchaseStore()


def receipt_path() -> Path:
    return store.path()


def in_icloud(root: Path) -> bool:
    """Recognize Apple's container even when configured through a Finder alias path."""
    home = Path.home()
    roots: tuple[Path, ...] = (home / "Library/Mobile Documents", home / "Library/CloudStorage/iCloud Drive")
    try:
        candidates = (root.expanduser().absolute(), root.expanduser().resolve())
        roots = (*roots, *(folder.resolve() for folder in roots))
    except (OSError, RuntimeError):
        raise ValidationError("Can’t verify the workspace path. Choose a folder without file links.") from None
    for candidate in candidates:
        if any(candidate.is_relative_to(folder) for folder in roots):
            return True
        parts = [part.casefold() for part in candidate.parts]
        if "com~apple~clouddocs" in parts or any(
            pair in {("library", "mobile documents"), ("cloudstorage", "icloud drive")}
            for pair in pairwise(parts)
        ):
            return True
    return False


def _verified_transaction(record: str) -> Any:
    from appstoreserverlibrary.signed_data_verifier import SignedDataVerifier

    from .apple_trust import ROOT_G3

    # Offline chain validation at Apple's signing date, with a fixed environment
    # and bundle. Never allow Xcode or sandbox data to unlock retail tools.
    verifier = SignedDataVerifier([ROOT_G3], False, store.environment(), BUNDLE, STORE_ID)
    return verifier.verify_and_decode_transaction(record)


def _subscription(sale: Any) -> Access:
    from appstoreserverlibrary.models.InAppOwnershipType import InAppOwnershipType
    from appstoreserverlibrary.models.Type import Type

    epoch = now() * 1000
    if not (
        sale.environment == store.environment()
        and sale.bundleId == BUNDLE
        and sale.productId in PLANS
        and sale.subscriptionGroupIdentifier == GROUP
        and sale.type == Type.AUTO_RENEWABLE_SUBSCRIPTION
        and sale.inAppOwnershipType == InAppOwnershipType.PURCHASED
        and sale.quantity == 1
        and sale.revocationDate is None and sale.revocationReason is None
        and not sale.isUpgraded
        and all(type(value) is int for value in (sale.purchaseDate, sale.signedDate, sale.expiresDate))
        and 0 < sale.purchaseDate <= epoch < sale.expiresDate
        and sale.purchaseDate <= sale.signedDate <= epoch + 300_000
    ):
        raise ValidationError("No current Task Zen Plus subscription for this app.", suggestion=RETRY)
    return Access(PLANS[sale.productId], sale.expiresDate / 1000)


def _load(path: Path) -> tuple[Access, str]:
    try:
        raw, _ = read_regular(path, LIMIT)
        data = json.loads(raw)
        if not isinstance(data, dict) or set(data) != {"schema", "transaction"} or data["schema"] != SCHEMA:
            raise ValueError
        token = data["transaction"]
        if not isinstance(token, str) or not re.fullmatch(r"[\w-]+\.[\w-]+\.[\w-]+", token, flags=re.ASCII):
            raise ValueError
        return _subscription(_verified_transaction(token)), token
    except ValidationError:
        raise
    except Exception:  # noqa: BLE001 - third-party errors may include purchase identifiers
        # Some verifier errors contain receipt fields. Never print them, even in debug mode.
        raise ValidationError("Could not verify this Task Zen Plus file.", suggestion=RETRY) from None


def _private_path() -> Path:
    path = receipt_path()
    try:
        for folder in (path.parent.parent, path.parent):
            require_directory(folder)
        if path.parent.exists() and os.name == "posix":
            parent = path.parent.lstat()
            if parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
                raise ValueError
        info = require_regular(path, missing=True)
        if in_icloud(path):
            raise ValueError
        if info is not None and os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
            raise ValueError
    except (ValueError, OSError):
        raise ValidationError("Use a private local purchases folder without file links.") from None
    return path


def activate(source: Path) -> Access:
    from .storage import write_text_atomic

    entitlement, token = _load(source)
    path = _private_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _private_path()
    write_text_atomic(path, json.dumps({"schema": SCHEMA, "transaction": token}))
    return entitlement


def forget() -> None:
    _private_path().unlink(missing_ok=True)


def status() -> Access | None:
    path = _private_path()
    return _load(path)[0] if path.exists() else None


def plus() -> bool:
    try:
        return status() is not None
    except (OSError, ValidationError):
        return False


def require_cloud(path: Path) -> None:
    store.check_scope(path)
    if in_icloud(path) and not plus():
        raise ValidationError("Task Zen iCloud sync requires Plus. Files are unchanged.", suggestion=RETRY)


def required(config: ConfigModel) -> bool:
    store.check_scope(Path(config.data_dir))
    path = Path(config.data_dir)
    if getattr(config, "task_zen", False) is True or in_icloud(path):
        return True
    local = Path.home() / "Library/Application Support/Task Zen/Local"
    try:
        return path.expanduser().resolve().is_relative_to(local.resolve())
    except (OSError, RuntimeError):
        raise ValidationError("Can’t verify the workspace path. Choose a folder without file links.") from None


def require(config: ConfigModel, feature: str) -> None:
    if required(config) and not plus():
        raise ValidationError(f"{feature} requires Task Zen Plus. Local tasks are safe.", suggestion=RETRY)


def profile_home(root: Path) -> Path:
    """Keep per-device settings, identity and undo outside folders shared with other people."""
    key = hashlib.sha256(str(root.expanduser().resolve()).encode()).hexdigest()
    profile = Path.home() / "Library/Application Support/Task Zen/CLI" / key
    for folder in (profile.parent.parent, profile.parent, profile):
        require_directory(folder)
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    return profile


def device_state(config: ConfigModel) -> Path:
    root = Path(config.data_dir)
    return profile_home(root) if required(config) else root
