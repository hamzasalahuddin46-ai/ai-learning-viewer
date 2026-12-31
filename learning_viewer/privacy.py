"""Keeps passwords, keys and private folders out of saved runs and shared pages."""

import re
from collections.abc import Mapping
from pathlib import Path

HIDDEN = "(hidden)"
LONGEST_NAME = 120
LONGEST_VALUE = 200
LONGEST_READ = 10_000  # letters of one setting that are looked at
MOST_ITEMS = 100  # looked at inside one setting
DEEPEST = 4

SECRET_WORDS = set("password passwd passphrase pwd secret secrets apikey credential credentials".split())
SERVICES = "hf huggingface github gh wandb openai anthropic aws azure google comet neptune".split()
# These words are often harmless, as in pad_token or sort_key, so they need company to count.
COMPANY = {
    "key": set("api access private auth encryption signing".split() + SERVICES),
    "token": set("hub access auth api bearer bot refresh session".split() + SERVICES),
    "pass": set("db database user login smtp ssh".split()),
}

# Keys that can be recognised by how they start.
KEYS = re.compile(
    r"\b(?:hf_|sk-|[spr]k_|gh[pousr]_|github_pat_|glpat-|xox[abprs]-|AIza)(?=[\w-]*[0-9A-Z])[\w-]{16,}"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\b[Bb]earer\s+[\w.~+/=-]{16,}"
)
LOGIN = re.compile(r"(://)[^/\s@]{1,300}@")
VALUE = r"""('[^']*'|"[^"]*"|[^\s,)}\]]+)"""
GIVEN = re.compile(r"""(?<![\w-])([\w-]+)(['"]?\s{0,3}[=:]\s{0,3})""" + VALUE)  # name=value
FLAG = re.compile(r"(?<![\w-])(--?[A-Za-z][\w-]*)(\s{1,3})" + VALUE)  # --name value
FULL_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|~[\\/]|\\\\|/)(?:[^\n]*[\\/])?([^\\/\n]+)[\\/]*")


def cut(text, longest):
    return text if len(text) <= longest else text[:longest] + "…"


def _home():
    try:
        return str(Path.home())
    except (RuntimeError, OSError):
        return ""


def _without_home(text):
    home = _home()
    if len(home) < 2:
        return text
    on_windows = "\\" in home
    ways = {home, home.replace("\\", "\\\\"), home.replace("\\", "/")}
    pattern = "(?:" + "|".join(map(re.escape, sorted(ways))) + r")(?![\w-])"
    return re.sub(pattern, "~", text, flags=re.IGNORECASE if on_windows else 0)


def tidy_name(name):
    return cut(_without_home(str(name)[:LONGEST_READ]), LONGEST_NAME)


def _is_secret(name):
    words = [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", str(name)[:LONGEST_NAME])]
    if SECRET_WORDS.intersection(words) or words == ["token"]:
        return True
    return any(word in words and friends.intersection(words) for word, friends in COMPANY.items())


def _hide_given(match):
    name, middle, value = match.groups()
    # A token can also be a number of its own, such as token=7.
    if _is_secret(name) and not ("token" in name.lower() and value.isdigit()):
        return name + middle + HIDDEN
    return match.group()


def _tidy_text(text):
    text = KEYS.sub(HIDDEN, text[:LONGEST_READ])
    text = LOGIN.sub(r"\1" + HIDDEN + "@", text)
    text = FLAG.sub(_hide_given, GIVEN.sub(_hide_given, text))
    path = FULL_PATH.fullmatch(text)
    if path and path.group(1) != text.strip("\\/"):
        return "…/" + path.group(1)
    return _without_home(text)


def _tidy_list(values, depth):
    tidied, before = [], ""
    for value in values[:MOST_ITEMS]:
        after_flag = isinstance(before, str) and before.startswith("-") and _is_secret(before)
        tidied.append(HIDDEN if after_flag and "=" not in before else _tidy(value, "", depth + 1))
        before = value
    return tidied


def _tidy(value, name="", depth=0):
    """Keeps numbers and words; anything else is written out as words."""
    if type(value).__module__.split(".")[0] in ("numpy", "torch", "tensorflow", "jax", "jaxlib") or (
        hasattr(value, "dtype") and hasattr(value, "item")
    ):
        try:
            value = value.item()  # one number from another toolkit
        except Exception:  # more than one number, so describe it instead
            pass
    if value is None or isinstance(value, bool):
        return value
    is_number = isinstance(value, (int, float))
    if _is_secret(name) and not (is_number and "token" in str(name).lower()):
        return HIDDEN if value else value
    if is_number:
        return value
    if isinstance(value, str):
        return _tidy_text(value)
    if depth == DEEPEST:
        return "…"
    if isinstance(value, Mapping):
        return {tidy_name(k): _tidy(v, k, depth + 1) for k, v in list(value.items())[:MOST_ITEMS]}
    if isinstance(value, (list, tuple)):
        items = _tidy_list(value, depth)
        return items if isinstance(value, list) else tuple(items)
    return _tidy_text(str(value))


def _plain(value, name):
    value = _tidy(value, name)
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and -1e300 < value < 1e300:
        return value
    return cut(str(value), LONGEST_VALUE)


def tidy_settings(settings):
    """Returns settings that are safe to save, show and share."""
    tidied = {}
    for name, value in (settings or {}).items():
        try:
            plain = _plain(value, name)
        except Exception:  # a strange setting is never worth stopping someone's training
            plain = type(value).__name__
        tidied[tidy_name(name)] = plain
    return tidied
