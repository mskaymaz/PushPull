"""Automatic GitHub Release synchronization during Push and Pull steps."""

from __future__ import annotations

from pathlib import Path

from src.services.release_service import (
    PUBLIC_RELEASE_REPO,
    _get_release_assets,
    _is_generic_binary_name,
    build_standard_binary_name,
    detect_repo_slug,
    download_latest_release,
    find_latest_release_tag,
    suggest_artifact,
    suggest_tag,
    upload_release,
)


def _resolve_target(
    repo_path: str | Path,
    release_target: str,
) -> tuple[str, str, bool]:
    """Return (effective_target, target_repo_slug, is_public)."""
    effective = release_target if release_target in ("self", "msklabsapps") else "self"
    if effective == "msklabsapps":
        return effective, PUBLIC_RELEASE_REPO, True
    return effective, detect_repo_slug(repo_path) or "", False


def _resolve_dest_dir(
    repo_path: str | Path,
    release_dir: str,
    asset_name: str = "",
) -> Path:
    """Return a git-safe local destination directory for pulled release binaries."""
    if release_dir.strip():
        saved = Path(release_dir.strip())
        if saved.is_dir():
            return saved
    existing = suggest_artifact(repo_path, "")
    if existing:
        return Path(existing).parent
    root = Path(repo_path)
    ext = Path(asset_name).suffix.lower()
    if ext == ".apk" and (root / "pubspec.yaml").is_file():
        return root / "build" / "app" / "outputs" / "flutter-apk"
    if ext == ".exe" and (root / "pubspec.yaml").is_file():
        return root / "build" / "windows" / "x64" / "runner" / "Release"
    return root / "dist"


def sync_release_on_push(
    repo_path: str | Path,
    repo_name: str,
    release_target: str = "",
    release_dir: str = "",
) -> tuple[bool, str, list[str]]:
    """Upload the latest local compiled binary to GitHub Releases after git push."""
    name = repo_name.strip() or Path(repo_path).name
    artifact_str = suggest_artifact(repo_path, release_dir)
    if not artifact_str:
        return True, "", ["[RELEASE-PUSH] Yerel derlenmiş dosya (.exe/.apk) bulunamadı, atlandı."]

    artifact = Path(artifact_str)
    local_size = artifact.stat().st_size
    size_mb = local_size / (1024 * 1024)

    effective_target, target_repo, is_public = _resolve_target(repo_path, release_target)
    if not target_repo:
        return True, "", ["[RELEASE-PUSH] GitHub origin bulunamadı, release yükleme atlandı."]

    latest_tag = find_latest_release_tag(name, target_repo, is_public)
    if latest_tag:
        assets = _get_release_assets(latest_tag, target_repo)
        if any(int(a.get("size") or 0) == local_size for a in assets):
            return (
                True,
                f"Release güncel ({latest_tag})",
                [
                    f"[RELEASE-PUSH] {artifact.name} ({size_mb:.1f} MB) uzak release "
                    f"({latest_tag}) ile aynı boyutta, tekrar yüklenmedi."
                ],
            )

    tag = suggest_tag(name, effective_target)
    logs = [
        f"[RELEASE-PUSH] {artifact.name} ({size_mb:.1f} MB) -> {target_repo} ({tag}) yükleniyor..."
    ]
    ok, msg = upload_release(
        target_repo=target_repo,
        tag=tag,
        file_path=str(artifact),
        repo_name=name,
    )
    if ok:
        logs.append(f"[RELEASE-PUSH] Yüklendi: {msg}")
        return True, f"Release yüklendi ({tag})", logs

    logs.append(f"[RELEASE-PUSH HATA] {msg}")
    return False, f"Release yüklenemedi: {msg}", logs


def sync_release_on_pull(
    repo_path: str | Path,
    repo_name: str,
    release_target: str = "",
    release_dir: str = "",
) -> tuple[bool, str, list[str]]:
    """Download the latest remote release binary into local dist/ after git pull."""
    name = repo_name.strip() or Path(repo_path).name
    effective_target, target_repo, is_public = _resolve_target(repo_path, release_target)
    if not target_repo:
        return True, "", ["[RELEASE-PULL] GitHub origin bulunamadı, release indirme atlandı."]

    latest_tag = find_latest_release_tag(name, target_repo, is_public)
    if not latest_tag and release_target not in ("self", "msklabsapps"):
        public_tag = find_latest_release_tag(name, PUBLIC_RELEASE_REPO, True)
        if public_tag:
            effective_target = "msklabsapps"
            target_repo = PUBLIC_RELEASE_REPO
            is_public = True
            latest_tag = public_tag

    if not latest_tag:
        return True, "", [f"[RELEASE-PULL] {target_repo} üzerinde release bulunamadı, atlandı."]

    assets = _get_release_assets(latest_tag, target_repo)
    if not assets:
        return True, "", [f"[RELEASE-PULL] {latest_tag} içinde indirilebilir dosya yok, atlandı."]

    asset = assets[0]
    asset_name = str(asset.get("name") or f"{latest_tag}.bin")
    expected_size = int(asset.get("size") or 0)
    dest_dir = _resolve_dest_dir(repo_path, release_dir, asset_name)

    local_name = (
        build_standard_binary_name(name, latest_tag, Path(asset_name).suffix or ".bin")
        if _is_generic_binary_name(asset_name, name)
        else asset_name
    )
    for candidate in (dest_dir / local_name, dest_dir / asset_name):
        if expected_size > 0 and candidate.is_file() and candidate.stat().st_size == expected_size:
            return (
                True,
                f"Release güncel ({latest_tag})",
                [
                    f"[RELEASE-PULL] {candidate.name} yerel klasörde zaten güncel "
                    f"({latest_tag}), indirme atlandı."
                ],
            )

    ok, tag, msg = download_latest_release(
        repo_name=name,
        repo_path=repo_path,
        target=effective_target,
        dest_dir=str(dest_dir),
    )
    if ok:
        return True, f"Release indirildi ({tag})", [f"[RELEASE-PULL] {msg}"]
    return False, f"Release indirilemedi: {msg}", [f"[RELEASE-PULL HATA] {msg}"]
