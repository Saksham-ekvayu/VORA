import os
import pathlib
import shutil


def remove_venvs(base_dir) -> bool:
    base_path = pathlib.Path(base_dir)

    print()
    print("=" * 60)
    print("Removing Virtual Environments")
    print("=" * 60)
    print()
    print(f"Scanning for 'venv' or '.venv' directories in {base_path}...")
    print()

    count = 0
    failed = False
    # Walk through the directory tree
    for root, dirs, _ in os.walk(base_dir):
        # Ignore specific folders to speed up the process
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]

        for d in dirs[:]:
            if d in ("venv", ".venv"):
                venv_path = os.path.join(root, d)
                print(f"Removing {venv_path}...")
                try:
                    # Remove the virtual environment directory
                    shutil.rmtree(venv_path)
                    print("  OK.")
                    count += 1
                    # Remove from dirs so os.walk doesn't try to traverse into it
                    dirs.remove(d)
                except OSError as e:
                    print(f"  ERROR: {e}")
                    if isinstance(e, PermissionError):
                        print("  Close processes using this virtual environment and retry.")
                    failed = True

    print()
    print("=" * 60)
    print(f"Done! Removed {count} virtual environment(s).")
    print("=" * 60)
    print()
    return not failed


if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repository_root = os.path.dirname(script_dir)

    backend_removed = remove_venvs(os.path.join(repository_root, "backend"))
    gateway_removed = remove_venvs(os.path.join(repository_root, "gateway"))
    raise SystemExit(0 if backend_removed and gateway_removed else 1)
