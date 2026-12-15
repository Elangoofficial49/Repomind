import os
from pathlib import Path

from git import Repo

CACHE_DIR = Path("repos_cache")

IGNORED_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".next", ".idea", ".vscode", "target", "chroma_db", "coverage",
}
IGNORED_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}

LANGUAGES = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".java": "java",
    ".dart": "dart", ".md": "markdown", ".html": "html", ".css": "css",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".sql": "sql",
}

MAX_FILE_BYTES = 200_000  # periya generated files skip panna


def repo_name_from_url(url: str) -> str:
    name = url.rstrip("/").split("/")[-1]
    return name[:-4] if name.endswith(".git") else name


def clone_repo(url: str) -> Path:
    """Repo-va repos_cache folder-la clone pannum. Already irundha reuse pannum."""
    CACHE_DIR.mkdir(exist_ok=True)
    dest = CACHE_DIR / repo_name_from_url(url)
    if dest.exists():
        print(f"Already cloned: {dest}")
        return dest
    print(f"Cloning {url} ...")
    Repo.clone_from(url, dest, depth=1)
    return dest


def is_binary(path: Path) -> bool:
    with open(path, "rb") as f:
        return b"\x00" in f.read(1024)


def list_code_files(repo_path: Path) -> list[dict]:
    """Useful code/text files mattum return pannum."""
    files = []
    for root, dirs, names in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]  # ignored folders ulla pogaadhu
        for name in names:
            if name in IGNORED_FILES:
                continue
            path = Path(root) / name
            ext = path.suffix.lower()
            if ext not in LANGUAGES:
                continue
            size = path.stat().st_size
            if size == 0 or size > MAX_FILE_BYTES:
                continue
            if is_binary(path):
                continue
            files.append({
                "path": path.relative_to(repo_path).as_posix(),
                "language": LANGUAGES[ext],
                "size": size,
            })
    return sorted(files, key=lambda f: f["path"])


def read_file(repo_path: Path, rel_path: str) -> str:
    return (repo_path / rel_path).read_text(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    import sys
    from collections import Counter

    url = sys.argv[1]
    repo = clone_repo(url)
    files = list_code_files(repo)

    print(f"\nTotal files kept: {len(files)}")
    for lang, count in Counter(f["language"] for f in files).most_common():
        print(f"  {lang}: {count}")
    print("\nFirst 50 files:")
    for f in files[:50]:
        print(f"  {f['path']} ({f['size']} bytes)")