#!/usr/bin/env python3
"""Offline checks for Wonder Pop pre-gate design drafts (design/*.md) and their TASKS.md note.

Standard library only. No network, no Unity, no downloads. These checks are documentation
hygiene for drafts written before the ENG-M24 / LFX-M14 / VUF-M11 gates. They are NOT a
legal/IP clearance, NOT Unity/device evidence and NOT an independent audit.

Adapted for Wonder Pop from the Garage Legends checker (Sekiph82/Garage_Legends @ 7015398,
tools/check_design_docs.py), with Wonder Pop creative terms, monetization/tracking,
timed-mode and age-band rules added.

Usage:
    python tools/check_design_docs.py                        # check design/ and TASKS.md
    python tools/check_design_docs.py --base-ref 71665d0     # TASKS.md base for the diff rule
    python tools/check_design_docs.py --reference-dir DIR    # also compare the reference table
                                                             # with upstream Level0N.unity files
                                                             # (and optional *.cs files) that
                                                             # were obtained beforehand into DIR
    python tools/check_design_docs.py --self-test            # prove each rule rejects bad input

Exit code 0 = all checks passed, 1 = at least one violation, 2 = usage/setup error.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESIGN_DIR = REPO_ROOT / "design"
TASKS_PATH = REPO_ROOT / "TASKS.md"
# Last origin/main commit before any WOP-G03-001 change (owner ImageGen V3 append).
DEFAULT_BASE_REF = "71665d0"

TASK_ID = "WOP-G03-001"
AGE_TASK_ID = "WOP-G07-009"

REQUIRED_HEADER_FIELDS = ("Task ID:", "Status:", "Owner approval:", "Gate:")
ALLOWED_STATUS = ("DRAFT_PENDING_INDEPENDENT_QA", "IMPLEMENTED_PARTIAL")
SELF_DECLARED = re.compile(r"\b(PASS(?:ED)?|DONE|ACCEPTED|CLOSED|COMPLETE[D]?|READY)\b")

# Reference facts for daltonbr/Match3 @ 026af1f, Level01-03 (see design/WOP-G03-001_*.md).
# Each tuple: kind, board, colours, limit, win-condition text, 1/2/3-star score, blockers.
REFERENCE_FACTS = {
    "Level01": ("Moves", "6x7", "6", "14 moves", "score >= 15000 when moves run out",
                "15000/18000/21000", "0"),
    "Level02": ("Obstacle", "9x9", "6", "15 moves", "clear every bubble before moves run out",
                "10000/20000/30000", "9"),
    "Level03": ("Timer", "8x8", "6", "90 seconds", "score >= 50000 when time runs out",
                "50000/60000/75000", "0"),
}
REFERENCE_TARGETS = {"Level01": 15000, "Level03": 50000}
TABLE_COLUMNS = 8

# Wonder Pop creative names (TASKS.md product thesis plus level titles proposed in the draft).
# Any block that uses one must say "proposal pending owner approval" (singular or plural).
# Generic words such as "star" or "rainbow" alone are deliberately not listed.
CREATIVE_TERMS = (
    "Doodle Village", "Rainbow Carnival", "Teddy Toyland", "Butterfly Garden", "Melody Town",
    "Dreamland", "paint drop", "sunshine icon", "fluffy cloud", "clover", "rainbow pencil",
    "scribble", "tangled ribbon", "frozen colors", "frozen colours", "sticker box",
    "paint spread", "magic brush", "glitter burst", "color splash", "colour splash",
    "paint pot", "First Splash", "Brush Stroke", "Scribble Cleanup", "sticker album",
)
PENDING_PHRASE = re.compile(r"proposals?\s+pending\s+owner\s+approval", re.IGNORECASE)

APPROVAL_CLAIM = re.compile(
    r"owner[\s-]+approved"
    r"|approved\s+by\s+(?:the\s+)?owner"
    r"|owner\s+(?:has\s+)?(?:signed\s+off|accepted)"
    r"|signed\s+off\s+by\s+(?:the\s+)?owner"
    r"|owner\s+approval:\s*`?(?:granted|given|received|obtained|done|yes|approved|not\s+required)",
    re.IGNORECASE)

# Licence: the reference stays inspiration only; the draft must not rely on the MIT grant.
LICENCE_DISCLAIMER = re.compile(r"does\s+not\s+rely\s+on\s+the\s+MIT\s+licen[cs]e", re.IGNORECASE)
LICENCE_RELIANCE = (
    re.compile(r"(?<!not\s)\brel(?:y|ies|ying)\s+on\s+the\s+MIT", re.IGNORECASE),
    re.compile(r"MIT\s+licen[cs]e\s+(?:permits|allows|lets|means)", re.IGNORECASE),
    re.compile(r"\b(?:we|Wonder\s+Pop)\s+(?:may|can|will)\s+(?:reuse|copy|import|adopt)",
               re.IGNORECASE),
    re.compile(r"\breuse\s+(?:is\s+)?(?:now\s+)?(?:permitted|allowed|cleared|fine)", re.IGNORECASE),
    re.compile(r"\bunder\s+(?:the\s+)?MIT\b", re.IGNORECASE),
)

# Engine mapping: a block naming an Engine type or an Engine goal/blocker/special/capability
# mapping must say NOT_VERIFIED, and the document must say the contract is "not frozen".
ENGINE_REF = re.compile(
    r"\b(?:GoalKind\.\w+|ConvertLeftoverMoves|PostWinPolicy|LevelTerminalOutcome|"
    r"GoalDefinition|PluginKind\.\w+)\b"
    r"|\bEngine\s+(?:goal|blocker|obstacle|special)\w*"
    r"|\bEngine\s+contract\b"
    r"|\bEngine\b[^.\n]{0,60}\bcapabilit(?:y|ies)\b")

# Monetization / tracking: each mention must be negated nearby ("no ads", "stay OFF").
MONETIZATION = re.compile(
    r"\b(?:ads?|advert(?:s|ising|isements?)?|interstitials?|IAP|in-app\s+purchases?|"
    r"tracking|telemetry|analytics|attribution|monetization|monetisation|"
    r"rewarded\s+videos?)\b", re.IGNORECASE)
# Timed modes: in Wonder Pop adoption sections each mention must be negated nearby.
TIMED = re.compile(
    r"\b(?:timers?|timed|countdowns?|clocks?|time[\s-]limit(?:ed|s)?|time\s+attack|"
    r"endless)\b|\b\d+[\s-]*(?:seconds?|secs?)\b", re.IGNORECASE)
NEGATION_BEFORE = re.compile(r"\b(?:no|not|never|without|nor|OFF|disabled)\b", re.IGNORECASE)
NEGATION_AFTER = re.compile(r"\b(?:OFF|disabled|not\s+(?:used|adopted|enabled))\b")
ADOPTION_HEADING = re.compile(r"Wonder\s+Pop", re.IGNORECASE)

# Age bands (the superseded ages 5-12 audience). Drafts must not carry them forward.
AGE_RANGE = re.compile(r"(?<![\w.])(?:[3-9]|1[0-8])\s*(?:[–-]|to)\s*(?:[4-9]|1[0-8])(?!\d)")
AGE_WORD = re.compile(r"\b(?:ages?|aged|years?|yrs|kids?|child(?:ren)?|parent\w*|birth\w*)\b",
                      re.IGNORECASE)
AGE_BAND_LITERAL = re.compile(r"5\s*[–-]\s*7\s*/\s*8\s*[–-]\s*10")

# Copied Unity/C# source, scene YAML, GUIDs.
COPY_MARKERS = (
    re.compile(r"```\s*(csharp|cs|c#|yaml|yml)\b", re.IGNORECASE),
    re.compile(r"\bMonoBehaviour\b"),
    re.compile(r"^--- !u!", re.MULTILINE),
    re.compile(r"%YAML\s+\d"),
    re.compile(r"\bnamespace\s+Match3\b"),
    re.compile(r"\bm_(?:ObjectHideFlags|Script|GameObject|Name|EditorClassIdentifier)\b"),
    re.compile(r"\busing\s+UnityEngine\b"),
    re.compile(r"\bpublic\s+(?:(?:sealed|static|abstract|partial|override|virtual)\s+)*"
               r"(?:class|enum|void|int|float|bool)\s+\w"),
    re.compile(r"\bguid:\s*[0-9a-fA-F]{8,}"),
    re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])"),
    re.compile(r"\bfileID:\s*-?\d+"),
    re.compile(r"^\s*(?:xDim|yDim|numMoves|targetScore|timeInSeconds|score[123]Star|"
               r"initialPieces|obstacleTypes|piecePrefabs):", re.MULTILINE),
)
CODE_FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)
CSHARP_KEYWORD = re.compile(
    r"\b(using|namespace|class|struct|enum|void|public|private|protected|static|override)\b")
CSHARP_PUNCT = re.compile(r"[;{}]\s*$", re.MULTILINE)

# Exact layouts: no coordinate tuples or scene-style x/y lines at all.
COORD_TUPLE = re.compile(r"\(\s*\d+\s*,\s*\d+\s*\)")
SCENE_XY = re.compile(r"^\s*-?\s*(?:x|y|type):\s*\d+\s*$", re.MULTILINE)
MIN_COPY_LINE = 30


def _term_pattern(term: str) -> re.Pattern:
    escaped = r"[\s-]+".join(re.escape(p) for p in term.split())
    return re.compile(r"(?<![A-Za-z])" + escaped + r"(?:e?s)?(?![A-Za-z])", re.IGNORECASE)


CREATIVE_PATTERNS = tuple((t, _term_pattern(t)) for t in CREATIVE_TERMS)


def blocks(text: str):
    """Yield (start_line, block_text). A block is a table row, a heading, or a paragraph /
    list item including its indented continuation lines."""
    current, start = [], 0
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        new_item = (not stripped or stripped.startswith(("|", "#", "- ", "* "))
                    or re.match(r"^\d+\.\s", stripped))
        if new_item and current:
            yield start, "\n".join(current)
            current = []
        if not stripped:
            continue
        if stripped.startswith(("|", "#")):
            yield number, line
            continue
        if not current:
            start = number
        current.append(line)
    if current:
        yield start, "\n".join(current)


def sections(text: str):
    """Yield (heading, body_start_line, body) for each level-2 section ('## ...')."""
    parts = re.split(r"^(## .*)$", text, flags=re.MULTILINE)
    line = parts[0].count("\n") + 1
    for i in range(1, len(parts), 2):
        heading, body = parts[i], parts[i + 1] if i + 1 < len(parts) else ""
        yield heading, line, body
        line += heading.count("\n") + body.count("\n")


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _negated(block: str, match: re.Match, before: int, after: int) -> bool:
    pre = block[max(0, match.start() - before):match.start()]
    post = block[match.end():match.end() + after]
    return bool(NEGATION_BEFORE.search(pre) or NEGATION_AFTER.search(post))


def check_headers(name: str, text: str) -> list[str]:
    errors = []
    head = "\n".join(text.splitlines()[:25])
    for field in REQUIRED_HEADER_FIELDS:
        if not re.search(r"^" + re.escape(field), head, re.MULTILINE):
            errors.append(f"{name}: missing header field '{field}' in first 25 lines")
    status = re.search(r"^Status:\s*`?([A-Z_]+)`?(.*)$", head, re.MULTILINE)
    if status:
        if status.group(1) not in ALLOWED_STATUS:
            errors.append(f"{name}: status '{status.group(1)}' not in {ALLOWED_STATUS}")
        if SELF_DECLARED.search(status.group(0)):
            errors.append(f"{name}: status line self-declares "
                          f"'{SELF_DECLARED.search(status.group(0)).group(0)}'")
    if not re.search(r"^Owner approval:\s*required\b", head, re.MULTILINE):
        errors.append(f"{name}: header must say 'Owner approval: required'")
    for match in APPROVAL_CLAIM.finditer(text):
        errors.append(f"{name}:{_line(text, match.start())}: claims owner approval "
                      f"('{match.group(0)}')")
    return errors


def check_creative_proposals(name: str, text: str) -> list[str]:
    errors = []
    for start, block in blocks(text):
        if block.lstrip().startswith("#"):
            continue
        used = [t for t, p in CREATIVE_PATTERNS if p.search(block)]
        if used and not PENDING_PHRASE.search(block):
            errors.append(f"{name}:{start}: creative term(s) {used} without "
                          "'proposal pending owner approval' in the same block")
    return errors


def check_licence(name: str, text: str) -> list[str]:
    errors = []
    if re.search(r"daltonbr", text, re.IGNORECASE) and not LICENCE_DISCLAIMER.search(text):
        errors.append(f"{name}: reference note must state it does not rely on the MIT licence")
    for pattern in LICENCE_RELIANCE:
        for match in pattern.finditer(text):
            errors.append(f"{name}:{_line(text, match.start())}: licence reliance "
                          f"('{match.group(0)}')")
    return errors


def check_engine_mapping(name: str, text: str) -> list[str]:
    errors = []
    found_any = False
    for start, block in blocks(text):
        if ENGINE_REF.search(block):
            found_any = True
            if "NOT_VERIFIED" not in block:
                errors.append(f"{name}:{start}: Engine mapping without NOT_VERIFIED")
    if found_any and not re.search(r"not\s+frozen", text, re.IGNORECASE):
        errors.append(f"{name}: Engine mapping present but the note never says 'not frozen'")
    return errors


def check_monetization(name: str, text: str) -> list[str]:
    errors = []
    for start, block in blocks(text):
        for match in MONETIZATION.finditer(block):
            if not _negated(block, match, 80, 40):
                errors.append(f"{name}:{start}: '{match.group(0)}' mentioned without a nearby "
                              "negation (ads/IAP/tracking stay OFF)")
    return errors


def check_timed_mode(name: str, text: str) -> list[str]:
    errors = []
    for heading, line0, body in sections(text):
        if not ADOPTION_HEADING.search(heading):
            continue
        for start, block in blocks(body):
            for match in TIMED.finditer(block):
                if not _negated(block, match, 60, 50):
                    errors.append(f"{name}:{line0 + start - 1}: Wonder Pop section adopts "
                                  f"'{match.group(0)}' (timed modes stay OFF by default)")
    return errors


def check_age_bands(name: str, text: str) -> list[str]:
    errors = []
    for match in AGE_BAND_LITERAL.finditer(text):
        errors.append(f"{name}:{_line(text, match.start())}: superseded age-band wording")
    for start, block in blocks(text):
        if AGE_RANGE.search(block) and AGE_WORD.search(block):
            errors.append(f"{name}:{start}: age range '{AGE_RANGE.search(block).group(0)}' "
                          "next to an age word (ages 5-12 audience is superseded)")
    return errors


def check_copy_and_layout(name: str, text: str) -> list[str]:
    errors = []
    for pattern in COPY_MARKERS:
        match = pattern.search(text)
        if match:
            errors.append(f"{name}:{_line(text, match.start())}: looks like copied Unity/C#/"
                          f"scene/GUID content ({pattern.pattern[:40]})")
    for block in CODE_FENCE.finditer(text):
        body = block.group(1)
        if CSHARP_KEYWORD.search(body) and CSHARP_PUNCT.search(body):
            errors.append(f"{name}:{_line(text, block.start())}: code fence looks like C#")
    tuples = COORD_TUPLE.findall(text)
    if tuples:
        errors.append(f"{name}: {len(tuples)} coordinate tuple(s); exact layouts must not be copied")
    match = SCENE_XY.search(text)
    if match:
        errors.append(f"{name}:{_line(text, match.start())}: scene-style x/y/type layout line")
    return errors


def parse_reference_table(text: str) -> dict:
    section = re.search(r"<!-- REFERENCE-TABLE:BEGIN -->(.*?)<!-- REFERENCE-TABLE:END -->",
                        text, re.DOTALL)
    if not section:
        return {}
    rows = {}
    for line in section.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == TABLE_COLUMNS and re.fullmatch(r"Level0\d", cells[0]):
            rows[cells[0]] = tuple(cells[1:])
    return rows


def check_reference_table(name: str, text: str) -> list[str]:
    rows = parse_reference_table(text)
    if not rows:
        return [f"{name}: missing or malformed REFERENCE-TABLE block"]
    errors = []
    if set(rows) != set(REFERENCE_FACTS):
        errors.append(f"{name}: reference rows {sorted(rows)} != {sorted(REFERENCE_FACTS)}")
    labels = ("kind", "board", "colours", "limit", "win condition", "stars", "blockers")
    for level, expected in REFERENCE_FACTS.items():
        got = rows.get(level)
        if not got:
            continue
        for label, want, have in zip(labels, expected, got):
            if want != have:
                errors.append(f"{name}: {level} {label} '{have}' != reference '{want}'")
    return errors


def facts_from_scene(scene: str) -> dict:
    def num(key):
        m = re.search(r"^\s+" + key + r":\s*(\d+)\s*$", scene, re.MULTILINE)
        return int(m.group(1)) if m else None

    obstacle = re.search(r"^\s+obstacleTypes:\s*([0-9a-fA-F]+)\s*$", scene, re.MULTILINE)
    pieces = re.search(r"^  initialPieces:(.*?)(?=^--- |^  \w+:|\Z)", scene,
                       re.MULTILINE | re.DOTALL)
    blockers = len(re.findall(r"^\s+- type: 2\s*$", pieces.group(1), re.MULTILINE)) if pieces else 0
    if num("timeInSeconds") is not None:
        kind = "Timer"
    elif obstacle:
        kind = "Obstacle"
    elif num("numMoves") is not None and num("targetScore") is not None:
        kind = "Moves"
    else:
        kind = None
    return {"kind": kind, "x": num("xDim"), "y": num("yDim"), "moves": num("numMoves"),
            "seconds": num("timeInSeconds"), "target": num("targetScore"),
            "obstacle_types": obstacle.group(1) if obstacle else None,
            "stars": (num("score1Star"), num("score2Star"), num("score3Star")),
            "blockers": blockers}


def count_prefab_colours(prefab: str) -> int:
    """Number of '- color: N' entries in the colorSprites list of the normal-piece prefab."""
    section = re.search(r"^  colorSprites:\s*\n((?:    .*\n|  - .*\n)*)", prefab, re.MULTILINE)
    return len(re.findall(r"^\s+- color: \d+\s*$", section.group(1), re.MULTILINE)) if section else 0


def win_text(facts: dict) -> str | None:
    if facts["kind"] == "Moves" and facts["target"] is not None:
        return f"score >= {facts['target']} when moves run out"
    if facts["kind"] == "Timer" and facts["target"] is not None:
        return f"score >= {facts['target']} when time runs out"
    # 02000000 = little-endian int32 array [2] = PieceType.Bubble only.
    if facts["kind"] == "Obstacle" and facts["obstacle_types"] == "02000000":
        return "clear every bubble before moves run out"
    return None


def check_against_upstream(reference_dir: Path, doc_text: str | None = None) -> list[str]:
    """Compare REFERENCE_FACTS with Level0N.unity files obtained beforehand (read-only).
    If *.cs files are present too, also check no long C# line appears in the draft."""
    errors = []
    files = [p for p in reference_dir.iterdir() if p.is_file()]
    for level, (kind, board, _colours, limit, win, stars, blockers) in REFERENCE_FACTS.items():
        candidates = [p for p in files if p.name.endswith(f"{level}.unity")]
        if len(candidates) != 1:
            errors.append(f"upstream: expected exactly one *{level}.unity in {reference_dir}")
            continue
        facts = facts_from_scene(candidates[0].read_text(encoding="utf-8-sig"))
        if facts["kind"] != kind:
            errors.append(f"upstream {level}: kind {facts['kind']} != {kind}")
        if f"{facts['x']}x{facts['y']}" != board:
            errors.append(f"upstream {level}: board {facts['x']}x{facts['y']} != {board}")
        amount, unit = limit.split()
        got_limit = facts["moves"] if unit == "moves" else facts["seconds"]
        if got_limit != int(amount):
            errors.append(f"upstream {level}: limit {got_limit} != {limit}")
        if win_text(facts) != win:
            errors.append(f"upstream {level}: win condition '{win_text(facts)}' != '{win}'")
        if "/".join(str(s) for s in facts["stars"]) != stars:
            errors.append(f"upstream {level}: stars {facts['stars']} != {stars}")
        if facts["blockers"] != int(blockers):
            errors.append(f"upstream {level}: blockers {facts['blockers']} != {blockers}")
    prefabs = [p for p in files if p.name.endswith("NormalPiecePrefab.prefab")]
    if prefabs:
        colours = count_prefab_colours(prefabs[0].read_text(encoding="utf-8-sig"))
        for level, facts in REFERENCE_FACTS.items():
            if str(colours) != facts[2]:
                errors.append(f"upstream {level}: colours {colours} != {facts[2]}")
    if doc_text is not None:
        for cs in (p for p in files if p.suffix == ".cs"):
            for raw in cs.read_text(encoding="utf-8-sig").splitlines():
                line = raw.strip()
                if len(line) >= MIN_COPY_LINE and line in doc_text:
                    errors.append(f"upstream {cs.name}: line copied into draft: '{line[:50]}'")
    return errors


