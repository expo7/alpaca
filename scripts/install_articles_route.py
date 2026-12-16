"""Serve generated Quantelle article pages as HTML without changing API or SPA routes.

Run with sudo on the Quantelle server. Leaves the existing SPA and API rules intact.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HUB_ROUTES = """    location = /articles {
        try_files /articles/index.html =404;
    }

    location = /articles/ {
        try_files /articles/index.html =404;
    }

"""
ARTICLE_ROUTE = """    location ^~ /articles/ {
        # Published article files have extensionless slugs.
        default_type text/html;
        try_files $uri =404;
    }

"""
NEEDLE = "    location / {\n        try_files $uri /index.html;"


def patched_config(text):
    if text.count(NEEDLE) != 1 or text.count("server_name quantelle.io www.quantelle.io;") != 1:
        raise RuntimeError("Unexpected Nginx config; inspect it before changing the article route")
    if ARTICLE_ROUTE in text:
        if HUB_ROUTES not in text:
            raise RuntimeError("Article route exists with an unexpected hub configuration")
        return text
    if "location ^~ /articles/" in text or "location /articles/" in text:
        raise RuntimeError("An unfamiliar article route already exists; inspect it before changing it")
    if HUB_ROUTES in text:
        return text.replace(HUB_ROUTES, HUB_ROUTES + ARTICLE_ROUTE, 1)
    if "location = /articles" in text:
        raise RuntimeError("An unfamiliar article hub route already exists")
    return text.replace(NEEDLE, HUB_ROUTES + ARTICLE_ROUTE + NEEDLE, 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Write, test, and reload Nginx")
    args = parser.parse_args()
    matches = [p.resolve() for p in Path("/etc/nginx/sites-enabled").iterdir()
               if p.is_file() and "server_name quantelle.io www.quantelle.io;" in p.read_text()]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one Quantelle Nginx config; found {len(matches)}")
    path = matches[0]
    original = path.read_text()
    updated = patched_config(original)
    if updated == original:
        print("The /articles HTML routes are already installed")
        return
    if not args.apply:
        print(f"Ready to add exact /articles routes to {path}; rerun with --apply")
        return
    if os.geteuid() != 0:
        raise RuntimeError("Applying the Nginx route requires sudo")
    backup_directory = Path("/var/backups/quantelle-nginx")
    backup_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=backup_directory, prefix=f"{path.name}.", delete=False) as output:
        backup = Path(output.name)
        # Keep the backup out of Nginx include directories and readable only by root.
        output.write(path.read_bytes())
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as output:
            temporary = Path(output.name)
            output.write(updated)
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
        temporary = None
        subprocess.run(["nginx", "-t"], check=True)
        subprocess.run(["systemctl", "reload", "nginx"], check=True)
    except Exception:
        shutil.copy2(backup, path)
        subprocess.run(["nginx", "-t"], check=True)
        subprocess.run(["systemctl", "reload", "nginx"], check=True)
        raise
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    print("Installed /articles route; backup:", backup)


if __name__ == "__main__":
    main()
