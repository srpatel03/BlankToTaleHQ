"""Automated Pydantic v2 validator for BlankToTaleHQ story JSON files.

Usage:
    python scripts/validate_stories.py
    python scripts/validate_stories.py --file data/stories/sci_fi_space.json
"""

from __future__ import annotations

import argparse
import json
import re
import string
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

ROOT_DIR = Path(__file__).resolve().parent.parent
STORIES_DIR = ROOT_DIR / "data" / "stories"
KEY_PATTERN = re.compile(r"^[a-z0-9_]+$")
FORBIDDEN_TERMS = ("mad libs", "madlibs")


def classify_tier(blank_count: int) -> str:
    """Classify a story into a length tier based on number of blanks."""
    if 6 <= blank_count <= 9:
        return "quick"
    if 10 <= blank_count <= 14:
        return "standard"
    if 15 <= blank_count <= 20:
        return "epic"
    raise ValueError(f"Blank count {blank_count} is outside valid range 6-20.")


class BlankItem(BaseModel):
    key: str
    label: str
    hint: str

    @field_validator("key")
    @classmethod
    def validate_key(cls, value: str) -> str:
        if not KEY_PATTERN.match(value):
            raise ValueError(
                f"Blank key {value!r} must match ^[a-z0-9_]+$ (lowercase alphanumeric/underscore)."
            )
        return value

    @field_validator("label", "hint")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace.")
        return stripped