def _row_index(lines: list[str], task_id: str) -> list[int]:
    return [i for i, line in enumerate(lines) if f"**{task_id} " in line]


def check_tasks_diff(base: str, new: str, task_id: str = TASK_ID) -> list[str]:
    """Only the task row may change, only by appending a note, and it must stay unchecked.
    The WOP-G07-009 age-band row must stay byte-identical and its wording not spread."""
    errors = []
    base_lines, new_lines = base.splitlines(), new.splitlines()
    if len(base_lines) != len(new_lines):
        return [f"TASKS.md: line count changed {len(base_lines)} -> {len(new_lines)}"]
    base_age, new_age = _row_index(base_lines, AGE_TASK_ID), _row_index(new_lines, AGE_TASK_ID)
    if [base_lines[i] for i in base_age] != [new_lines[i] for i in new_age]:
        errors.append(f"TASKS.md: {AGE_TASK_ID} row changed (age-band wording must not be "
                      "extended)")
    base_bands = sum(len(AGE_BAND_LITERAL.findall(l)) for l in base_lines)
    new_bands = sum(len(AGE_BAND_LITERAL.findall(l)) for l in new_lines)
    if new_bands > base_bands:
        errors.append(f"TASKS.md: age-band wording spread ({base_bands} -> {new_bands})")
    changed = [i for i, (a, b) in enumerate(zip(base_lines, new_lines)) if a != b]
    if not changed:
        return errors + [f"TASKS.md: {task_id} row has no status note"]
    for i in changed:
        if f"**{task_id} " not in base_lines[i]:
            errors.append(f"TASKS.md:{i + 1}: line other than {task_id} changed")
            continue
        old, row = base_lines[i], new_lines[i]
        if not row.startswith(old):
            errors.append(f"TASKS.md:{i + 1}: {task_id} row edited, not appended to")
        if not row.startswith("- [ ] "):
            errors.append(f"TASKS.md:{i + 1}: {task_id} checkbox must stay [ ]")
        note = row[len(old):] if row.startswith(old) else row
        if "IMPLEMENTED_PARTIAL" not in note:
            errors.append(f"TASKS.md:{i + 1}: appended note must say IMPLEMENTED_PARTIAL")
        # Only a gate reference ("gated by/until ... independent PASS") may name PASS.
        cleaned = re.sub(r"\b(?:by|until|pending|before|needs?|requires?|awaiting)\s+"
                         r"(?:\S+\s+){0,8}?independent\s+PASS\b", "", note)
        claim = re.search(r"\b(?:PASS(?:ED)?|DONE|ACCEPTED|CLOSED)\b", cleaned)
        if claim:
            errors.append(f"TASKS.md:{i + 1}: appended note must not claim '{claim.group(0)}'")
        if (AGE_RANGE.search(note) and AGE_WORD.search(note)) or AGE_BAND_LITERAL.search(note):
            errors.append(f"TASKS.md:{i + 1}: appended note carries age-band wording")
    return errors


