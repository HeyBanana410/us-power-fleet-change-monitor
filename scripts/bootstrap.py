"""Initialize a cloned template in-place with project-specific identifiers."""
import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPLACEMENTS = {"__ACTOR_SLUG__": "actor_slug", "__ACTOR_TITLE__": "actor_title",
                "__EVENT_NAME__": "event_name", "__KV_STORE_NAME__": "kv_store_name"}
TEXT_SUFFIXES = {".py", ".json", ".md", ".yml", ".yaml", ".toml", ".txt"}


def bootstrap(slug: str, title: str, event: str) -> list[Path]:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("slug must be lowercase kebab-case")
    if not title.strip() or not event.strip():
        raise ValueError("title and event must not be empty")
    values = {"__ACTOR_SLUG__": slug, "__ACTOR_TITLE__": title.strip(),
              "__EVENT_NAME__": event.strip(), "__KV_STORE_NAME__": f"{slug}-dedup"}
    changed = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if any(part in {".git", ".venv", "__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        updated = text
        for marker, value in values.items():
            updated = updated.replace(marker, value)
        if updated != text:
            path.write_text(updated, encoding="utf-8", newline="\n")
            changed.append(path)
    instructions = ROOT / "TEMPLATE.md"
    instructions.unlink(missing_ok=True)
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--event", required=True)
    args = parser.parse_args()
    changed = bootstrap(args.slug, args.title, args.event)
    print(f"Initialized {args.slug}; updated {len(changed)} files.")


if __name__ == "__main__":
    main()