class Story(BaseModel):
    id: str
    title: str
    category: str
    blanks: list[BlankItem] = Field(..., min_length=6, max_length=20)
    template: str

    @field_validator("id")
    @classmethod
    def validate_id(cls, value: str) -> str:
        if not KEY_PATTERN.match(value):
            raise ValueError(
                f"Story id {value!r} must match ^[a-z0-9_]+$ (lowercase alphanumeric/underscore)."
            )
        return value

    @field_validator("title", "category")
    @classmethod
    def validate_text_fields(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be empty or whitespace.")
        return stripped

    @field_validator("template")
    @classmethod
    def validate_template_paragraphs(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Template must not be empty.")
        paragraphs = [p.strip() for p in stripped.split("\n\n")]
        if any(not p for p in paragraphs):
            raise ValueError("Template contains an empty paragraph between '\\n\\n' breaks.")
        if not (2 <= len(paragraphs) <= 6):
            raise ValueError(
                f"Template must have 2 to 6 paragraphs separated by '\\n\\n', found {len(paragraphs)}."
            )
        return stripped

    @model_validator(mode="after")
    def validate_placeholders_and_branding(self) -> "Story":
        blank_keys = [b.key for b in self.blanks]
        if len(blank_keys) != len(set(blank_keys)):
            dupes = sorted({k for k in blank_keys if blank_keys.count(k) > 1})
            raise ValueError(f"Duplicate blank keys within story '{self.id}': {dupes}")

        formatter = string.Formatter()
        template_keys: list[str] = []
        try:
            for _literal, field_name, format_spec, conversion in formatter.parse(self.template):
                if field_name is None:
                    continue
                if field_name == "":
                    raise ValueError(f"Story '{self.id}' contains an unnamed '{{}}' placeholder.")
                if conversion is not None:
                    raise ValueError(
                        f"Story '{self.id}' placeholder '{{{field_name}!{conversion}}}' must not use conversion flags."
                    )
                if format_spec:
                    raise ValueError(
                        f"Story '{self.id}' placeholder '{{{field_name}:{format_spec}}}' must not use format specs."
                    )
                if not KEY_PATTERN.match(field_name):
                    raise ValueError(
                        f"Story '{self.id}' placeholder '{{{field_name}}}' is not a valid key (^[a-z0-9_]+$)."
                    )
                template_keys.append(field_name)
        except ValueError as exc:
            raise ValueError(f"Invalid template syntax in story '{self.id}': {exc}") from exc

        blank_key_set = set(blank_keys)
        template_key_set = set(template_keys)
        missing_in_blanks = sorted(template_key_set - blank_key_set)
        unused_in_template = sorted(blank_key_set - template_key_set)
        if missing_in_blanks:
            raise ValueError(
                f"Story '{self.id}' uses undeclared template placeholders: {missing_in_blanks}"
            )
        if unused_in_template:
            raise ValueError(
                f"Story '{self.id}' defines unused blanks not present in template: {unused_in_template}"
            )

        sample_map = {b.key: "SAMPLE" for b in self.blanks}
        try:
            self.template.format(**sample_map)
        except Exception as exc:
            raise ValueError(f"Story '{self.id}' failed sample formatting: {exc}") from exc

        combined_lower = f"{self.title}\n{self.template}".lower()
        for term in FORBIDDEN_TERMS:
            if term in combined_lower:
                raise ValueError(
                    f"Story '{self.id}' contains forbidden trademarked term {term!r}."
                )

        return self


def count_tiers(stories: list[Story]) -> dict[str, int]:
    counts = {"quick": 0, "standard": 0, "epic": 0}
    for story in stories:
        counts[classify_tier(len(story.blanks))] += 1
    return counts


def validate_file(path: Path) -> tuple[list[Story], list[str]]:
    errors: list[str] = []
    stories: list[Story] = []

    if not path.exists():
        return stories, [f"File not found: {path}"]

    try:
        raw: Any = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return stories, [f"{path.name}: failed to parse JSON: {exc}"]

    if not isinstance(raw, list):
        return stories, [f"{path.name}: root JSON value must be a list of story objects."]

    if len(raw) < 20:
        errors.append(f"{path.name}: expected at least 20 stories, found {len(raw)}.")

    file_ids: set[str] = set()
    file_titles: set[str] = set()
    categories: set[str] = set()

    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            errors.append(f"{path.name}[{idx}]: story entry must be a JSON object.")
            continue
        try:
            story = Story.model_validate(item)
        except ValidationError as exc:
            story_id = item.get("id", f"index_{idx}")
            details = "; ".join(
                f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
            )
            errors.append(f"{path.name}[{idx}] ({story_id}): {details}")
            continue

        if story.id in file_ids:
            errors.append(f"{path.name}: duplicate story id '{story.id}' within file.")
        file_ids.add(story.id)

        title_norm = story.title.casefold()
        if title_norm in file_titles:
            errors.append(f"{path.name}: duplicate story title '{story.title}' within file.")
        file_titles.add(title_norm)

        categories.add(story.category)
        stories.append(story)

    if len(categories) > 1:
        errors.append(
            f"{path.name}: all stories in a category file must share one category, found {sorted(categories)}."
        )

    return stories, errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate BlankToTaleHQ story JSON library.")
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help="Validate a single story JSON file instead of the full library.",
    )
    args = parser.parse_args()

    if args.file is not None:
        target = args.file if args.file.is_absolute() else (Path.cwd() / args.file)
        stories, errors = validate_file(target)
        category_label = stories[0].category if stories else "N/A"
        tiers = count_tiers(stories)
        print(
            f"File: {target.name} | Category: {category_label} | Valid stories: {len(stories)} "
            f"(Quick: {tiers['quick']}, Standard: {tiers['standard']}, Epic: {tiers['epic']})"
        )
        if errors:
            print("\nVALIDATION ERRORS:")
            for err in errors:
                print(f"  - {err}")
            return 1
        print(f"PASS: {len(stories)}/{len(stories)} stories in {target.name} passed all checks.")
        return 0

    if not STORIES_DIR.exists():
        print(f"FAIL: Stories directory not found: {STORIES_DIR}")
        return 1

    json_files = sorted(STORIES_DIR.glob("*.json"))
    all_errors: list[str] = []
    if len(json_files) < 14:
        all_errors.append(f"Expected at least 14 category JSON files, found {len(json_files)}.")

    global_ids: dict[str, str] = {}
    global_titles: dict[str, str] = {}
    summary_rows: list[tuple[str, str, int, int, int, int, int, int]] = []
    total_valid = 0
    global_tiers = {"quick": 0, "standard": 0, "epic": 0}

    for path in json_files:
        stories, file_errors = validate_file(path)
        all_errors.extend(file_errors)

        tiers = count_tiers(stories)
        for tier_key in global_tiers:
            global_tiers[tier_key] += tiers[tier_key]
            if tiers[tier_key] < 1:
                all_errors.append(
                    f"{path.name}: expected at least 1 '{tier_key}' tier story, found {tiers[tier_key]}."
                )

        for story in stories:
            if story.id in global_ids:
                all_errors.append(
                    f"Global duplicate id '{story.id}' in {path.name} and {global_ids[story.id]}."
                )
            else:
                global_ids[story.id] = path.name

            title_norm = story.title.casefold()
            if title_norm in global_titles:
                all_errors.append(
                    f"Global duplicate title '{story.title}' in {path.name} and {global_titles[title_norm]}."
                )
            else:
                global_titles[title_norm] = path.name

        total_valid += len(stories)
        cat_name = stories[0].category if stories else "(invalid)"
        min_blanks = min((len(s.blanks) for s in stories), default=0)
        max_blanks = max((len(s.blanks) for s in stories), default=0)
        summary_rows.append(
            (path.name, cat_name, tiers["quick"], tiers["standard"], tiers["epic"], len(stories), min_blanks, max_blanks)
        )

    if total_valid < 350:
        all_errors.append(f"Expected at least 350 total valid stories, found {total_valid}.")
    for tier_key, count in global_tiers.items():
        if count == 0:
            all_errors.append(f"Global length tier '{tier_key}' has 0 stories.")

    print("=" * 98)
    print(f"{'File':<32} {'Category':<26} {'Quick':>5} {'Std':>5} {'Epic':>5} {'Total':>6} {'Blanks':>9}")
    print("-" * 98)
    for fname, cat, q, std, epic, count, bmin, bmax in summary_rows:
        b_range = f"{bmin}-{bmax}" if count else "-"
        print(f"{fname:<32} {cat:<26} {q:>5} {std:>5} {epic:>5} {count:>6} {b_range:>9}")
    print("-" * 98)
    print(
        f"{'TOTAL (' + str(len(json_files)) + ' files)':<59}"
        f"{global_tiers['quick']:>5} {global_tiers['standard']:>5} {global_tiers['epic']:>5} {total_valid:>6}"
    )
    print("=" * 98)

    if all_errors:
        print("\nVALIDATION ERRORS:")
        for err in all_errors:
            print(f"  - {err}")
        return 1

    print(f"\nPASS: {total_valid}/{total_valid} stories passed all validation checks with 0 errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
