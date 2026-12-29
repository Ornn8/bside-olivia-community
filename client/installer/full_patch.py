"""Install the local HTTP patch into an isolated copy of a Steam install."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import uuid
from pathlib import Path
from typing import Any, Iterable

from patch_companion_settings import (
    CompanionSettingsPatchError,
    patch_companion_settings,
)
from patch_feapp import patch_feapp
from patch_webplayer import WebPlayerPatchError, patch_webplayer
from installer.patch_local_login import LocalLoginPatchError, apply as apply_local_login
from installer.patch_native_navigation import (
    COMPATIBILITY_MANIFEST_NAME,
    NativeNavigationPatchError,
    patch_native_navigation,
)
from installer.uninstall_safety import (
    MARKER_NAME,
    OWNED_PATHS,
    PRESERVED_PATHS,
    remove_owned_targets,
    safe_owned_targets,
)

APP_ID = "4532590"
MANIFEST_SCHEMA = "olivia.full-patch.v2"
PAYLOAD_DIRS = (
    "asr",
    "control_center",
    "contracts",
    "installer",
    "tools",
    "tts",
    "linli_character",
)
PAYLOAD_EXTRA_DIRS = (
    "runtime/letter_stickers",
    "runtime/native_locale",
    "runtime/imports",
    "runtime/media",
    "runtime/memory",
    "runtime/persona",
    "runtime/personal_chat",
    "runtime/private_world",
    "runtime/reply",
    "runtime/validation",
    "runtime/visual",
    "runtime/diagnostics",
    "runtime/diary",
    "runtime/improve",
    "runtime/call",
)
PAYLOAD_EXTRA_FILES = (
    "runtime/cloud_policy.py",
    "runtime/relationship_growth.py",
    "runtime/relationship_policy.py",
    "runtime/relationship_moments.py",
    "runtime/relationship_lite.py",
    "runtime/relationship_batch.py",
    "runtime/relationship_contract.py",
    "runtime/official_endpoints.py",
    "runtime/image_assets.py",
    "runtime/image_assets.json",
    "runtime/wardrobe.py",
    "runtime/gifts.py",
    "runtime/piano.py",
    "runtime/piano_collection.py",
    "runtime/native_piano.py",
    "runtime/native_piano_ui.py",
    "runtime/call_ui.py",
    "runtime/call_avatar_ui.py",
    "runtime/update_ui.py",
    "runtime/ui_i18n.py",
    "runtime/ui_i18n_backend.py",
    "runtime/ui_language.py",
    "runtime/output_language.py",
    "runtime/store_rows.py",
    "runtime/media_offers.py",
    "runtime/auto_update.py",
    "runtime/ed25519.py",
    "runtime/personal_chat/piano.py",
    "runtime/pets.py",
    "runtime/model_policy.py",
    "runtime/model_policy_aliases.json",
    "runtime/chinese_calendar.py",
    "runtime/_chinese_calendar_data.py",
    "runtime/image_reply.py",
    "runtime/image_understanding.py",
    "runtime/cloud_events.py",
    "runtime/cloud_contact.py",
    "runtime/contact_context.py",
    "runtime/proactive_config.py",
    "runtime/model_routes.py",
    "runtime/incoming_media.py",
    "runtime/voice_clip.py",
    "runtime/cloud_service.py",
    "runtime/gpu_settings.py",
    "runtime/music_settings.py",
    "runtime/media/music_options.py",
    "runtime/media/cover_options.py",
    "runtime/remote_generation.py",
    "runtime/media_capabilities.py",
    "runtime/tls.py",
    "runtime/relay_session.py",
    "runtime/remote_pipeline.py",
    "runtime/gpu_cleanup.py",
    "runtime/gpu_ca_bundle.txt",
    "runtime/gpu_ca_bundle.LICENSE.txt",
    "runtime/gpu_ca_bundle.SOURCE.txt",
    "runtime/__init__.py",
    "runtime/original_client_media_http.py",
    "runtime/video_reply_settings.py",
    "runtime/mac_keychain.py",
)
PAYLOAD_SUFFIXES = {".py", ".json", ".toml", ".ini", ".txt", ".ps1", ".patch"}
IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.svg', '.avif'}
DEFAULT_STICKER_FILES = frozenset(f'linli-{i:02}.png' for i in range(1,109))
PAYLOAD_ROOT_FILES = {
    "THIRD_PARTY_NOTICES.md",
    "local_server.py",
    "mem0_capability_install.py",
    "original_client_capability_api.py",
    "original_client_diagnostics_api.py",
    "original_client_display_api.py",
    "original_client_video_capability_api.py",
    "original_client_server.py",
    "original_client_setup_api.py",
    "original_client_cloud_api.py",
    "original_client_relay_api.py",
    "original_client_settings_ui.py",
    "original_client_ui_language_api.py",
    "original_client_update_api.py",
    "patch_companion_settings.py",
    "patch_feapp.py",
    "patch_webplayer.py",
    "http_contract.py",
    "llm_gateway.py",
    "memory.py",
    "memory_port.py",
    "memory_prompt.py",
    "local_memory.py",
    "persona_provider.py",
    "reply_orchestrator.py",
    "video_capability_install.py",
}
PAYLOAD_REQUIRED_ROOT_FILES = {
    "letter_status.py",
    "local_server.py",
    "original_client_media_http.py",
    "mem0_capability_install.py",
    "original_client_capability_api.py",
    "original_client_diagnostics_api.py",
    "original_client_display_api.py",
    "original_client_server.py",
    "original_client_setup_api.py",
    "original_client_cloud_api.py",
    "original_client_relay_api.py",
    "original_client_settings_ui.py",
    "original_client_ui_language_api.py",
    "original_client_update_api.py",
    "original_client_video_capability_api.py",
    "patch_companion_settings.py",
    "patch_feapp.py",
    "patch_webplayer.py",
    "video_reply_settings.py",
    "video_capability_install.py",
}
PAYLOAD_REQUIRED_RELATIVE_FILES = {
    "installer/patch_native_locale.py",
    "runtime/native_locale/en.js",
    "runtime/personal_chat/_patch_desktop_mail.py",
    "runtime/call_ui.py",
    "runtime/call_avatar_ui.py",
    "runtime/update_ui.py",
    "runtime/ui_i18n.py",
    "runtime/ui_i18n_backend.py",
    "runtime/ui_language.py",
    "runtime/output_language.py",
    "runtime/store_rows.py",
    "runtime/media_offers.py",
    "runtime/auto_update.py",
    "runtime/ed25519.py",
    "runtime/call/__init__.py",
    "runtime/call/context.py",
    "runtime/call/desk.py",
    "runtime/call/http.py",
    "runtime/call/life.py",
    "runtime/call/qr.py",
    "runtime/call/store.py",
    "runtime/media_capabilities.py",
    "runtime/relay_session.py",
    "runtime/piano.py",
    "runtime/piano_collection.py",
    "runtime/native_piano.py",
    "runtime/native_piano_ui.py",
    "runtime/personal_chat/piano.py",
    "installer/olivia_launcher/Olivia.exe",
    "installer/olivia_launcher/Olivia.exe.sha256",
    "installer/native_launcher.py",
    "runtime/cloud_policy.py",
    "runtime/relationship_growth.py",
    "runtime/relationship_policy.py",
    "runtime/relationship_moments.py",
    "runtime/relationship_lite.py",
    "runtime/relationship_batch.py",
    "runtime/relationship_contract.py",
    "runtime/memory/effective_relationship.py",
    "runtime/official_endpoints.py",
    "runtime/image_assets.py",
    "runtime/image_assets.json",
    "runtime/wardrobe.py",
    "runtime/gifts.py",
    "runtime/pets.py",
    "installer/patch_local_login.py",
    "runtime/model_policy.py",
    "runtime/model_policy_aliases.json",
    "runtime/chinese_calendar.py",
    "runtime/_chinese_calendar_data.py",
    "runtime/image_reply.py",
    "runtime/image_understanding.py",
    "runtime/cloud_events.py",
    "runtime/cloud_contact.py",
    "runtime/contact_context.py",
    "runtime/proactive_config.py",
    "runtime/model_routes.py",
    "contracts/component_update_package.example.json",
    "contracts/component_update_package.schema.json",
    "contracts/component_update_state.example.json",
    "contracts/component_update_state.schema.json",
    "contracts/letter_status.py",
    "contracts/third_party_manifest.example.json",
    "contracts/third_party_manifest.schema.json",
    "contracts/video_capability_action.schema.json",
    "contracts/video_capability_manifest.schema.json",
    "contracts/video_capability_status.schema.json",
    "control_center/__init__.py",
    "control_center/app.py",
    "control_center/auth.py",
    "control_center/memory_api.py",
    "control_center/private_world_api.py",
    "control_center/private_world_candidate_api.py",
    "control_center/private_world_candidate_backend.py",
    "control_center/private_world_candidate_ui.py",
    "control_center/runtime.py",
    "installer/version_launcher.py",
    "installer/patch_native_user_settings.py",
    "installer/patch_native_mail.py",
    "installer/patch_native_splash.py",
    "installer/start_hidden.vbs.txt",
    "installer/startup_animation.ps1",
    "installer/assets/olivia.ico",
    "installer/mem0-capability-manifest.json",
    "installer/video-capability-manifest.json",
    "installer/cosyvoice-windows-audio.patch.json",
    "installer/latentsync-windows-memmap.patch.json",
    "installer/latentsync-windows-mp4-writer.patch.json",
    "installer/mem0-runtime-artifacts.json",
    "runtime/__init__.py",
    "runtime/imports/__init__.py",
    "runtime/imports/historical_memory.py",
    "runtime/imports/official_letters.py",
    "runtime/diagnostics/__init__.py",
    "runtime/diagnostics/support_bundle.py",
    "runtime/reply/stage_recovery.py",
    "runtime/incoming_media.py",
    "runtime/voice_clip.py",
    "runtime/original_client_media_http.py",
    "runtime/video_reply_settings.py",
}
PAYLOAD_EXCLUDED_ROOT_FILES = {
    "letter_pairs.json",
    "memory_store.json",
    "llm_config.json",
    # macOS desktop host only; never part of a Windows patch.
    "desktop_backend.py",
    "desktop_original_frontend.py",
}
# (parent directory name, file name) pairs that only the macOS desktop host uses.
PAYLOAD_EXCLUDED_NESTED_FILES = {
    ("contracts", "desktop_handshake.schema.json"),
}


class PatchInstallError(RuntimeError):
    """Stable user-facing installation error code."""


def stage_startup_video(destination: Path, source: Path | None, digest: str | None) -> None:
    """Explicit distributor input; never discover ignored workstation media."""
    if source is None and digest is None:
        return
    if source is None or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise PatchInstallError('STARTUP_VIDEO_INPUT_INVALID')
    source = Path(source).expanduser()
    if not source.is_file() or source.suffix.lower() != '.mp4' or _managed_entry_is_reparse(source.lstat()):
        raise PatchInstallError('STARTUP_VIDEO_INPUT_INVALID')
    target = destination / 'installer' / 'assets' / 'startup.mp4'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if _sha256(target) != digest:
        raise PatchInstallError('STARTUP_VIDEO_HASH_MISMATCH')
    with target.open('rb') as stream:
        if stream.read(12)[4:8] != b'ftyp':
            raise PatchInstallError('STARTUP_VIDEO_INPUT_INVALID')
    target.with_suffix('.json').write_text(json.dumps({
        'schema_version': 'olivia.startup-video.v1', 'path': 'installer/assets/startup.mp4',
        'sha256': digest, 'size_bytes': target.stat().st_size,
    }, sort_keys=True) + '\n', encoding='utf-8')


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _valid_sha256(value: object) -> bool:
    return isinstance(value, str) and bool(
        re.fullmatch(r"[0-9a-fA-F]{64}", value)
    )


def _load_json(path: Path, code: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PatchInstallError(code) from exc
    if not isinstance(value, dict):
        raise PatchInstallError(code)
    return value


def load_manifest(path: str | os.PathLike[str]) -> dict[str, Any]:
    value = _load_json(
        Path(path).expanduser().resolve(),
        "PATCH_MANIFEST_INVALID",
    )
    required = {
        "schema_version",
        "steam_app_id",
        "client_version",
        "feapp_sha256",
        "webplayer_sha256",
        "patch_mode",
        "live_status",
        "media_status",
    }
    if (
        set(value) != required
        or value["schema_version"] != MANIFEST_SCHEMA
        or value["steam_app_id"] != APP_ID
        or value["patch_mode"] != "isolated-copy"
        or not _valid_sha256(value["feapp_sha256"])
        or not _valid_sha256(value["webplayer_sha256"])
    ):
        raise PatchInstallError("PATCH_MANIFEST_INVALID")
    return value


def _steam_roots_from_vdf(steam_root: Path) -> list[Path]:
    roots = [steam_root]
    try:
        text = (
            steam_root / "steamapps" / "libraryfolders.vdf"
        ).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return roots
    roots.extend(
        Path(match.group(1).replace("\\\\", "\\"))
        for match in re.finditer(
            r'"path"\s+"([^"]+)"',
            text,
            flags=re.IGNORECASE,
        )
    )
    return roots


def discover_steam_install(
    library_roots: Iterable[Path] | None = None,
) -> Path:
    """Find AppID 4532590 from Steam registry/manifests without fixed drives."""

    roots = [Path(root) for root in (library_roots or [])]
    if not roots:
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Valve\Steam",
            ) as key:
                roots.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except (ImportError, OSError):
            pass
        roots.extend(
            Path(f"{drive}:/steam")
            for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ"
            if Path(f"{drive}:/steam").is_dir()
        )
    expanded: list[Path] = []
    for root in roots:
        expanded.extend(_steam_roots_from_vdf(root.expanduser().resolve()))
    seen: set[Path] = set()
    for root in expanded:
        root = root.resolve()
        if root in seen:
            continue
        seen.add(root)
        manifest = root / "steamapps" / f"appmanifest_{APP_ID}.acf"
        try:
            text = manifest.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = re.search(
            r'"installdir"\s+"([^"]+)"',
            text,
            flags=re.IGNORECASE,
        )
        if match:
            candidate = (
                root / "steamapps" / "common" / match.group(1)
            ).resolve()
            if candidate.is_dir():
                return candidate
    raise PatchInstallError("OFFICIAL_INSTALL_NOT_FOUND")


def validate_official_source(
    source: str | os.PathLike[str],
    manifest: dict[str, Any],
) -> tuple[str, Path, Path]:
    root = Path(source).expanduser().resolve()
    version = str(manifest["client_version"])
    version_root = root / version
    resources = version_root / "resources"
    required = (
        root / "launcher.exe",
        version_root / "Olivia.exe",
        resources / "feapp.dat",
        resources / "webplayer.dat",
    )
    if not all(path.is_file() for path in required):
        raise PatchInstallError("OFFICIAL_INSTALL_NOT_FOUND")
    feapp = required[2]
    webplayer = required[3]
    return version, feapp, webplayer


def _copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def _ignore_official_copy(directory: str, names: list[str]) -> set[str]:
    """Exclude repository/evidence caches that are never runtime assets."""

    excluded = {".git", ".evidence", ".pytest_cache", "__pycache__"}
    return {
        name
        for name in names
        if name in excluded or name.endswith(".pyc")
    }


def _is_non_runtime_payload_file(name: str) -> bool:
    lowered = name.lower()
    return (
        lowered == "pytest.ini"
        or (
            lowered.startswith("requirements-dev")
            and lowered.endswith(".txt")
        )
        or (lowered.startswith("test_") and lowered.endswith(".py"))
    )


def _ignore_payload_copy(directory: str, names: list[str], *, include_base_stickers=True) -> set[str]:
    excluded = _ignore_official_copy(directory, names)
    parent = Path(directory).name
    excluded.update(
        name for name in names if (parent, name) in PAYLOAD_EXCLUDED_NESTED_FILES
        or _is_non_runtime_payload_file(name) or (
            Path(name).suffix.lower() in IMAGE_SUFFIXES and not (
                include_base_stickers and Path(directory).name == 'letter_stickers' and name in DEFAULT_STICKER_FILES))
    )
    return excluded


def _git_tracked_payload_files(payload_root: Path) -> set[str] | None:
    """Return tracked paths for a clone/worktree, or None for an archive."""

    git_marker = payload_root / ".git"
    if not git_marker.exists() and payload_root.name == "client":
        git_marker = payload_root.parent / ".git"
    if not git_marker.is_dir() and not git_marker.is_file():
        return None
    try:
        result = subprocess.run(
            ["git", "-C", str(payload_root), "ls-files", "-z"],
            check=True,
            capture_output=True,
            timeout=10,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise PatchInstallError("PATCH_PAYLOAD_GIT_QUERY_FAILED") from exc
    output = result.stdout
    try:
        if isinstance(output, bytes):
            values = output.decode("utf-8").split("\0")
        elif isinstance(output, str):
            values = output.split("\0")
        else:
            raise TypeError("git ls-files returned no text")
    except (UnicodeError, TypeError) as exc:
        raise PatchInstallError("PATCH_PAYLOAD_GIT_QUERY_FAILED") from exc
    return {value for value in values if value}


def _payload_path_is_tracked(
    payload_root: Path,
    path: Path,
    tracked_files: set[str] | None,
) -> bool:
    if tracked_files is None:
        return True
    try:
        relative = path.resolve().relative_to(payload_root.resolve())
    except ValueError:
        return False
    return relative.as_posix() in tracked_files


def _payload_tree_contains_tracked(
    payload_root: Path,
    directory: Path,
    tracked_files: set[str] | None,
) -> bool:
    if tracked_files is None:
        return True
    try:
        relative = directory.resolve().relative_to(payload_root.resolve())
    except ValueError:
        return False
    prefix = relative.as_posix().rstrip("/") + "/"
    return any(path.startswith(prefix) for path in tracked_files)


def _ignore_tracked_payload_copy(
    payload_root: Path,
    tracked_files: set[str] | None,
    *, include_base_stickers=True,
):
    def ignore(directory: str, names: list[str]) -> set[str]:
        excluded = _ignore_payload_copy(directory, names, include_base_stickers=include_base_stickers)
        if tracked_files is None:
            return excluded
        directory_path = Path(directory)
        for name in names:
            source = directory_path / name
            if source.is_dir():
                if not _payload_tree_contains_tracked(
                    payload_root,
                    source,
                    tracked_files,
                ):
                    excluded.add(name)
            elif not _payload_path_is_tracked(
                payload_root,
                source,
                tracked_files,
            ):
                excluded.add(name)
        return excluded

    return ignore


def copy_project_payload(
    payload_root: Path,
    destination: Path,
    *, include_base_stickers=True,
) -> list[str]:
    """Copy project source/config scripts, never original or model payloads."""

    copied: list[str] = []
    tracked_files = _git_tracked_payload_files(payload_root)
    destination.mkdir(parents=True, exist_ok=True)
    for child in payload_root.iterdir():
        if child.name in {
            ".git",
            ".github",
            ".evidence",
            ".venv",
            "tests",
            "docs",
        }:
            continue
        if child.is_file() and (
            child.name in PAYLOAD_EXCLUDED_ROOT_FILES
            or _is_non_runtime_payload_file(child.name)
        ):
            continue
        target = destination / child.name
        if child.is_dir() and child.name in PAYLOAD_DIRS:
            shutil.copytree(
                child,
                target,
                dirs_exist_ok=True,
                ignore=_ignore_tracked_payload_copy(
                    payload_root,
                    tracked_files,
                    include_base_stickers=include_base_stickers,
                ),
            )
            copied.append(child.name + "/")
        elif child.is_file() and (
            child.name in PAYLOAD_ROOT_FILES
            or child.suffix.lower() in PAYLOAD_SUFFIXES
        ) and _payload_path_is_tracked(payload_root, child, tracked_files):
            _copy_file(child, target)
            copied.append(child.name)
    for relative in PAYLOAD_EXTRA_DIRS:
        source_dir = payload_root / Path(*relative.split("/"))
        if source_dir.is_dir() and _payload_tree_contains_tracked(
            payload_root,
            source_dir,
            tracked_files,
        ):
            target_dir = destination / Path(*relative.split("/"))
            shutil.copytree(
                source_dir,
                target_dir,
                dirs_exist_ok=True,
                ignore=_ignore_tracked_payload_copy(
                    payload_root,
                    tracked_files,
                    include_base_stickers=include_base_stickers,
                ),
            )
            copied.append(relative + "/")
    for relative in PAYLOAD_EXTRA_FILES:
        source_file = payload_root / Path(*relative.split("/"))
        if source_file.is_file() and _payload_path_is_tracked(
            payload_root,
            source_file,
            tracked_files,
        ):
            target_file = destination / Path(*relative.split("/"))
            _copy_file(source_file, target_file)
            copied.append(relative)
    if any(
        not (destination / name).is_file()
        for name in PAYLOAD_REQUIRED_ROOT_FILES
    ) or any(
        not (destination / Path(*relative.split("/"))).is_file()
        for relative in PAYLOAD_REQUIRED_RELATIVE_FILES
        if relative not in {"installer/olivia_launcher/Olivia.exe", "installer/olivia_launcher/Olivia.exe.sha256"}
    ):
        raise PatchInstallError("PATCH_PAYLOAD_INCOMPLETE")
    native = destination / "installer/olivia_launcher/Olivia.exe"
    if native.is_file() and not native.with_suffix(".exe.sha256").is_file():
        raise PatchInstallError("PATCH_PAYLOAD_INCOMPLETE")
    return sorted(copied)


def copy_official_runtime(
    source: Path,
    destination: Path,
    version: str,
) -> list[str]:
    """Copy only the Steam client runtime, never repository files beside it."""

    destination.mkdir(parents=True, exist_ok=True)
    launcher = source / "launcher.exe"
    version_root = source / version
    if not launcher.is_file() or not version_root.is_dir():
        raise PatchInstallError("OFFICIAL_INSTALL_NOT_FOUND")
    _copy_file(launcher, destination / "launcher.exe")
    shutil.copytree(
        version_root,
        destination / version,
        ignore=_ignore_official_copy,
    )
    return ["launcher.exe", version + "/"]


def _write_start_scripts(root: Path, port: int) -> None:
    from installer.native_launcher import install_native_launcher
    try:
        source = root / "local_backend/installer"
        native = source / "olivia_launcher/Olivia.exe"
        if not native.is_file():
            from installer.build_native_launcher import build_native_launcher
            build_native_launcher(source, native)
        install_native_launcher(root, root / "local_backend")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise PatchInstallError("NATIVE_LAUNCHER_INVALID") from exc
    launcher = root / "launcher" / "version_launcher.py"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    _copy_file(root / "local_backend" / "installer" / "version_launcher.py", launcher)
    _copy_file(
        root / "local_backend" / "installer" / "Create-Shortcut.ps1",
        launcher.parent / "Create-Shortcut.ps1",
    )
    _copy_file(
        root / "local_backend" / "installer" / "start_hidden.vbs.txt",
        launcher.parent / "start_hidden.vbs.txt",
    )
    (root / "START.cmd").write_text(
        f"@echo off\nsetlocal\nset ROOT=%~dp0\nset OLIVIA_PORT={port}\nset PYTHON_EXE=%ROOT%..\\runtime\\python-3.12.10-embed-amd64\\python.exe\nif not exist \"%PYTHON_EXE%\" (echo PYTHON_UNAVAILABLE & exit /b 2)\n\"%PYTHON_EXE%\" \"%ROOT%launcher\\version_launcher.py\" --install-root \"%ROOT%.\" start --port %OLIVIA_PORT%\nexit /b %ERRORLEVEL%\n",
        encoding="utf-8",
    )
    hidden_launcher = (
        root / "local_backend" / "installer" / "start_hidden.vbs.txt"
    ).read_text(encoding="utf-8")
    (root / "START.vbs").write_text(
        hidden_launcher,
        encoding="utf-16",
    )
    (root / "UNINSTALL.cmd").write_text(
        "@echo off\nsetlocal EnableDelayedExpansion\nset ROOT=%~dp0\nset PYTHON_EXE=%ROOT%..\\runtime\\python-3.12.10-embed-amd64\\python.exe\nif not exist \"%PYTHON_EXE%\" (echo PYTHON_UNAVAILABLE & exit /b 2)\n\"%PYTHON_EXE%\" \"%ROOT%launcher\\version_launcher.py\" --install-root \"%ROOT%.\" uninstall --apply\nset EXIT_CODE=!ERRORLEVEL!\nif not !EXIT_CODE! EQU 0 exit /b !EXIT_CODE!\nstart \"\" /b \"%ComSpec%\" /d /c \"ping.exe 127.0.0.1 -n 2 >nul & del /f /q ^\"%~f0^\"\"\nexit /b 0\n",
        encoding="utf-8",
    )
    (root / "CONFIGURE.cmd").write_text(
        "@echo off\nsetlocal\nset ROOT=%~dp0\nset PYTHON_EXE=%ROOT%..\\runtime\\python-3.12.10-embed-amd64\\python.exe\nif not exist \"%PYTHON_EXE%\" (echo PYTHON_UNAVAILABLE & exit /b 2)\n\"%PYTHON_EXE%\" \"%ROOT%launcher\\version_launcher.py\" --install-root \"%ROOT%.\" configure\nexit /b %ERRORLEVEL%\n",
        encoding="utf-8",
    )


def _managed_entry_metadata(path: Path) -> os.stat_result | None:
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def _managed_entry_is_reparse(metadata: os.stat_result) -> bool:
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def _preserved_only_install_root(target: Path) -> bool:
    """Accept an uninstalled root only when every entry is preserved user state."""

    metadata = _managed_entry_metadata(target)
    if (
        metadata is None
        or not stat.S_ISDIR(metadata.st_mode)
        or _managed_entry_is_reparse(metadata)
    ):
        return False
    allowed = set(PRESERVED_PATHS)
    try:
        entries = tuple(target.iterdir())
    except OSError:
        return False
    for entry in entries:
        entry_metadata = _managed_entry_metadata(entry)
        if (
            entry.name not in allowed
            or entry_metadata is None
            or not stat.S_ISDIR(entry_metadata.st_mode)
            or _managed_entry_is_reparse(entry_metadata)
        ):
            return False
    return True


def _refresh_existing_install(
    target: Path,
    payload: Path,
    marker: dict[str, Any],
    port: int,
) -> dict[str, Any]:
    """Atomically refresh managed launch payload without touching user data."""

    staging = target.parent / f".{target.name}.payload-staging-{uuid.uuid4().hex}"
    rollback = staging / ".rollback"
    published: list[Path] = []
    backed_up: list[tuple[Path, Path]] = []
    preserve_rollback = False
    names = (
        "local_backend",
        "launcher",
        "Olivia.exe",
        "olivia.ico",
        "START.cmd",
        "START.vbs",
        "CONFIGURE.cmd",
        "UNINSTALL.cmd",
        MARKER_NAME,
    )
    retired_names = (".olivia-update-state.json", "versions")
    try:
        copied = copy_project_payload(payload, staging / "local_backend")
        _write_start_scripts(staging, port)
        refreshed = {
            **marker,
            "owned_paths": list(OWNED_PATHS),
            "preserved_paths": list(PRESERVED_PATHS),
            "payload_entries": copied,
            "port": port,
        }
        (staging / MARKER_NAME).write_text(
            json.dumps(refreshed, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        rollback.mkdir()
        for name in retired_names:
            active = target / name
            backup = rollback / name
            metadata = _managed_entry_metadata(active)
            if metadata is not None:
                if _managed_entry_is_reparse(metadata):
                    raise OSError("managed update state is a reparse point")
                os.replace(active, backup)
                backed_up.append((active, backup))
        for name in names:
            active = target / name
            staged = staging / name
            backup = rollback / name
            if active.exists():
                os.replace(active, backup)
                backed_up.append((active, backup))
            os.replace(staged, active)
            published.append(active)
        return refreshed
    except OSError as exc:
        try:
            for active in reversed(published):
                if active.is_dir():
                    shutil.rmtree(active)
                else:
                    active.unlink(missing_ok=True)
            for active, backup in reversed(backed_up):
                if _managed_entry_metadata(backup) is not None:
                    os.replace(backup, active)
        except OSError as rollback_error:
            # Never discard the only old payload when a locked file prevents recovery.
            preserve_rollback = True
            raise PatchInstallError("PATCH_PAYLOAD_ROLLBACK_FAILED") from rollback_error
        raise PatchInstallError("PATCH_PAYLOAD_REFRESH_FAILED") from exc
    finally:
        if not preserve_rollback:
            shutil.rmtree(staging, ignore_errors=True)


def _read_marker(path: Path) -> dict[str, Any]:
    marker = _load_json(path, "PATCH_MARKER_INVALID")
    if (
        marker.get("schema_version") != "olivia.full-patch.install.v2"
        or marker.get("owned_root") != str(path.parent.resolve())
    ):
        raise PatchInstallError("PATCH_MARKER_INVALID")
    return marker


def _marker_matches_current_install(
    marker: dict[str, Any],
    source_feapp_sha256: str,
    source_webplayer_sha256: str,
) -> bool:
    return (
        marker.get("official_feapp_sha256")
        == source_feapp_sha256
        and marker.get("official_webplayer_sha256")
        == source_webplayer_sha256
        and marker.get("original_client_only") is True
        and marker.get("companion_settings_embedded") is True
        and marker.get("webplayer_local_media") is True
    )


def install_full_patch(
    official_source: str | os.PathLike[str],
    destination: str | os.PathLike[str],
    payload_root: str | os.PathLike[str],
    manifest_path: str | os.PathLike[str],
    *,
    port: int = 8899,
) -> dict[str, Any]:
    manifest = load_manifest(manifest_path)
    source = Path(official_source).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    payload = Path(payload_root).expanduser().resolve()
    version, source_feapp, source_webplayer = validate_official_source(
        source,
        manifest,
    )
    source_feapp_sha256 = _sha256(source_feapp)
    source_webplayer_sha256 = _sha256(source_webplayer)
    if target == source or target in source.parents or source in target.parents:
        raise PatchInstallError("INSTALL_ROOT_OVERLAPS_OFFICIAL")
    marker_path = target / MARKER_NAME
    reusing_preserved_root = False
    if target.exists():
        if marker_path.is_file():
            marker = _read_marker(marker_path)
            if _marker_matches_current_install(
                marker,
                source_feapp_sha256,
                source_webplayer_sha256,
            ):
                refreshed = _refresh_existing_install(target, payload, marker, port)
                return {"status": "ALREADY_INSTALLED", **refreshed}
        if not marker_path.exists() and _preserved_only_install_root(target):
            reusing_preserved_root = True
        else:
            raise PatchInstallError("INSTALL_ROOT_ALREADY_EXISTS")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
    staging = target
    operation = "copy_client"
    try:
        copied_runtime = copy_official_runtime(
            source,
            staging / "app",
            version,
        )
        operation = "copy_backend"
        copied = copy_project_payload(payload, staging / "local_backend")
        resources = staging / "app" / version / "resources"
        feapp = resources / "feapp.dat"
        webplayer = resources / "webplayer.dat"
        if (
            _sha256(feapp).lower()
            != source_feapp_sha256.lower()
            or _sha256(webplayer).lower()
            != source_webplayer_sha256.lower()
        ):
            raise PatchInstallError("STAGED_COPY_VERIFICATION_FAILED")
        if not 1 <= port <= 65535:
            raise PatchInstallError("INVALID_PORT")

        base_http = f"http://127.0.0.1:{port}"
        operation = "patch_resources"
        try:
            if version != "0.0.9.627":
                raise LocalLoginPatchError("LOCAL_LOGIN_UNSUPPORTED_CLIENT")
            local_login_patch = apply_local_login(staging)
        except LocalLoginPatchError as exc:
            raise PatchInstallError(str(exc)) from exc
        try:
            navigation_manifest = (
                staging / "local_backend" / "installer" / COMPATIBILITY_MANIFEST_NAME
            )
            if navigation_manifest.is_file():
                patch_native_navigation(staging / "app" / version, work_root=staging)
            endpoint_patch = patch_feapp(
                feapp,
                f"ws://127.0.0.1:{port}/ws",
                work_root=resources,
            )
            settings_patch = patch_companion_settings(
                feapp,
                base_http,
                work_root=resources,
            )
            from installer.patch_letter_stickers import patch_letter_stickers
            patch_letter_stickers(feapp)
            from installer.patch_native_locale import patch_native_locale
            patch_native_locale(feapp)
            player_patch = patch_webplayer(
                webplayer,
                work_root=resources,
            )
        except (
            ValueError,
            CompanionSettingsPatchError,
            NativeNavigationPatchError,
            WebPlayerPatchError,
        ) as exc:
            raise PatchInstallError("UNSUPPORTED_OFFICIAL_VERSION") from exc

        operation = "finalize"
        _write_start_scripts(staging, port)
        (staging / "data").mkdir(exist_ok=True)
        marker = {
            "schema_version": "olivia.full-patch.install.v2",
            "steam_app_id": APP_ID,
            "client_version": version,
            "official_source": str(source),
            "owned_root": str(target),
            "official_feapp_sha256": source_feapp_sha256,
            "patched_feapp_sha256": _sha256(feapp),
            "backup_feapp_sha256": endpoint_patch["backup_sha256"],
            "companion_backup_feapp_sha256": settings_patch[
                "backup_sha256"
            ],
            "companion_settings_status": settings_patch["status"],
            "companion_settings_ui_version": settings_patch["ui_version"],
            "official_webplayer_sha256": source_webplayer_sha256,
            "patched_webplayer_sha256": _sha256(webplayer),
            "backup_webplayer_sha256": player_patch["backup_sha256"],
            "webplayer_patch_status": player_patch["status"],
            "original_client_only": True,
            "local_login_patch_status": local_login_patch,
            "companion_settings_embedded": True,
            "webplayer_local_media": True,
            "port": port,
            "owned_paths": list(OWNED_PATHS),
            "preserved_paths": list(PRESERVED_PATHS),
            "runtime_entries": copied_runtime,
            "payload_entries": copied,
            "live_status": manifest["live_status"],
            "media_status": manifest["media_status"],
        }
        (staging / MARKER_NAME).write_text(
            json.dumps(
                marker,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
    except Exception as exc:
        # Capture before rollback frees the partial copy and changes free space.
        storage = {"operation": operation}
        for label, location in (("destination", target), ("payload", payload)):
            try:
                while not location.exists() and location != location.parent:
                    location = location.parent
                storage[label + "_free_bytes"] = shutil.disk_usage(location).free
            except OSError:
                pass
        exc.install_storage = storage
        if staging.exists():
            if reusing_preserved_root:
                try:
                    remove_owned_targets(staging)
                except ValueError as rollback_exc:
                    raise PatchInstallError("PATCH_ROLLBACK_FAILED") from rollback_exc
            else:
                shutil.rmtree(staging)
        raise
    return {"status": "INSTALLED", **marker}


def uninstall_full_patch(
    installation: str | os.PathLike[str],
    *,
    apply: bool = False,
) -> dict[str, Any]:
    root = Path(installation).expanduser().absolute()
    marker_path = root / MARKER_NAME
    if not root.is_dir() or not marker_path.is_file():
        raise PatchInstallError("PATCH_MARKER_NOT_FOUND")
    marker = _read_marker(marker_path)
    try:
        safe_owned_targets(root)
    except ValueError as exc:
        raise PatchInstallError("PATCH_MARKER_INVALID") from exc
    plan = {
        "status": "UNINSTALLED" if apply else "DRY_RUN",
        "owned_paths": list(OWNED_PATHS),
        "preserved_paths": list(PRESERVED_PATHS),
    }
    if not apply:
        return plan
    try:
        remove_owned_targets(root)
    except ValueError as exc:
        raise PatchInstallError("PATCH_MARKER_INVALID") from exc
    return plan