def check_text(name: str, text: str) -> list[str]:
    errors = []
    errors += check_headers(name, text)
    errors += check_creative_proposals(name, text)
    errors += check_licence(name, text)
    errors += check_engine_mapping(name, text)
    errors += check_monetization(name, text)
    errors += check_timed_mode(name, text)
    errors += check_age_bands(name, text)
    errors += check_copy_and_layout(name, text)
    if name.startswith(TASK_ID):
        errors += check_reference_table(name, text)
    return errors


def git_show(ref: str, path: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{ref}:{path}"],
                             capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return out.stdout.decode("utf-8")


def run(base_ref: str, reference_dir: Path | None) -> int:
    files = sorted(DESIGN_DIR.glob("*.md")) if DESIGN_DIR.is_dir() else []
    if not files:
        print(f"ERROR: no design/*.md files in {DESIGN_DIR}", file=sys.stderr)
        return 2
    errors = []
    texts = {}
    for path in files:
        texts[path.name] = path.read_text(encoding="utf-8")
        errors += check_text(path.name, texts[path.name])
    base = git_show(base_ref, "TASKS.md")
    if base is None:
        print(f"ERROR: cannot read TASKS.md at base ref {base_ref}", file=sys.stderr)
        return 2
    errors += check_tasks_diff(base, TASKS_PATH.read_text(encoding="utf-8"))
    upstream = "not compared (no --reference-dir)"
    if reference_dir is not None:
        if not reference_dir.is_dir():
            print(f"ERROR: reference dir not found: {reference_dir}", file=sys.stderr)
            return 2
        draft = next((t for n, t in texts.items() if n.startswith(TASK_ID)), "")
        errors += check_against_upstream(reference_dir, draft)
        n_cs = len(list(reference_dir.glob("*.cs")))
        upstream = f"compared with {reference_dir} ({n_cs} .cs file(s) for copy check)"
    for err in errors:
        print("FAIL", err)
    print(f"checked {len(files)} design file(s), TASKS.md vs {base_ref}, upstream scenes "
          f"{upstream}; {len(errors)} violation(s)")
    return 1 if errors else 0


def self_test() -> int:
    name = f"{TASK_ID}_reference_objectives.md"
    good = (DESIGN_DIR / name).read_text(encoding="utf-8")
    base_row = f"- [ ] **{TASK_ID} Document first 3 reference objectives** `PLANNED/GATED`."
    age_row = (f"- [ ] **{AGE_TASK_ID} Thematic extension 1** `PLANNED/GATED`. **Deliverable:** "
               "Set 5–7/8–10/11–12 parent-chosen difficulty profiles.")
    base_tasks = (f"# T\n{base_row}\n- [ ] **WOP-G03-002 Level 1** `PLANNED/GATED`.\n"
                  f"{age_row}\n")
    note = " `IMPLEMENTED_PARTIAL` 2026-12-14: documentation only; independent QA `NOT_VERIFIED`."
    good_tasks = base_tasks.replace(base_row, base_row + note)
    scene_l1 = ("  xDim: 6\n  yDim: 7\n  initialPieces: []\n--- !u!1 &1\n"
                "  score1Star: 15000\n  score2Star: 18000\n  score3Star: 21000\n"
                "  numMoves: 14\n  targetScore: 15000\n")
    scene_l2 = ("  xDim: 9\n  yDim: 9\n  initialPieces:\n" + "  - type: 2\n    x: 1\n    y: 4\n" * 9
                + "  backgroundPrefab: {}\n--- !u!1 &2\n  score1Star: 10000\n  score2Star: 20000\n"
                "  score3Star: 30000\n  numMoves: 15\n  obstacleTypes: 02000000\n")
    scene_l3 = ("  xDim: 8\n  yDim: 8\n  initialPieces: []\n--- !u!1 &3\n"
                "  score1Star: 50000\n  score2Star: 60000\n  score3Star: 75000\n"
                "  timeInSeconds: 90\n  targetScore: 50000\n")
    sec4 = "## 4. Independently authored Wonder Pop level intents (proposals)\n"
    doc_cases = [
        ("good document passes", good, False),
        ("status PASS rejected", good.replace("Status: `IMPLEMENTED_PARTIAL`", "Status: `PASS`"), True),
        ("status DONE rejected", good.replace("Status: `IMPLEMENTED_PARTIAL`", "Status: `DONE`"), True),
        ("status suffix ACCEPTED rejected",
         good.replace("Status: `IMPLEMENTED_PARTIAL`", "Status: `IMPLEMENTED_PARTIAL` ACCEPTED"), True),
        ("missing Gate header", good.replace("\nGate:", "\nGating:"), True),
        ("missing Task ID header", good.replace("Task ID:", "Task:"), True),
        ("owner approval not required rejected",
         good.replace("Owner approval: required", "Owner approval: not required"), True),
        ("owner approval granted rejected",
         good.replace("Owner approval: required", "Owner approval: granted"), True),
        ("owner-approved claim rejected", good + "\nThe paint drop piece was owner-approved.\n", True),
        ("approved by the owner rejected", good + "\nLevel names approved by the owner.\n", True),
        ("creative term without pending marker", good + "\nL1 collects fluffy clouds.\n", True),
        ("creative term with pending marker",
         good + "\nL1 collects fluffy clouds (proposal pending owner approval).\n", False),
        ("world name without marker", good + "\nL5 is set in Melody Town.\n", True),
        ("level title without marker", good + "\nThe Brush Stroke level comes second.\n", True),
        ("missing licence disclaimer",
         good.replace("does not rely on the MIT licence", "notes the MIT licence"), True),
        ("licence reliance rejected", good + "\nThe MIT licence permits reuse here.\n", True),
        ("we may reuse rejected", good + "\nWe may reuse the reference scenes.\n", True),
        ("under MIT rejected", good + "\nThe scenes are usable under MIT terms.\n", True),
        ("engine type without NOT_VERIFIED",
         good + "\n| x | `GoalKind.CollectColor` for L1 | adopted |\n", True),
        ("engine type with NOT_VERIFIED",
         good + "\n| x | `GoalKind.CollectColor` for L1 | NOT_VERIFIED |\n", False),
        ("engine capability mapping without NOT_VERIFIED",
         good.replace("that mapping is NOT_VERIFIED because", "that mapping holds because"), True),
        ("not frozen statement required", good.replace("not frozen", "stable"), True),
        ("ads adoption rejected", good + "\nL4 shows a rewarded ad after a loss.\n", True),
        ("IAP adoption rejected", good + "\nThe shop sells boosters via IAP.\n", True),
        ("tracking adoption rejected", good + "\nTutorial funnels use analytics events.\n", True),
        ("negated ads allowed", good + "\nAds stay OFF; there is no IAP and no tracking.\n", False),
        ("timed mode adoption rejected",
         good.replace(sec4, sec4 + "\nL3 uses a 60-second timer.\n"), True),
        ("countdown adoption rejected",
         good.replace(sec4, sec4 + "\nL2 adds a countdown on the last level.\n"), True),
        ("timed mention outside Wonder Pop sections allowed",
         good.replace("## 6. Verification", "## 6. Verification\n\nThe reference timer level "
                      "lasts long.\n"), False),
        ("negated timer in Wonder Pop section allowed",
         good.replace(sec4, sec4 + "\nNo timer is used in any tutorial.\n"), False),
        ("age band literal rejected", good + "\nProfiles 5–7/8–10/11–12.\n", True),
        ("age range with age word rejected", good + "\nTuned for ages 6-9.\n", True),
        ("range without age word allowed", good + "\nUse 5-7 colours per board.\n", False),
        ("copied C# fence", good + "\n```csharp\nint a;\n```\n", True),
        ("unlabelled C# fence", good + "\n```\nprivate int moves;\n```\n", True),
        ("copied scene YAML header", good + "\n--- !u!114 &1\n", True),
        ("copied scene field", good + "\n  numMoves: 14\n", True),
        ("copied m_Script line", good + "\nm_Script: x\n", True),
        ("public class in prose", good + "\nsee public class LevelMoves here\n", True),
        ("Unity guid line", good + "\nguid: f6090629d79e1a34db1e37f9f517d5a2\n", True),
        ("bare 32-hex GUID", good + "\nprefab f6090629d79e1a34db1e37f9f517d5a2 used\n", True),
        ("40-hex commit SHA allowed", good + "\nsee 026af1f6663e8656e8d12616d4d5873c8a308aa0\n", False),
        ("exact layout coordinates", good + "\nBlockers at (1,4) (3,4).\n", True),
        ("single coordinate rejected", good + "\nOne blocker at (8,5).\n", True),
        ("scene x/y lines", good + "\n    x: 1\n    y: 4\n", True),
        ("reference limit wrong", good.replace("| 14 moves |", "| 15 moves |", 1), True),
        ("reference kind wrong", good.replace("| Level02 | Obstacle |", "| Level02 | Moves |"), True),
        ("reference win text wrong",
         good.replace("clear every bubble before moves run out", "reach 10000 points"), True),
        ("reference target wrong", good.replace("score >= 50000", "score >= 40000"), True),
        ("reference colours wrong", good.replace("| 6x7 | 6 |", "| 6x7 | 5 |"), True),
        ("reference table missing", good.replace("<!-- REFERENCE-TABLE:BEGIN -->", ""), True),
    ]
    tasks_cases = [
        ("tasks: append-only note passes", good_tasks, False),
        ("tasks: no note", base_tasks, True),
        ("tasks: checkbox ticked", good_tasks.replace(f"- [ ] **{TASK_ID}", f"- [x] **{TASK_ID}"), True),
        ("tasks: other row changed", good_tasks.replace("Level 1**", "Level One**"), True),
        ("tasks: row rewritten", good_tasks.replace("`PLANNED/GATED`. `IMPL", "`DONE`. `IMPL"), True),
        ("tasks: note claims PASS", good_tasks.replace("documentation only", "QA PASSED"), True),
        ("tasks: note claims independent QA PASS",
         good_tasks.replace("documentation only", "independent QA PASS received"), True),
        ("tasks: note claims DONE", good_tasks.replace("documentation only", "DONE"), True),
        ("tasks: note says independent PASS gate (allowed)",
         good_tasks.replace("documentation only", "gated until independent PASS"), False),
        ("tasks: note without IMPLEMENTED_PARTIAL", good_tasks.replace("IMPLEMENTED_PARTIAL", "DRAFT"), True),
        ("tasks: line added", good_tasks + "- [ ] extra\n", True),
        ("tasks: G07-009 age band extended",
         good_tasks.replace("11–12 parent", "11–12/13–15 parent"), True),
        ("tasks: note carries age band",
         good_tasks.replace("documentation only", "profiles 5–7/8–10 kept"), True),
        ("tasks: note with age range",
         good_tasks.replace("documentation only", "for ages 8-10"), True),
    ]
    failures = 0
    total = 0

    def record(label, ok, detail=""):
        nonlocal failures, total
        total += 1
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'} self-test: {label}{detail}")

    for label, text, expect in doc_cases:
        got = check_text(name, text)
        record(label, bool(got) == expect, f" -> {len(got)} violation(s)")
    for label, text, expect in tasks_cases:
        got = check_tasks_diff(base_tasks, text)
        record(label, bool(got) == expect, f" -> {len(got)} violation(s)")
    # Upstream scene parser and comparison on synthetic scenes (no network).
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "Level01.unity").write_text(scene_l1, encoding="utf-8")
        (d / "Level02.unity").write_text(scene_l2, encoding="utf-8")
        (d / "Level03.unity").write_text(scene_l3, encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: matching synthetic scenes pass", not got, f" -> {got}")
        (d / "Level01.unity").write_text(scene_l1.replace("numMoves: 14", "numMoves: 20"),
                                         encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: tampered move limit detected", bool(got), f" -> {len(got)} violation(s)")
        (d / "Level01.unity").write_text(scene_l1, encoding="utf-8")
        (d / "Level02.unity").write_text(scene_l2.replace("02000000", "03000000"), encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: wrong obstacle type changes win text", bool(got),
               f" -> {len(got)} violation(s)")
        (d / "Level02.unity").write_text(scene_l2, encoding="utf-8")
        (d / "Level03.unity").write_text(scene_l3.replace("timeInSeconds: 90", "numMoves: 90"),
                                         encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: wrong kind detected", bool(got), f" -> {len(got)} violation(s)")
        (d / "Level03.unity").write_text(scene_l3, encoding="utf-8")
        (d / "Copied.cs").write_text("    currentScore += ScorePerPieceCleared * (numMoves - x);\n",
                                     encoding="utf-8")
        got = check_against_upstream(d, good + "\ncurrentScore += ScorePerPieceCleared * (numMoves - x);\n")
        record("upstream: copied C# line detected", bool(got), f" -> {len(got)} violation(s)")
        (d / "Copied.cs").unlink()
        prefab = "  colorSprites:\n" + "".join(
            f"  - color: {i}\n    sprite: {{}}\n" for i in range(6)) + "  other: 1\n"
        (d / "NormalPiecePrefab.prefab").write_text(prefab, encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: six prefab colours pass", not got, f" -> {got}")
        (d / "NormalPiecePrefab.prefab").write_text(
            prefab.replace("  - color: 5\n    sprite: {}\n", ""), encoding="utf-8")
        got = check_against_upstream(d, good)
        record("upstream: five prefab colours detected", bool(got), f" -> {len(got)} violation(s)")
        (d / "Level03.unity").unlink()
        got = check_against_upstream(d, good)
        record("upstream: missing scene file reported", bool(got), f" -> {len(got)} violation(s)")
    print(f"self-test: {total - failures}/{total} cases behaved as expected")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--base-ref", default=DEFAULT_BASE_REF)
    parser.add_argument("--reference-dir", type=Path)
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    return run(args.base_ref, args.reference_dir)


if __name__ == "__main__":
    sys.exit(main())
