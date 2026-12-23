#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""unlimpack.py - check and pack a custom keyboard for Unlim (.unlimpack).

  python3 unlimpack.py check  <folder or file.unlimpack>
  python3 unlimpack.py pack   <folder> [-o file.unlimpack]
  python3 unlimpack.py unpack <file.unlimpack> <new folder>

  --lang ja|en   language of the messages (default: the language of the system)

Only the Python standard library is used (Python 3.8 or newer). Nothing is sent
anywhere. The rules checked here are the ones written in prompts/*/rules.md.
Unlim checks the file again when it imports it; that check has the last word.
"""

import argparse
import hashlib
import io
import json
import locale
import os
import re
import stat
import struct
import sys
import unicodedata
import zipfile
import zlib

VERSION = "1.0"

# ---------------------------------------------------------------- limits
ARCHIVE_LIMIT = 32 << 20        # the .unlimpack file
ENTRY_LIMIT = 8 << 20           # one file inside it
EXPANDED_LIMIT = 64 << 20       # all files inside it
ENTRY_COUNT_LIMIT = 512
MANIFEST_LIMIT = 65536
TEXT_LIMIT = 262144             # layout.html, layout.css, bindings.json, unlim2.json
IMAGE_SIDE = 4096
IMAGE_PIXELS = 4 * 1024 * 1024
IMAGE_PIXELS_ALL = 8 * 1024 * 1024
IMAGE_COUNT = 128
WAV_FILE = 1 << 20
WAV_COUNT = 64
WAV_ALL = 16 << 20
WAV_MEMORY = 8 * 1024 * 1024
HTML_NODES = 2048
HTML_DEPTH = 32

LANG = "en"


def say(ja, en):
    return ja if LANG == "ja" else en


# ---------------------------------------------------------------- report
class Report:
    def __init__(self):
        self.items = []

    def add(self, level, where, ja, en):
        self.items.append((level, where, ja, en))

    def error(self, where, ja, en):
        self.add("error", where, ja, en)

    def warn(self, where, ja, en):
        self.add("warn", where, ja, en)

    def note(self, where, ja, en):
        self.add("note", where, ja, en)

    def count(self, level):
        return sum(1 for i in self.items if i[0] == level)

    def show(self, out=None):
        out = out or sys.stdout
        names = {"error": say("エラー", "ERROR"), "warn": say("注意", "WARNING"), "note": say("お知らせ", "NOTE")}
        seen = set()
        for level in ("error", "warn", "note"):
            for lv, where, ja, en in self.items:
                if lv != level:
                    continue
                text = say(ja, en)
                key = (lv, where, text)
                if key in seen:
                    continue
                seen.add(key)
                prefix = "[%s] " % names[lv]
                out.write(prefix + (where + ": " if where else "") + text + "\n")


class Stop(Exception):
    """A problem after which the other checks make no sense."""


# ---------------------------------------------------------------- small helpers
ID_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")       # actions, surfaces, sounds
NAME_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}")        # element ids, classes, layers
PACK_ID_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}")


def full(regex, value):
    return isinstance(value, str) and regex.fullmatch(value) is not None


def js_len(s):
    """The length of a string as a browser counts it (UTF-16 units)."""
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


class JFloat(float):
    """A JSON number written with a fraction or an exponent (1.0, 2e3)."""


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def is_int(v):
    """An integer as a browser sees it (2.0 counts)."""
    return is_num(v) and float(v).is_integer()


def is_obj(v):
    return isinstance(v, dict)


def end_ja(s):
    return s if s.endswith(("。", "？", "）", "」")) else s + "。"


def end_en(s):
    return s if s.endswith((".", "?", ")")) else s + "."


def short(v, n=40):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[: n - 1] + "…"


# ---------------------------------------------------------------- JSON
class DupKey(Exception):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise DupKey(k)
        out[k] = v
    return out


def _bad_constant(name):
    raise ValueError("not a JSON number: " + name)


def json_depth_ok(v, depth=0):
    if depth > 32:
        return False
    if isinstance(v, dict):
        return all(json_depth_ok(x, depth + 1) for x in v.values())
    if isinstance(v, list):
        return all(json_depth_ok(x, depth + 1) for x in v)
    return True


def load_json(data, name, rep, limit):
    """Strict JSON: UTF-8, no key twice, one value, not too deep. Returns (value, ok)."""
    if len(data) > limit:
        rep.error(name, "大きすぎます（%dバイト・上限%d）。" % (len(data), limit),
                  "too large (%d bytes, at most %d)." % (len(data), limit))
        return None, False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        rep.error(name, "UTF-8の字ではありません。UTF-8で保存してください。", "is not UTF-8 text. Save it as UTF-8.")
        return None, False
    if text.startswith("\ufeff"):
        rep.error(name, "先頭にBOMがあります。BOMなしのUTF-8で保存してください。",
                  "starts with a byte order mark (BOM). Save it as UTF-8 without BOM.")
        return None, False
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_float=JFloat, parse_constant=_bad_constant)
    except DupKey as e:
        rep.error(name, "同じ名前\"%s\"が2回あります（JSONの中で名前は1回だけ）。" % short(str(e)),
                  "the key \"%s\" is written twice (each key once only)." % short(str(e)))
        return None, False
    except ValueError as e:
        msg = str(e)
        rep.error(name, "JSONとして読めません: %s（コメント・最後の , ・' の囲みはJSONでは使えません）" % msg,
                  "is not valid JSON: %s (comments, a trailing comma and single quotes are not JSON)" % msg)
        return None, False
    if not json_depth_ok(value):
        rep.error(name, "入れ子が深すぎます（32段まで）。", "is nested too deeply (32 levels at most).")
        return None, False
    return value, True


# ---------------------------------------------------------------- paths
RESERVED = {"CON", "PRN", "AUX", "NUL"}


def path_problem(name):
    """Why a file name cannot be in a pack (None when it can)."""
    if not name or len(name.encode("utf-8", "surrogatepass")) > 512:
        return say("名前が空か長すぎます", "the name is empty or too long")
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return say("名前がUTF-8ではありません", "the name is not UTF-8")
    if any(c in name for c in "\\:%?#\x00"):
        return say("名前に \\ : % ? # は使えません", "a name cannot have \\ : % ? #")
    if any(unicodedata.category(c) == "Cc" for c in name):
        return say("名前に制御文字があります", "the name has a control character")
    for part in name.split("/"):
        if part in ("", ".", ".."):
            return say("名前の区切りがおかしい（空・. ・..）", "an empty, . or .. part in the name")
        if part.rstrip(" .") != part:
            return say("名前の終わりに空白か . があります", "a part of the name ends with a space or a dot")
        base = part.split(".", 1)[0].upper()
        if base in RESERVED or (len(base) == 4 and base[:3] in ("COM", "LPT") and base[3] in "123456789"):
            return say("Windowsで使えない名前です（CON・NUL・COM1など）", "a name Windows reserves (CON, NUL, COM1 ...)")
    return None


def canonical(name):
    return unicodedata.normalize("NFC", name).casefold()


def resolve_ref(ref, source_file):
    """A file named in layout.html / layout.css, relative to that file. Returns (path, problem)."""
    def basic(s):
        return isinstance(s, str) and 0 < len(s) <= 512 and not s.startswith("/") and not re.search(r"[\\:%?#\x00-\x1f\x7f]", s)
    if not basic(ref):
        return None, say("その書き方の場所は使えません（http: やdata: ・/ で始まる・% ? # : を含む物は不可）",
                         "that reference cannot be used (no http:, data:, leading /, % ? # :)")
    base = source_file.split("/")[:-1]
    for part in ref.split("/"):
        if not part:
            return None, say("場所に空の区切りがあります", "an empty part in the reference")
        if part == ".":
            continue
        if part == "..":
            if not base:
                return None, say("パックの外を指しています", "the reference leaves the pack")
            base.pop()
        else:
            if part.endswith(" ") or part.endswith("."):
                return None, say("場所の区切りの終わりに空白か . があります", "a part of the reference ends with a space or a dot")
            base.append(part)
    if not base or ref.endswith("/.") or ref.endswith("/.."):
        return None, say("ファイルを指していません", "the reference is not a file")
    return "/".join(base), None


def ext(name):
    i = name.rfind(".")
    return name[i:].lower() if i > name.rfind("/") else ""


IMAGE_EXT = (".png", ".jpg", ".jpeg")

# ---------------------------------------------------------------- key names
NAMED_KEYS = set("""ShiftLeft ShiftRight ControlLeft ControlRight AltLeft AltRight MetaLeft MetaRight OSLeft OSRight Space Enter
Tab Escape Backspace Delete Insert Home End PageUp PageDown ArrowLeft ArrowRight ArrowUp ArrowDown CapsLock NumLock ScrollLock Pause
PrintScreen ContextMenu Minus Equal BracketLeft BracketRight Backslash Semicolon Quote Backquote Comma Period Slash NumpadEnter
NumpadAdd NumpadSubtract NumpadMultiply NumpadDivide NumpadDecimal NumpadEqual NumpadComma IntlYen IntlRo IntlBackslash Convert
NonConvert KanaMode Lang1 Lang2""".split())
EXTRA_KEYS = set("Caret At Colon AudioVolumeUp AudioVolumeDown AudioVolumeMute MediaPlayPause MediaTrackNext MediaTrackPrevious MediaStop".split())
HOST_CAPS = "CapsLock>host"
MODIFIER_CODES = set("ShiftLeft ShiftRight ControlLeft ControlRight AltLeft AltRight MetaLeft MetaRight OSLeft OSRight".split())


def key_ok(code, extended=False):
    if not isinstance(code, str) or len(code) > 64:
        return False
    if re.fullmatch(r"Key[A-Z]|Digit[0-9]|Numpad[0-9]|F([1-9]|1[0-9]|2[0-4])", code):
        return True
    if code in NAMED_KEYS:
        return True
    return extended and (code in EXTRA_KEYS or code == HOST_CAPS)


def guess_key(name):
    """A hint for a key name that is not known."""
    if not isinstance(name, str):
        return ""
    s = name.strip()
    low = s.lower()
    table = {"ctrl": "ControlLeft", "control": "ControlLeft", "shift": "ShiftLeft", "alt": "AltLeft", "option": "AltLeft",
             "cmd": "MetaLeft", "command": "MetaLeft", "meta": "MetaLeft", "win": "OSLeft", "windows": "OSLeft", "super": "OSLeft",
             "esc": "Escape", "return": "Enter", "space": "Space", " ": "Space", "del": "Delete", "bksp": "Backspace",
             "up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight", "pgup": "PageUp", "pgdn": "PageDown",
             "-": "Minus", "=": "Equal", "[": "BracketLeft", "]": "BracketRight", "\\": "Backslash", ";": "Semicolon",
             "'": "Quote", "`": "Backquote", ",": "Comma", ".": "Period", "/": "Slash", "+": "NumpadAdd", "*": "NumpadMultiply"}
    if low in table:
        return table[low]
    if re.fullmatch(r"[a-z]", low):
        return "Key" + low.upper()
    if re.fullmatch(r"[0-9]", low):
        return "Digit" + low
    if re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", low):
        return low.upper()
    if re.fullmatch(r"key[a-z]", low):
        return "Key" + low[3].upper()
    return ""


def bad_key_message(where, name, rep):
    hint = guess_key(name)
    if hint:
        rep.error(where, "キーの名前\"%s\"は使えません。\"%s\"のつもりですか？" % (short(name), hint),
                  "the key name \"%s\" is not known. Did you mean \"%s\"?" % (short(name), hint))
    else:
        rep.error(where, "キーの名前\"%s\"は使えません（使える名前はrules.mdの表）。" % short(name),
                  "the key name \"%s\" is not known (see the table in rules.md)." % short(name))


# ---------------------------------------------------------------- manifest
MANIFEST_FIELDS = ("format formatVersion id version name description authors homepage icon preview licenseFile creditsFile "
                   "entry stylesheet bindings runtimeApi capabilities").split()
CAPABILITIES = ("keyboard", "pointer", "macros", "audio-feedback")


def check_manifest(files, rep):
    W = "manifest.json"
    if W not in files:
        rep.error(W, "ありません。パックのいちばん上にmanifest.jsonが要ります（フォルダごと固めると下に入ってしまいます）。",
                  "is missing. A pack needs manifest.json at its top (zipping the folder itself puts it one level down).")
        raise Stop()
    m, ok = load_json(files[W], W, rep, MANIFEST_LIMIT)
    if not ok:
        raise Stop()
    if not is_obj(m):
        rep.error(W, "{ } のかたまり（オブジェクト）にしてください。", "must be one JSON object { }.")
        raise Stop()
    if m.get("format") == "unlim-input-layout":
        for k in ("formatVersion", "runtimeApi"):
            v = m.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and v >= 2:
                rep.error(W, "%sが2以上です。この形はもっと新しいUnlim向けです（今は1）。" % k,
                          "%s is 2 or more: this is for a newer Unlim (use 1)." % k)
                raise Stop()
    bad = False
    for k, v in m.items():
        if k not in MANIFEST_FIELDS:
            rep.error(W, "\"%s\"は使えない名前です（使える名前: %s）。" % (short(k), ", ".join(MANIFEST_FIELDS)),
                      "\"%s\" is not a known field (known: %s)." % (short(k), ", ".join(MANIFEST_FIELDS)))
            bad = True
        elif v is None:
            rep.error(W, "\"%s\"にnullは使えません（要らなければ消す）。" % k, "\"%s\" cannot be null (remove it instead)." % k)
            bad = True
    strings = ("format id version name description homepage icon preview licenseFile creditsFile entry stylesheet bindings").split()
    for k in strings:
        if k in m and m[k] is not None and not isinstance(m[k], str):
            rep.error(W, "\"%s\"は文字（\"…\"）にしてください。" % k, "\"%s\" must be a string." % k)
            bad = True
    for k in ("formatVersion", "runtimeApi"):
        v = m.get(k)
        if k in m and (not isinstance(v, int) or isinstance(v, bool) or isinstance(v, JFloat)):
            rep.error(W, "\"%s\"は数の1にしてください（\"1\"や1.0は不可）。" % k, "\"%s\" must be the number 1 (not \"1\" or 1.0)." % k)
            bad = True
    for k in ("authors", "capabilities"):
        v = m.get(k)
        if k in m and v is not None and (not isinstance(v, list) or not all(isinstance(x, str) for x in v)):
            rep.error(W, "\"%s\"は文字の並び [\"…\"] にしてください。" % k, "\"%s\" must be a list of strings [\"…\"]." % k)
            bad = True
    if bad:
        raise Stop()
    if m.get("format") != "unlim-input-layout" or m.get("formatVersion") != 1 or m.get("runtimeApi") != 1:
        rep.error(W, "\"format\": \"unlim-input-layout\"・\"formatVersion\": 1・\"runtimeApi\": 1の3つが要ります。",
                  "needs \"format\": \"unlim-input-layout\", \"formatVersion\": 1 and \"runtimeApi\": 1.")
        raise Stop()
    blen = lambda s: len(s.encode("utf-8"))
    pid = m.get("id", "")
    if not full(PACK_ID_RE, pid):
        rep.error(W, "\"id\"は英数字で始まり、英数字と . _ - だけの128字までにしてください（例: \"com.example.mykeys\"）。",
                  "\"id\" must start with a letter or digit and use only letters, digits, . _ - (128 at most), e.g. \"com.example.mykeys\".")
    ver = m.get("version", "")
    if not ver or blen(ver) > 64:
        rep.error(W, "\"version\"が要ります（例: \"1.0.0\"・64バイトまで）。", "\"version\" is needed (e.g. \"1.0.0\", 64 bytes at most).")
    name = m.get("name", "")
    if not name.strip() or blen(name) > 256:
        rep.error(W, "\"name\"が要ります（256バイトまで。日本語ならおよそ85字まで）。",
                  "\"name\" is needed (256 bytes at most).")
    if blen(m.get("description", "")) > 4096:
        rep.error(W, "\"description\"が長すぎます（4096バイトまで。日本語ならおよそ1300字まで）。",
                  "\"description\" is too long (4096 bytes at most).")
    authors = m.get("authors") or []
    if not authors or len(authors) > 16 or any(not a.strip() or blen(a) > 256 for a in authors):
        rep.error(W, "\"authors\"に作った人の名前を1〜16個入れてください（例: [\"Hanako\"]）。",
                  "\"authors\" needs 1 to 16 names (e.g. [\"Hanako\"]).")
    home = m.get("homepage", "")
    if home:
        mm = re.fullmatch(r"(https?)://([^/?#]*)(.*)", home, re.S)
        host = mm.group(2) if mm else ""
        if not mm or not host or "@" in host or blen(home) > 2048:
            rep.error(W, "\"homepage\"はhttp://かhttps://で始まる住所にしてください（要らなければ消す）。",
                      "\"homepage\" must be an http:// or https:// address (or remove it).")
    for k in ("entry", "stylesheet", "bindings"):
        if not m.get(k):
            rep.error(W, "\"%s\"が要ります。" % k, "\"%s\" is needed." % k)
    for k in ("entry", "stylesheet", "bindings", "icon", "preview", "licenseFile", "creditsFile"):
        p = m.get(k)
        if not p:
            continue
        why = path_problem(p)
        if why:
            rep.error(W, "\"%s\": \"%s\" — %s。" % (k, short(p), why), "\"%s\": \"%s\" — %s." % (k, short(p), why))
        elif p not in files:
            rep.error(W, "\"%s\"の\"%s\"がパックの中にありません（名前の大文字・小文字も同じにする）。" % (k, short(p)),
                      "\"%s\" names \"%s\", which is not in the pack (the case of the letters counts)." % (k, short(p)))
    seen = set()
    for c in m.get("capabilities") or []:
        if c not in CAPABILITIES or c in seen:
            rep.error(W, "\"capabilities\"の\"%s\"は使えません（使えるのは%sを1回ずつ）。" % (short(c), ", ".join(CAPABILITIES)),
                      "capability \"%s\" is not allowed (use %s, each once)." % (short(c), ", ".join(CAPABILITIES)))
        seen.add(c)
    return m


# ---------------------------------------------------------------- bindings.json
class Bad(Exception):
    pass


def compile_bindings(data, extended, sound_files, rep, where, quiet=False):
    """bindings.json (or one action of unlim2.json) -> {'actions': {id: compiled}, 'surfaces': {...}, 'sounds': {...}, ...}."""
    problems = []

    def fail(ja, en):
        problems.append((ja, en))
        raise Bad()

    def record(v, what_ja="", what_en=""):
        if not is_obj(v):
            fail("%sは { } のかたまりにしてください" % (what_ja or "ここ"), "%s must be an object { }" % (what_en or "this"))
        return v

    def fields(v, names, what_ja, what_en):
        record(v, what_ja, what_en)
        for k in v:
            if k not in names:
                fail("%sに\"%s\"は書けません（書けるのは%s）" % (what_ja, short(k), " ".join(names)),
                     "%s cannot have \"%s\" (allowed: %s)" % (what_en, short(k), " ".join(names)))

    def entries(v, mx, what_ja, what_en):
        record(v, what_ja, what_en)
        if len(v) > mx:
            fail("%sが多すぎます（%dまで）" % (what_ja, mx), "too many in %s (%d at most)" % (what_en, mx))
        for k in v:
            if not full(ID_RE, k):
                fail("名前\"%s\"は英数字で始まり、英数字と _ - だけの64字までにしてください" % short(k),
                     "the name \"%s\" must start with a letter or digit and use letters, digits, _ and - (64 at most)" % short(k))
        return list(v.items())

    def key(name):
        if not key_ok(name, extended):
            hint = guess_key(name)
            if hint:
                fail("キーの名前\"%s\"は使えません。\"%s\"のつもりですか？" % (short(name), hint),
                     "the key name \"%s\" is not known. Did you mean \"%s\"?" % (short(name), hint))
            fail("キーの名前\"%s\"は使えません（使える名前はrules.mdの表）" % short(name),
                 "the key name \"%s\" is not known (see the table in rules.md)" % short(name))
        return name

    def chord(keys):
        if not isinstance(keys, list) or not keys or len(keys) > 8:
            fail("\"keys\"は1〜8個のキーの名前の並びにしてください", "\"keys\" must be a list of 1 to 8 key names")
        out = [key(k) for k in keys]
        if len(set(out)) != len(out):
            fail("\"keys\"に同じキーが2回あります", "a key is twice in \"keys\"")
        return out

    def step(v):
        record(v, "マクロの段", "a macro step")
        kind = v.get("kind")
        if kind == "key":
            fields(v, ["kind", "code"], "\"key\"", "\"key\"")
            return {"type": "chord", "keys": chord([v.get("code")])}
        if kind == "chord":
            fields(v, ["kind", "keys"], "\"chord\"", "\"chord\"")
            return {"type": "chord", "keys": chord(v.get("keys"))}
        if kind == "text":
            fields(v, ["kind", "value"], "\"text\"", "\"text\"")
            t = v.get("value")
            if not isinstance(t, str) or js_len(t) > 8192:
                fail("\"text\"の\"value\"は8192字までの文字にしてください", "\"text\" needs a \"value\" string of 8192 characters at most")
            return {"type": "text", "text": t}
        if kind == "wait":
            fields(v, ["kind", "milliseconds"], "\"wait\"", "\"wait\"")
            ms = v.get("milliseconds")
            if not is_num(ms) or ms < 0 or ms > 60000:
                fail("\"wait\"の\"milliseconds\"は0〜60000の数にしてください", "\"wait\" needs \"milliseconds\" from 0 to 60000")
            return {"type": "wait", "ms": ms}
        fail("\"kind\": \"%s\"は使えません" % short(kind), "\"kind\": \"%s\" is not known" % short(kind))

    result = {"actions": {}, "surfaces": {}, "sounds": {}, "feedback": {}, "surface_feedback": {}, "default": None}
    ok = True

    def guarded(label, fn):
        nonlocal ok
        try:
            fn()
        except Bad:
            ok = False
            ja, en = problems[-1]
            if not quiet:
                rep.error(where, (label[0] + ": " if label[0] else "") + end_ja(ja), (label[1] + ": " if label[1] else "") + end_en(en))

    def top():
        fields(data, ["actions", "surfaces", "feedback"], "bindings.jsonのいちばん外", "the top of bindings.json")
    guarded(("", ""), top)
    if not ok:
        return None
    try:
        acts = entries(data.get("actions"), 256, "\"actions\"", "\"actions\"")
    except Bad:
        ja, en = problems[-1]
        if not quiet:
            rep.error(where, "\"actions\": " + ja + "。", "\"actions\": " + en + ".")
        return None

    for name, value in acts:
        def one(name=name, value=value):
            record(value, "動き", "an action")
            kind = value.get("kind")
            if kind == "layer":
                fields(value, ["kind", "target"], "\"layer\"", "\"layer\"")
                if not full(ID_RE, value.get("target")):
                    fail("\"layer\"の\"target\"に層の名前を書いてください", "\"layer\" needs a \"target\" (the name of a layer)")
                result["actions"][name] = {"kind": "layer", "target": value["target"], "mode": "toggle", "keys": []}
                return
            if kind == "hold":
                fields(value, ["kind", "keys"], "\"hold\"", "\"hold\"")
                result["actions"][name] = {"kind": "hold", "keys": chord(value.get("keys"))}
                return
            if kind == "mouseHold":
                fields(value, ["kind", "button"], "\"mouseHold\"", "\"mouseHold\"")
                if value.get("button") not in ("left", "right"):
                    fail("\"mouseHold\"の\"button\"は\"left\"か\"right\"", "\"mouseHold\" needs \"button\": \"left\" or \"right\"")
                result["actions"][name] = {"kind": "mouseHold", "button": value["button"]}
                return
            if kind == "macro":
                fields(value, ["kind", "steps"], "\"macro\"", "\"macro\"")
                st = value.get("steps")
                if not isinstance(st, list) or not st or len(st) > 256:
                    fail("\"macro\"の\"steps\"は1〜256段にしてください", "\"macro\" needs 1 to 256 \"steps\"")
                plan = [step(s) for s in st]
            else:
                plan = [step(value)]
            if sum(s.get("ms", 0) for s in plan) > 300000 or sum(js_len(s.get("text", "")) for s in plan) > 8192:
                fail("待ちの合計は300秒まで・文字の合計は8192字までです", "the waits add up to 300 s at most and the text to 8192 characters")
            result["actions"][name] = {"kind": "tap" if kind in ("key", "chord") else "run", "steps": plan, "src": kind}
        guarded(("動き\"%s\"" % short(name), "action \"%s\"" % short(name)), one)

    if "surfaces" in data:
        def surfaces():
            for name, value in entries(data["surfaces"], 16, "\"surfaces\"", "\"surfaces\""):
                fields(value, ["kind", "mode", "gestureProfile"], "トラックパッド\"%s\"" % name, "trackpad \"%s\"" % name)
                if value.get("kind") != "trackpad" or value.get("mode") != "relative" or value.get("gestureProfile") != "standard":
                    fail("トラックパッドは{\"kind\": \"trackpad\", \"mode\": \"relative\", \"gestureProfile\": \"standard\"}のとおりに書いてください",
                         "a trackpad must be exactly {\"kind\": \"trackpad\", \"mode\": \"relative\", \"gestureProfile\": \"standard\"}")
                result["surfaces"][name] = dict(value)
        guarded(("\"surfaces\"", "\"surfaces\""), surfaces)

    if "feedback" in data:
        fb = data["feedback"]

        def feedback():
            fields(fb, ["sounds", "defaultKeyPress", "actions", "surfaces"], "\"feedback\"", "\"feedback\"")
            for name, value in entries(fb.get("sounds"), 64, "\"feedback\"の\"sounds\"", "\"sounds\" of \"feedback\""):
                fields(value, ["file", "gain"], "音\"%s\"" % name, "sound \"%s\"" % name)
                f = value.get("file")
                if not isinstance(f, str) or f not in sound_files:
                    fail("音\"%s\"の\"file\": \"%s\"がパックの中の.wavにありません（名前はパックのいちばん上から、例: \"sounds/click.wav\"）"
                         % (name, short(f)),
                         "sound \"%s\": \"file\" \"%s\" is not a .wav in the pack (write the path from the top, e.g. \"sounds/click.wav\")"
                         % (name, short(f)))
                g = value.get("gain")
                if not is_num(g) or g < 0 or g > 1:
                    fail("音\"%s\"の\"gain\"は0〜1の数にしてください" % name, "sound \"%s\" needs a \"gain\" from 0 to 1" % name)
                result["sounds"][name] = {"file": f, "gain": g}

            def sound(n):
                if n not in result["sounds"]:
                    fail("音の名前\"%s\"は\"sounds\"にありません" % short(n), "the sound \"%s\" is not in \"sounds\"" % short(n))
                return n
            if "defaultKeyPress" in fb:
                result["default"] = sound(fb["defaultKeyPress"])
            if "actions" in fb:
                for name, value in entries(fb["actions"], 256, "\"feedback\"の\"actions\"", "\"actions\" of \"feedback\""):
                    if name not in result["actions"] and name not in [a for a, _ in acts]:
                        fail("\"feedback\"の\"actions\"の\"%s\"という動きはありません" % name, "\"feedback\" names the action \"%s\", which does not exist" % name)
                    fields(value, ["onPress", "onComplete"], "音の割り当て\"%s\"" % name, "the sounds of \"%s\"" % name)
                    result["feedback"][name] = {ev: sound(s) for ev, s in value.items()}
            if "surfaces" in fb:
                for name, value in entries(fb["surfaces"], 16, "\"feedback\"の\"surfaces\"", "\"surfaces\" of \"feedback\""):
                    if name not in result["surfaces"]:
                        fail("\"feedback\"の\"surfaces\"の\"%s\"というトラックパッドはありません" % name,
                             "\"feedback\" names the trackpad \"%s\", which does not exist" % name)
                    fields(value, ["onLeftClick", "onRightClick"], "トラックパッドの音\"%s\"" % name, "the sounds of trackpad \"%s\"" % name)
                    result["surface_feedback"][name] = {ev: sound(s) for ev, s in value.items()}
        guarded(("\"feedback\"", "\"feedback\""), feedback)
    return result if ok else None


# ---------------------------------------------------------------- unlim2.json
STEP_KEYS = {
    "esc": "Escape", "tab": "Tab", "enter": "Enter", "space": "Space", "bksp": "Backspace", "del": "Delete", "ins": "Insert",
    "up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight", "home": "Home", "end": "End",
    "pgup": "PageUp", "pgdn": "PageDown", "-": "Minus", "=": "Equal", "[": "BracketLeft", "]": "BracketRight", ";": "Semicolon",
    "'": "Quote", ",": "Comma", ".": "Period", "/": "Slash", "\\": "Backslash", "`": "Backquote", "yen": "IntlYen", "ro": "IntlRo",
    "ctrl": "ControlLeft", "alt": "AltLeft", "shift": "ShiftLeft", "meta": "OSLeft", "caps": "CapsLock",
    "numadd": "NumpadAdd", "numsub": "NumpadSubtract", "nummul": "NumpadMultiply", "numdiv": "NumpadDivide", "numdec": "NumpadDecimal",
    "numenter": "NumpadEnter", "numeq": "NumpadEqual", "numcomma": "NumpadComma", "numlock": "NumLock", "print": "PrintScreen",
    "pause": "Pause", "scroll": "ScrollLock", "menu": "ContextMenu", "eisu": "Lang2", "kana": "Lang1", "henkan": "Convert",
    "muhenkan": "NonConvert", "volup": "AudioVolumeUp", "voldown": "AudioVolumeDown", "mute": "AudioVolumeMute",
    "play": "MediaPlayPause", "next": "MediaTrackNext", "prev": "MediaTrackPrevious", "stop": "MediaStop"}
for _c in "abcdefghijklmnopqrstuvwxyz":
    STEP_KEYS[_c] = "Key" + _c.upper()
for _d in "0123456789":
    STEP_KEYS[_d] = "Digit" + _d
    STEP_KEYS["num" + _d] = "Numpad" + _d
for _f in range(1, 25):
    STEP_KEYS["f%d" % _f] = "F%d" % _f
STEP_MOD_OF = {"ctrl": "ctrl", "alt": "alt", "shift": "shift", "meta": "os"}
STEP_MODS = ["primary", "ctrl", "alt", "shift", "os"]
STEP_MOD_CODE = {"primary": "MetaLeft", "ctrl": "ControlLeft", "alt": "AltLeft", "shift": "ShiftLeft", "os": "OSLeft"}
STEP_PRESS = ["primary", "ctrl", "os", "alt", "shift"]
EXTRA_ACTS = ("act:voice act:hmic act:full act:screen act:clip act:xfer act:pad act:ds act:ctl act:ime act:bar act:more act:keys act:zoom "
              "act:fill act:theme act:vd act:pack act:release").split()


def compile_extra(data, base, sound_files, bindings_raw, rep):
    """unlim2.json over the compiled bindings.json. Returns (bindings, extra) or None."""
    W = "unlim2.json"
    errs = []

    def fail(ja, en):
        errs.append((ja, en))
        raise Bad()

    def record(v, what_ja, what_en):
        if not is_obj(v):
            fail("%sは { } のかたまりにしてください" % what_ja, "%s must be an object { }" % what_en)
        return v

    def fields(v, names, what_ja, what_en):
        record(v, what_ja, what_en)
        for k in v:
            if k not in names:
                fail("%sに\"%s\"は書けません（書けるのは%s）" % (what_ja, short(k), " ".join(names)),
                     "%s cannot have \"%s\" (allowed: %s)" % (what_en, short(k), " ".join(names)))

    def intv(v, lo, hi, ja, en):
        if not is_int(v) or v < lo or v > hi:
            fail("%sは%d〜%dの整数にしてください" % (ja, lo, hi), "%s must be a whole number from %d to %d" % (en, lo, hi))
        return int(v)

    def numv(v, lo, hi, ja, en):
        if not is_num(v) or v < lo or v > hi:
            fail("%sは%s〜%sの数にしてください" % (ja, lo, hi), "%s must be a number from %s to %s" % (en, lo, hi))
        return v

    def arr(v, lo, hi, ja, en):
        if not isinstance(v, list) or len(v) < lo or len(v) > hi:
            fail("%sは%d〜%d個の並び [ ] にしてください" % (ja, lo, hi), "%s must be a list of %d to %d items" % (en, lo, hi))
        return v

    actions = dict(base["actions"])
    extra = {"v": 1}

    def via_older(value):
        r = compile_bindings({"actions": {"x": value}}, True, sound_files, rep, W, quiet=True)
        if r is None:
            fail("古い形の動き（key・chord・text・macro・mouseHold・holdのキー）に誤りがあります（キーの名前などを見てください）",
                 "an action of an older kind (key, chord, text, macro, mouseHold, the keys of hold) is wrong (check the key names)")
        return r["actions"]["x"]

    def key_list(keys, mx=8):
        arr(keys, 1, mx, "\"keys\"", "\"keys\"")
        return via_older({"kind": "hold", "keys": keys})["keys"]

    def one_action(value, inline):
        record(value, "動き", "an action")
        kind = value.get("kind")
        if kind in ("key", "chord", "text", "macro", "mouseHold"):
            if inline and kind in ("macro", "mouseHold"):
                fail("tapHoldの中に\"%s\"は書けません" % kind, "\"%s\" cannot be inside a tapHold" % kind)
            return via_older(value)
        if kind == "hold":
            fields(value, ["kind", "keys", "to", "latch"], "\"hold\"", "\"hold\"")
            keys = key_list(value.get("keys"))
            out = {"kind": "hold", "keys": keys}
            if "to" in value:
                if value["to"] != "host" or value.get("keys") != ["CapsLock"]:
                    fail("\"to\": \"host\"は\"keys\": [\"CapsLock\"]の時だけ書けます", "\"to\": \"host\" only goes with \"keys\": [\"CapsLock\"]")
                out["keys"] = [HOST_CAPS]
            if "latch" in value:
                if not isinstance(value["latch"], bool):
                    fail("\"latch\"はtrueかfalse", "\"latch\" must be true or false")
                if value["latch"] and not all(k in MODIFIER_CODES for k in out["keys"]):
                    fail("\"latch\": trueはShift・Control・Alt・Meta・OSのキーだけに使えます", "\"latch\": true is only for Shift, Control, Alt, Meta and OS keys")
                if value["latch"]:
                    out["latch"] = True
            return out
        if kind == "layer":
            fields(value, ["kind", "target", "mode", "keys"], "\"layer\"", "\"layer\"")
            if not full(NAME_RE, value.get("target")):
                fail("\"layer\"の\"target\"は英字で始まる層の名前にしてください", "\"layer\" needs a \"target\" that starts with a letter")
            mode = value.get("mode", "toggle")
            if mode not in ("toggle", "hold", "once"):
                fail("\"mode\"は\"toggle\"・\"hold\"・\"once\"のどれか", "\"mode\" must be \"toggle\", \"hold\" or \"once\"")
            keys = key_list(value["keys"]) if "keys" in value else []
            langs = [k for k in keys if k in ("Lang1", "Lang2")]
            if len(langs) > 1:
                fail("\"keys\"にLang1とLang2を両方は書けません", "\"keys\" cannot have both Lang1 and Lang2")
            out = {"kind": "layer", "target": value["target"], "mode": mode, "keys": [k for k in keys if k not in ("Lang1", "Lang2")]}
            if langs:
                out["ime"] = "ja" if langs[0] == "Lang1" else "en"
            return out
        if kind == "tapHold":
            if inline:
                fail("tapHoldの中にtapHoldは書けません", "a tapHold cannot be inside a tapHold")
            fields(value, ["kind", "tap", "hold", "ms"], "\"tapHold\"", "\"tapHold\"")
            ms = value.get("ms", 200)
            if not is_int(ms) or ms < 120 or ms > 500:
                fail("\"ms\"は120〜500の整数", "\"ms\" must be a whole number from 120 to 500")
            if "tap" not in value or "hold" not in value:
                fail("\"tapHold\"には\"tap\"と\"hold\"の両方が要ります", "a \"tapHold\" needs both \"tap\" and \"hold\"")

            def inner(v):
                a = one_action(v, True)
                if a["kind"] not in ("tap", "hold", "run", "layer", "steps", "act", "ime"):
                    fail("tapHoldの中に、この種類は書けません", "this kind cannot be inside a tapHold")
                return a
            return {"kind": "tapHold", "tap": inner(value["tap"]), "hold": inner(value["hold"]), "ms": ms}
        if kind == "steps":
            fields(value, ["kind", "steps"], "\"steps\"", "\"steps\"")
            return steps_action(value.get("steps"))
        if kind == "act":
            fields(value, ["kind", "act"], "\"act\"", "\"act\"")
            if value.get("act") not in EXTRA_ACTS:
                fail("\"act\"の\"%s\"は使えません" % short(value.get("act")), "\"act\" \"%s\" is not known" % short(value.get("act")))
            return {"kind": "act", "act": value["act"]}
        if kind == "ime":
            fields(value, ["kind", "to"], "\"ime\"", "\"ime\"")
            if value.get("to") not in ("ja", "en", "flip"):
                fail("\"ime\"の\"to\"は\"ja\"・\"en\"・\"flip\"のどれか", "\"ime\" needs \"to\": \"ja\", \"en\" or \"flip\"")
            return {"kind": "ime", "to": value["to"]}
        if kind == "flick":
            if inline:
                fail("tapHoldの中にflickは書けません", "a flick cannot be inside a tapHold")
            fields(value, ["kind", "c", "l", "u", "r", "d", "turn"], "\"flick\"", "\"flick\"")
            if "turn" in value:
                if value["turn"] is not True or len(value) != 2:
                    fail("\"turn\"はtrueだけで、ほかは書かない", "\"turn\" must be true and alone")
                return {"kind": "flick", "turn": True}
            out = {"kind": "flick"}
            for way in ("c", "l", "u", "r", "d"):
                if way not in value:
                    if way == "c":
                        fail("\"flick\"には\"c\"が要ります", "a \"flick\" needs \"c\"")
                    continue
                g = value[way]
                if not isinstance(g, str) or len(g) != 1 or unicodedata.category(g) in ("Cc", "Cf", "Zl", "Zp", "Cs"):
                    fail("\"flick\"の字は見える1字にしてください", "each \"flick\" character must be one visible character")
                out[way] = g
            return out
        fail("\"kind\": \"%s\"は使えません" % short(kind), "\"kind\": \"%s\" is not known" % short(kind))

    def steps_action(steps):
        arr(steps, 1, 64, "\"steps\"", "\"steps\"")
        total = 0
        out = []
        for st in steps:
            fields(st, ["mods", "keys"], "段", "a step")
            mods = st.get("mods", [])
            arr(mods, 0, 5, "\"mods\"", "\"mods\"")
            seen_mod = []
            for mo in mods:
                if mo not in STEP_MODS or mo in seen_mod:
                    fail("\"mods\"に書けるのはprimary・ctrl・alt・shift・osを1回ずつ", "\"mods\" may have primary, ctrl, alt, shift, os, each once")
                seen_mod.append(mo)
            keys = arr(st.get("keys"), 1, 16, "段の\"keys\"", "the \"keys\" of a step")
            total += len(keys)
            seen = set()
            codes = []
            for k in keys:
                if not isinstance(k, str) or k not in STEP_KEYS:
                    fail("段のキー\"%s\"は使えません（a〜z・0〜9・f1〜f24・esc・tab・enter・space・upなど）" % short(k),
                         "the step key \"%s\" is not known (a-z, 0-9, f1-f24, esc, tab, enter, space, up ...)" % short(k))
                if k in seen:
                    fail("1つの段に同じキーが2回あります", "the same key twice in one step")
                seen.add(k)
                mod = STEP_MOD_OF.get(k, "")
                if mod and (len(keys) != 1 or mod in seen_mod or (mod in ("ctrl", "os") and "primary" in seen_mod)):
                    fail("修飾キー（ctrl・alt・shift・meta）は\"mods\"に書いてください", "write modifier keys (ctrl, alt, shift, meta) in \"mods\"")
                if k == "del" and "alt" in seen_mod and ("ctrl" in seen_mod or "primary" in seen_mod):
                    fail("Ctrl+Alt+Delは使えません", "Ctrl+Alt+Del is not allowed")
                codes.append(STEP_KEYS[k])
            out.append({"mods": [m for m in STEP_MODS if m in seen_mod], "keys": list(keys), "codes": codes,
                        "press": [STEP_MOD_CODE[m] for m in STEP_PRESS if m in seen_mod]})
        if total > 64:
            fail("段のキーは合わせて64個まで", "64 keys in all steps at most")
        if len(out) == 1 and len(out[0]["keys"]) == 1:
            fail("1段で1キーなら\"steps\"でなく\"hold\"にしてください", "one step with one key: use \"hold\" instead of \"steps\"")
        names = [s["press"] + s["codes"] for s in out]
        return {"kind": "steps", "held": len(out) == 1, "steps": out, "stepNames": names}

    ok = True

    def guarded(label, fn):
        nonlocal ok
        try:
            fn()
        except Bad:
            ok = False
            ja, en = errs[-1]
            rep.error(W, (label[0] + ": " if label[0] else "") + end_ja(ja), (label[1] + ": " if label[1] else "") + end_en(en))

    def top():
        fields(data, ["v", "actions", "feedback", "parts", "layouts", "hits", "through", "board", "size", "shift", "faces", "options",
                      "adds", "surfaces"], "unlim2.jsonのいちばん外", "the top of unlim2.json")
        if data.get("v") != 1 or isinstance(data.get("v"), bool):
            fail("\"v\": 1が要ります", "\"v\": 1 is needed")
    guarded(("", ""), top)
    if not ok:
        return None
    base_ids = set(base["actions"])
    pad_ids = set(base["surfaces"])

    if "actions" in data:
        def acts():
            record(data["actions"], "\"actions\"", "\"actions\"")
            if len(data["actions"]) > 256:
                fail("\"actions\"が多すぎます（256まで）", "too many \"actions\" (256 at most)")
        guarded(("", ""), acts)
        if ok:
            for name, value in data["actions"].items():
                def one(name=name, value=value):
                    if not full(ID_RE, name) or name not in base_ids:
                        fail("bindings.jsonに無い動きです（unlim2.jsonの動きは、bindings.jsonの同じ名前の動きを上書きします）",
                             "it is not an action of bindings.json (unlim2.json replaces the action of the same name)")
                    actions[name] = one_action(value, False)
                guarded(("動き\"%s\"" % short(name), "action \"%s\"" % short(name)), one)

    sound_spec = dict(base["sounds"])
    seq = {}
    haptic = None
    if "feedback" in data:
        def feedback():
            nonlocal haptic
            fb = data["feedback"]
            fields(fb, ["sounds", "haptic"], "\"feedback\"", "\"feedback\"")
            if "sounds" in fb:
                record(fb["sounds"], "\"sounds\"", "\"sounds\"")
                for name, item in fb["sounds"].items():
                    if not full(ID_RE, name) or name not in sound_spec:
                        fail("音\"%s\"はbindings.jsonの\"sounds\"にありません" % short(name), "sound \"%s\" is not in the \"sounds\" of bindings.json" % short(name))
                    fields(item, ["file", "gain"], "音\"%s\"" % name, "sound \"%s\"" % name)
                    fl = item.get("file")
                    files_ = [fl] if isinstance(fl, str) else arr(fl, 1, 4, "\"file\"", "\"file\"")
                    for f in files_:
                        if not isinstance(f, str) or f not in sound_files:
                            fail("音の\"file\": \"%s\"がパックの中の.wavにありません" % short(f), "sound file \"%s\" is not a .wav in the pack" % short(f))
                    gain = item["gain"] if "gain" in item else sound_spec[name]["gain"]
                    if "gain" in item:
                        numv(gain, 0, 1, "\"gain\"", "\"gain\"")
                    sound_spec[name] = {"file": files_[0], "gain": gain}
                    if len(files_) > 1:
                        ids = [name]
                        for i, f in enumerate(files_[1:]):
                            n = "%s#%d" % (name, i + 1)
                            sound_spec[n] = {"file": f, "gain": gain}
                            ids.append(n)
                        seq[name] = ids
            if "haptic" in fb:
                h = record(fb["haptic"], "\"haptic\"", "\"haptic\"")
                fields(h, ["default", "actions"], "\"haptic\"", "\"haptic\"")

                def level(v):
                    if v not in ("off", "light", "heavy"):
                        fail("振動は\"off\"・\"light\"・\"heavy\"のどれか", "a vibration level is \"off\", \"light\" or \"heavy\"")
                    return v
                by = {}
                if "actions" in h:
                    record(h["actions"], "\"haptic\"の\"actions\"", "\"actions\" of \"haptic\"")
                    if len(h["actions"]) > 256:
                        fail("\"haptic\"の\"actions\"が多すぎます", "too many \"actions\" in \"haptic\"")
                    for n, v in h["actions"].items():
                        if not full(ID_RE, n) or n not in actions:
                            fail("振動の\"%s\"という動きはありません" % short(n), "\"haptic\" names the action \"%s\", which does not exist" % short(n))
                        by[n] = level(v)
                haptic = {"default": level(h["default"]) if "default" in h else "light", "actions": by}
        guarded(("\"feedback\"", "\"feedback\""), feedback)

    def form():
        if "parts" in data:
            parts = []
            for p in arr(data["parts"], 1, 6, "\"parts\"", "\"parts\""):
                fields(p, ["id", "cols", "rows", "kind"], "\"parts\"の1つ", "a part")
                if not full(NAME_RE, p.get("id")):
                    fail("\"parts\"の\"id\"は英字で始まる名前に", "a part needs an \"id\" that starts with a letter")
                if p.get("kind", "keys") not in ("keys", "pad"):
                    fail("\"parts\"の\"kind\"は\"keys\"か\"pad\"", "a part's \"kind\" is \"keys\" or \"pad\"")
                intv(p.get("cols"), 1, 64, "\"cols\"", "\"cols\"")
                intv(p.get("rows"), 1, 64, "\"rows\"", "\"rows\"")
                parts.append(p["id"])
            if len(set(parts)) != len(parts):
                fail("\"parts\"に同じidが2回あります", "the same part id twice")
            extra["parts"] = parts
        if "layouts" in data:
            lays = []
            for item in arr(data["layouts"], 1, 6, "\"layouts\"", "\"layouts\""):
                fields(item, ["id", "min"], "\"layouts\"の1つ", "a layout")
                if not full(NAME_RE, item.get("id")):
                    fail("\"layouts\"の\"id\"は英字で始まる名前に", "a layout needs an \"id\" that starts with a letter")
                if "min" in item:
                    for v in arr(item["min"], 2, 2, "\"min\"", "\"min\""):
                        numv(v, 0, 8192, "\"min\"", "\"min\"")
                lays.append(item["id"])
            if len(set(lays)) != len(lays):
                fail("\"layouts\"に同じidが2回あります", "the same layout id twice")
            extra["layouts"] = lays
        if set(extra.get("parts", [])) & set(extra.get("layouts", [])):
            fail("同じidが\"parts\"と\"layouts\"の両方にあります", "an id is both a part and a layout")
        if "hits" in data:
            record(data["hits"], "\"hits\"", "\"hits\"")
            if len(data["hits"]) > 256:
                fail("\"hits\"が多すぎます", "too many \"hits\"")
            for n, pts in data["hits"].items():
                if not full(ID_RE, n) or (n not in base_ids and n not in pad_ids):
                    fail("\"hits\"の\"%s\"という動きはありません" % short(n), "\"hits\" names \"%s\", which does not exist" % short(n))
                for p in arr(pts, 3, 24, "\"hits\"の点", "the points of \"hits\""):
                    for v in arr(p, 2, 2, "点", "a point"):
                        numv(v, 0, 100, "点", "a point")
        if "through" in data and not isinstance(data["through"], bool):
            fail("\"through\"はtrueかfalse", "\"through\" must be true or false")
        if "board" in data:
            b = arr(data["board"], 1, 4, "\"board\"", "\"board\"")
            for i in b:
                if not full(NAME_RE, i):
                    fail("\"board\"は英字で始まるidの並び", "\"board\" is a list of ids that start with a letter")
            if len(set(b)) != len(b):
                fail("\"board\"に同じidが2回あります", "the same id twice in \"board\"")
            extra["board"] = list(b)
        if "size" in data:
            s = data["size"]
            fields(s, ["narrow", "wide", "at"], "\"size\"", "\"size\"")
            for k in ("narrow", "wide"):
                if k in s:
                    fields(s[k], ["cols", "rows"], "\"size\"の\"%s\"" % k, "\"%s\" of \"size\"" % k)
                    intv(s[k].get("cols"), 1, 64, "\"%s\"の\"cols\"" % k, "\"cols\" of \"%s\"" % k)
                    intv(s[k].get("rows"), 1, 64, "\"%s\"の\"rows\"" % k, "\"rows\" of \"%s\"" % k)
            if "at" in s:
                numv(s["at"], 100, 4096, "\"at\"", "\"at\"")
            extra["size"] = s
        opts = []
        if "options" in data:
            for o in arr(data["options"], 0, 8, "\"options\"", "\"options\""):
                fields(o, ["id", "label"], "\"options\"の1つ", "an option")
                if not isinstance(o.get("id"), str) or not re.fullmatch(r"[a-z0-9-]{1,16}", o["id"]):
                    fail("\"options\"の\"id\"は小文字の英数字と - の16字まで", "an option \"id\" is lowercase letters, digits and - (16 at most)")
                lb = o.get("label")
                if not isinstance(lb, str) or not lb or len(lb) > 40:
                    fail("\"options\"の\"label\"は1〜40字", "an option \"label\" has 1 to 40 characters")
                opts.append(o["id"])
            if len(set(opts)) != len(opts):
                fail("\"options\"に同じidが2回あります", "the same option id twice")
        if "shift" in data:
            record(data["shift"], "\"shift\"", "\"shift\"")
            if len(data["shift"]) > 16:
                fail("\"shift\"が多すぎます", "too many in \"shift\"")
            for layer, rule in data["shift"].items():
                if not full(NAME_RE, layer):
                    fail("\"shift\"の層の名前が英字で始まっていません", "a layer name in \"shift\" must start with a letter")
                if rule in ("us", "jis"):
                    continue
                if not is_obj(rule) or len(rule) != 1 or list(rule.values())[0] != "jis" or list(rule)[0] not in set(opts) | {"jis"}:
                    fail("\"shift\"の決まりは\"us\"・\"jis\"・{\"選ぶ物のid\": \"jis\"}のどれか", "a \"shift\" rule is \"us\", \"jis\" or {\"option id\": \"jis\"}")
            extra["shift"] = list(data["shift"])
        if "faces" in data:
            record(data["faces"], "\"faces\"", "\"faces\"")
            if len(data["faces"]) > 16:
                fail("\"faces\"が多すぎます", "too many in \"faces\"")
            for layer, f in data["faces"].items():
                if not full(NAME_RE, layer):
                    fail("\"faces\"の層の名前が英字で始まっていません", "a layer name in \"faces\" must start with a letter")
                fields(f, ["game"], "\"faces\"の1つ", "a face")
                if "game" in f and not isinstance(f["game"], bool):
                    fail("\"game\"はtrueかfalse", "\"game\" must be true or false")
            extra["faces"] = list(data["faces"])
        if "adds" in data:
            a = data["adds"]
            fields(a, ["slots", "parts", "one", "css"], "\"adds\"", "\"adds\"")
            slots = {}
            if "slots" in a:
                fields(a["slots"], ["top", "side"], "\"slots\"", "\"slots\"")
                for k in ("top", "side"):
                    if k in a["slots"]:
                        if not full(NAME_RE, a["slots"][k]):
                            fail("\"slots\"のidは英字で始まる名前", "a slot id must start with a letter")
                        slots[k] = a["slots"][k]
                if not slots:
                    fail("\"slots\"が空です", "\"slots\" is empty")
                if slots.get("top") and slots.get("top") == slots.get("side"):
                    fail("\"top\"と\"side\"に同じidは使えません", "\"top\" and \"side\" cannot be the same id")
            pieces = []
            if "parts" in a:
                record(a["parts"], "\"adds\"の\"parts\"", "\"parts\" of \"adds\"")
                for k, p in a["parts"].items():
                    if k not in ("f", "nav", "np", "sym", "jp"):
                        fail("\"adds\"の\"parts\"に\"%s\"は書けません" % short(k), "\"adds\" cannot have the part \"%s\"" % short(k))
                    fields(p, ["top", "side", "rows"], "足す部品", "an added part")
                    for side in ("top", "side"):
                        if side in p and (not isinstance(p[side], str) or js_len(p[side]) > TEXT_LIMIT):
                            fail("足す部品のHTMLが文字でないか長すぎます", "the HTML of an added part is not text or is too long")
                    if not p.get("top") and not p.get("side"):
                        fail("足す部品にHTMLがありません", "an added part has no HTML")
                    if p.get("top") and not slots.get("top"):
                        fail("\"top\"を使うには\"slots\"の\"top\"が要ります", "\"top\" needs \"slots\".\"top\"")
                    if p.get("side") and not slots.get("side"):
                        fail("\"side\"を使うには\"slots\"の\"side\"が要ります", "\"side\" needs \"slots\".\"side\"")
                    for v in arr(p.get("rows", [0, 0, 0]), 3, 3, "\"rows\"", "\"rows\""):
                        numv(v, 0, 20, "\"rows\"", "\"rows\"")
                    for side in ("top", "side"):
                        if p.get(side):
                            pieces.append(p[side])
            if "one" in a:
                record(a["one"], "\"adds\"の\"one\"", "\"one\" of \"adds\"")
                if len(a["one"]) > 40:
                    fail("\"one\"は40個まで", "\"one\" has 40 items at most")
                for k, v in a["one"].items():
                    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", k):
                        fail("\"one\"の名前は英字で始まる名前", "a \"one\" name must start with a letter")
                    fields(v, ["label", "html"], "\"one\"の1つ", "an item of \"one\"")
                    if not isinstance(v.get("label"), str) or not v["label"] or len(v["label"]) > 40:
                        fail("\"label\"は1〜40字", "\"label\" has 1 to 40 characters")
                    if not isinstance(v.get("html"), str) or not v["html"] or js_len(v["html"]) > 8192:
                        fail("\"html\"は1〜8192字", "\"html\" has 1 to 8192 characters")
                    pieces.append(v["html"])
                if a["one"] and not slots.get("top"):
                    fail("\"one\"を使うには\"slots\"の\"top\"が要ります", "\"one\" needs \"slots\".\"top\"")
            if "css" in a and (not isinstance(a["css"], str) or js_len(a["css"]) > TEXT_LIMIT):
                fail("\"adds\"の\"css\"が文字でないか長すぎます", "the \"css\" of \"adds\" is not text or is too long")
            extra["adds"] = {"slots": slots, "pieces": pieces, "css": a.get("css") or ""}
        if "surfaces" in data:
            record(data["surfaces"], "\"surfaces\"", "\"surfaces\"")
            for n, s in data["surfaces"].items():
                if not full(ID_RE, n) or n not in pad_ids:
                    fail("\"surfaces\"の\"%s\"というトラックパッドはbindings.jsonにありません" % short(n),
                         "\"surfaces\" names the trackpad \"%s\", which is not in bindings.json" % short(n))
                fields(s, ["speed", "scroll", "tap", "rail", "three"], "トラックパッド\"%s\"" % n, "trackpad \"%s\"" % n)
                if "speed" in s:
                    numv(s["speed"], 0.25, 4, "\"speed\"", "\"speed\"")
                if "scroll" in s:
                    numv(s["scroll"], -4, 4, "\"scroll\"", "\"scroll\"")
                    if abs(s["scroll"]) < 0.25:
                        fail("\"scroll\"は-4〜-0.25か0.25〜4", "\"scroll\" must be from -4 to -0.25 or from 0.25 to 4")
                for k in ("tap", "rail"):
                    if k in s and not isinstance(s[k], bool):
                        fail("\"%s\"はtrueかfalse" % k, "\"%s\" must be true or false" % k)
                if "three" in s:
                    fields(s["three"], ["tap", "up", "down", "left", "right"], "\"three\"", "\"three\"")
                    for g, i in s["three"].items():
                        if not full(ID_RE, i) or i not in actions or actions[i]["kind"] not in ("tap", "run", "steps", "act"):
                            fail("\"three\"には、すぐ終わる動き（key・chord・text・macro・steps）の名前を書いてください",
                                 "\"three\" needs actions that are done at once (key, chord, text, macro, steps)")
    guarded(("", ""), form)
    if not ok:
        return None
    bindings = dict(base)
    bindings["actions"] = actions
    bindings["sounds"] = sound_spec
    bindings["seq"] = seq
    bindings["haptic"] = haptic
    return bindings, extra


# ---------------------------------------------------------------- layout.html
from html.parser import HTMLParser

ALLOWED_TAGS = {"section", "div", "span", "button", "p", "label", "strong", "em", "small", "br", "img"}
ALLOWED_ATTRS = {"id", "class", "title", "lang", "dir", "role", "aria-label", "aria-hidden", "data-layer", "data-action",
                 "data-unlim-trackpad", "type", "src", "alt", "width", "height"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
CLOSES_P = {"address", "article", "aside", "blockquote", "details", "dialog", "div", "dl", "fieldset", "figcaption", "figure", "footer",
            "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "main", "menu", "nav", "ol", "p", "pre", "section",
            "table", "ul"}


class Node(object):
    __slots__ = ("kind", "tag", "attrs", "children", "parent", "text", "line", "dups")

    def __init__(self, kind, tag="", attrs=None, line=0):
        self.kind, self.tag, self.attrs, self.line = kind, tag, attrs or {}, line
        self.children, self.parent, self.text, self.dups = [], None, "", []

    def get(self, k, default=None):
        return self.attrs.get(k, default)

    def walk(self):
        for c in self.children:
            yield c
            for d in c.walk():
                yield d

    def text_content(self):
        if self.kind == "text":
            return self.text
        return "".join(c.text_content() for c in self.children if c.kind != "comment")


class Tree(HTMLParser):
    """A small tree builder that closes elements the way a browser does for the tags a pack may use."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]
        self.notes = []

    def _open(self, tag):
        return any(n.tag == tag for n in self.stack[1:])

    def _close_p(self):
        for i in range(len(self.stack) - 1, 0, -1):
            t = self.stack[i].tag
            if t == "button":
                return
            if t == "p":
                del self.stack[i:]
                return

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        if tag in CLOSES_P:
            self._close_p()
        if tag == "button" and self._open("button"):
            self.notes.append(("button", line))
            for i in range(len(self.stack) - 1, 0, -1):
                if self.stack[i].tag == "button":
                    del self.stack[i:]
                    break
        d = {}
        dups = []
        for k, v in attrs:
            if k in d:
                dups.append(k)
                continue
            d[k] = "" if v is None else v
        el = Node("el", tag, d, line)
        el.dups = dups
        el.parent = self.stack[-1]
        self.stack[-1].children.append(el)
        if tag not in VOID:
            self.stack.append(el)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.notes.append(("selfclose", self.getpos()[0], tag))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        parent = self.stack[-1]
        if parent.children and parent.children[-1].kind == "text":
            parent.children[-1].text += data
        else:
            t = Node("text", line=self.getpos()[0])
            t.text = data
            t.parent = parent
            parent.children.append(t)

    def handle_comment(self, data):
        c = Node("comment", line=self.getpos()[0])
        c.parent = self.stack[-1]
        self.stack[-1].children.append(c)


def parse_html(source):
    t = Tree()
    t.feed(source)
    t.close()
    return t.root, t.notes


def check_html(source, actions, pads, images, source_file, rep, where, piece=False):
    """layout.html (or an added piece). Returns the tree or None."""
    if js_len(source) > TEXT_LIMIT:
        rep.error(where, "長すぎます（262144字まで）。", "is too long (262144 characters at most).")
        return None
    root, notes = parse_html(source)
    for n in notes:
        if n[0] == "button":
            rep.error(where, "%d行目: <button>の中に<button>は入れられません（前のボタンが閉じられてしまいます）。" % n[1],
                      "line %d: a <button> cannot be inside a <button> (the browser closes the first one)." % n[1])
        elif n[0] == "selfclose":
            rep.warn(where, "%d行目: <%s/>はHTMLでは閉じたことになりません。<%s></%s>と書いてください。" % (n[1], n[2], n[2], n[2]),
                     "line %d: <%s/> does not close the element in HTML. Write <%s></%s>." % (n[1], n[2], n[2], n[2]))
    count = [0]
    ids = set()
    errors = [0]

    def err(node, ja, en):
        errors[0] += 1
        if errors[0] <= 40:
            rep.error(where, "%d行目: %s" % (node.line, ja), "line %d: %s" % (node.line, en))

    def visit(node, depth, owner):
        count[0] += 1
        if count[0] == HTML_NODES + 1:
            rep.error(where, "部品（字のかたまり・空白も数える）が多すぎます（%dまで）。字の間の空白や改行を減らすか、キーを減らしてください。" % HTML_NODES,
                      "too many nodes (text and blank space count too; %d at most). Remove blank lines between tags or use fewer keys." % HTML_NODES)
        if depth > HTML_DEPTH:
            err(node, "入れ子が深すぎます（32段まで）。", "nested too deeply (32 levels at most).")
            return
        if node.kind != "el":
            return
        tag = node.tag
        if tag not in ALLOWED_TAGS:
            hint = {"svg": say("（絵はPNGにして<img>で）", " (use a PNG with <img>)"),
                    "b": say("（<strong>を使う）", " (use <strong>)"), "i": say("（<em>を使う）", " (use <em>)"),
                    "script": say("（パックではJavaScriptは動きません）", " (scripts never run in a pack)"),
                    "style": say("（CSSはlayout.cssに）", " (put CSS in layout.css)"),
                    "a": say("（リンクは使えません）", " (links are not allowed)")}.get(tag, "")
            err(node, "<%s>は使えません%s。使えるのは%s。" % (tag, hint, " ".join(sorted(ALLOWED_TAGS))),
                "<%s> is not allowed%s. Allowed: %s." % (tag, hint, " ".join(sorted(ALLOWED_TAGS))))
            for c in node.children:
                visit(c, depth + 1, owner)
            return
        for k in node.dups:
            rep.warn(where, "%d行目: 属性%sが2回あります（後のほうは無視されます）。" % (node.line, k),
                     "line %d: the attribute %s is written twice (the second is ignored)." % (node.line, k))
        owns = "data-action" in node.attrs or "data-unlim-trackpad" in node.attrs
        if owns and owner:
            err(node, "キー（data-action）やトラックパッドの中に、別のキーは入れられません。", "a key (data-action) or trackpad cannot hold another key.")
        for k, v in node.attrs.items():
            if k not in ALLOWED_ATTRS:
                hint = ""
                if k == "style":
                    hint = say("（見た目はlayout.cssに書く）", " (put the look in layout.css)")
                elif k.startswith("on"):
                    hint = say("（パックではJavaScriptは動きません）", " (scripts never run in a pack)")
                elif k.startswith("data-"):
                    hint = say("（data-で使えるのはdata-action・data-layer・data-unlim-trackpadだけ）",
                               " (only data-action, data-layer and data-unlim-trackpad)")
                err(node, "属性%sは使えません%s。" % (k, hint), "the attribute %s is not allowed%s." % (k, hint))
                continue
            if len(v) > 1024:
                err(node, "属性%sの値が長すぎます（1024字まで）。" % k, "the value of %s is too long (1024 at most)." % k)
            if k == "id":
                if not full(NAME_RE, v) or v.startswith("unlim-"):
                    err(node, "id \"%s\"は英字で始まり英数字と _ - だけ（unlim-で始めない）。" % short(v),
                        "id \"%s\" must start with a letter and use letters, digits, _ and - (not unlim-)." % short(v))
                elif v in ids:
                    err(node, "id \"%s\"が2回あります。" % v, "id \"%s\" is used twice." % v)
                ids.add(v)
            elif k == "class":
                for c in v.split():
                    if not full(NAME_RE, c):
                        err(node, "class \"%s\"は英字で始まり英数字と _ - だけにしてください（: や / は不可）。" % short(c),
                            "class \"%s\" must start with a letter and use letters, digits, _ and - (no : or /)." % short(c))
            elif k == "data-layer":
                if not full(NAME_RE, v):
                    err(node, "data-layer \"%s\"は英字で始まる名前に。" % short(v), "data-layer \"%s\" must start with a letter." % short(v))
            elif k == "data-action":
                if v not in actions:
                    err(node, "data-action \"%s\"という動きがbindings.jsonにありません。" % short(v),
                        "data-action \"%s\" is not an action in bindings.json." % short(v))
            elif k == "data-unlim-trackpad":
                if v not in pads:
                    err(node, "data-unlim-trackpad \"%s\"というトラックパッドがbindings.jsonの\"surfaces\"にありません。" % short(v),
                        "data-unlim-trackpad \"%s\" is not in the \"surfaces\" of bindings.json." % short(v))
            elif k == "dir":
                if v not in ("ltr", "rtl", "auto"):
                    err(node, "dirはltr・rtl・autoのどれか。", "dir must be ltr, rtl or auto.")
            elif k == "aria-hidden":
                if v not in ("true", "false"):
                    err(node, "aria-hiddenはtrueかfalse。", "aria-hidden must be true or false.")
            elif k == "type":
                if tag != "button" or v != "button":
                    err(node, "typeは<button type=\"button\">だけに書けます。", "type is only allowed as <button type=\"button\">.")
            elif k in ("src", "alt", "width", "height") and tag != "img":
                err(node, "%sは<img>だけに書けます。" % k, "%s is only allowed on <img>." % k)
            elif k == "src":
                path, why = resolve_ref(v, source_file)
                if why:
                    err(node, "src \"%s\": %s。" % (short(v), why), "src \"%s\": %s." % (short(v), why))
                elif path not in images:
                    err(node, "src \"%s\"の絵がパックにありません（PNGかJPEGだけ。SVG・GIF・WebPは不可）。" % short(v),
                        "src \"%s\": no such picture in the pack (PNG or JPEG only; no SVG, GIF or WebP)." % short(v))
            elif k in ("width", "height"):
                if not re.fullmatch(r"[1-9][0-9]{0,3}", v) or int(v) > 4096:
                    err(node, "%sは1〜4096の数（pxは付けない）。" % k, "%s must be a number from 1 to 4096 (no px)." % k)
        if "data-action" in node.attrs and "data-unlim-trackpad" in node.attrs:
            err(node, "1つの部品にdata-actionとdata-unlim-trackpadの両方は書けません。", "one element cannot have both data-action and data-unlim-trackpad.")
        if tag == "img" and "src" not in node.attrs:
            err(node, "<img>にsrcがありません。", "<img> has no src.")
        for c in node.children:
            visit(c, depth + 1, owner or owns)

    for c in root.children:
        visit(c, 0, False)
    return root if errors[0] == 0 and count[0] <= HTML_NODES else None


def html_layers(root, rep, where):
    layers = []
    ok = True
    for n in root.walk():
        if n.kind == "el" and "data-layer" in n.attrs:
            layers.append(n.attrs["data-layer"])
            p = n.parent
            while p is not None:
                if p.kind == "el" and "data-layer" in p.attrs:
                    rep.error(where, "%d行目: data-layerの中に別のdata-layerは入れられません。" % n.line,
                              "line %d: a data-layer cannot be inside another data-layer." % n.line)
                    ok = False
                    break
                p = p.parent
    if len(layers) > 16:
        rep.error(where, "層（data-layer）は16個まで。", "16 layers (data-layer) at most.")
        ok = False
    dup = sorted(set(l for l in layers if layers.count(l) > 1))
    if dup:
        rep.error(where, "同じ層の名前が2回あります: %s（1つの層は1つのかたまりに）。" % ", ".join(dup),
                  "a layer name is used twice: %s (one element per layer)." % ", ".join(dup))
        ok = False
    return layers, ok


# ---------------------------------------------------------------- layout.css
CSS_AT = {"media", "supports", "container", "layer", "keyframes", "-webkit-keyframes"}
CSS_FUNCS = set(("var calc min max clamp env rgb rgba hsl hsla hwb lab lch oklab oklch color color-mix "
                 "linear-gradient radial-gradient conic-gradient repeating-linear-gradient repeating-radial-gradient repeating-conic-gradient "
                 "translate translatex translatey translatez translate3d scale scalex scaley scalez scale3d rotate rotatex rotatey rotatez rotate3d "
                 "skew skewx skewy matrix matrix3d perspective cubic-bezier steps linear repeat minmax fit-content blur brightness contrast "
                 "drop-shadow grayscale hue-rotate invert opacity saturate sepia").split())
# the pseudo-classes with ( ) that Unlim reads; any other one (::part(), :state() ...) is refused
CSS_PSEUDO_FUNCS = set(("not is where has nth-child nth-last-child nth-of-type nth-last-of-type dir lang slotted host host-context "
                        "matches -webkit-any -moz-any").split())


class CssError(Exception):
    def __init__(self, line, ja, en):
        Exception.__init__(self, en)
        self.line, self.ja, self.en = line, ja, en


def _unescape_ident(s):
    return re.sub(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", lambda m: chr(int(m.group(1), 16)) if m.group(1) and 0 < int(m.group(1), 16) <= 0x10FFFF
                  else (m.group(2) or "\ufffd"), s)


_IDENT_START = re.compile(r"--|-?(?:[a-zA-Z_\u0080-\U0010ffff]|\\[^\n])")
_IDENT_BODY = re.compile(r"(?:[a-zA-Z0-9_\-\u0080-\U0010ffff]|\\[0-9a-fA-F]{1,6}\s?|\\[^\n0-9a-fA-F])*")
_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")


def css_tokens(src, notes=None):
    """(type, value, line) tokens. type: ws str url func at ident hash num delim ( ) { } [ ] ; : ,"""
    out = []
    i, n, line = 0, len(src), 1
    while i < n:
        c = src[i]
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                if notes is not None:
                    notes.append((line, "最後の /* が閉じていません", "the last /* comment is not closed"))
                break
            line += src.count("\n", i, j)
            i = j + 2
            continue
        if c in " \t\r\n\f":
            j = i
            while j < n and src[j] in " \t\r\n\f":
                j += 1
            line += src.count("\n", i, j)
            out.append(("ws", " ", line))
            i = j
            continue
        if src.startswith("<!--", i):
            i += 4
            continue
        if src.startswith("-->", i):
            i += 3
            continue
        if c in "\"'":
            j = i + 1
            buf = []
            while True:
                if j >= n:
                    raise CssError(line, "字の囲み（\" や '）が閉じていません", "a quoted string is not closed")
                d = src[j]
                if d == c:
                    j += 1
                    break
                if d == "\n":
                    raise CssError(line, "字の囲み（\" や '）の途中で改行しています", "a quoted string has a line break")
                if d == "\\" and j + 1 < n:
                    if src[j + 1] == "\n":
                        line += 1
                        j += 2
                        continue
                    m = re.match(r"\\([0-9a-fA-F]{1,6})\s?", src[j:j + 8])
                    if m:
                        v = int(m.group(1), 16)
                        buf.append(chr(v) if 0 < v <= 0x10FFFF and not 0xD800 <= v <= 0xDFFF else "\ufffd")
                        j += len(m.group(0))
                        continue
                    buf.append(src[j + 1])
                    j += 2
                    continue
                buf.append(d)
                j += 1
            out.append(("str", "".join(buf), line))
            i = j
            continue
        m = _IDENT_START.match(src, i)
        if m and not (c == "-" and i + 1 < n and (src[i + 1].isdigit() or src[i + 1] == ".")):
            j = _IDENT_BODY.match(src, m.end()).end()
            name = _unescape_ident(src[i:j])
            if j < n and src[j] == "(":
                if name.lower() == "url":
                    k = j + 1
                    while k < n and src[k] in " \t\r\n\f":
                        k += 1
                    if k < n and src[k] in "\"'":
                        out.append(("func", "url", line))
                        i = j + 1
                        continue
                    end = src.find(")", k)
                    if end < 0:
                        raise CssError(line, "url(の閉じ ) がありません", "url( is not closed")
                    val = src[k:end].rstrip(" \t\r\n\f")
                    if re.search(r"[\"'(\s\x00-\x08\x0b\x0e-\x1f\x7f]", val):
                        raise CssError(line, "url( ) の中身が読めません（\" \" で囲んでください）", "the url( ) cannot be read (put it in quotes)")
                    out.append(("url", _unescape_ident(val), line))
                    i = end + 1
                    continue
                out.append(("func", name, line))
                i = j + 1
                continue
            out.append(("ident", name, line))
            i = j
            continue
        if c == "@":
            m = _IDENT_START.match(src, i + 1)
            if m:
                j = _IDENT_BODY.match(src, m.end()).end()
                out.append(("at", _unescape_ident(src[i + 1:j]), line))
                i = j
                continue
        if c == "#":
            j = _IDENT_BODY.match(src, i + 1).end()
            if j > i + 1:
                out.append(("hash", src[i + 1:j], line))
                i = j
                continue
        m = _NUMBER.match(src, i)
        if m:
            j = m.end()
            if j < n and src[j] == "%":
                j += 1
            else:
                mu = _IDENT_START.match(src, j)
                if mu and not (src[j] == "-" and j + 1 < n and src[j + 1].isdigit()):
                    j = _IDENT_BODY.match(src, mu.end()).end()
            out.append(("num", src[i:j], line))
            i = j
            continue
        if c in "(){}[];:,":
            out.append((c, c, line))
        else:
            out.append(("delim", c, line))
        i += 1
    return out


def check_css(source, images, source_file, rep, where):
    """layout.css (or the css of unlim2.json). True when it passes."""
    if js_len(source) > TEXT_LIMIT:
        rep.error(where, "長すぎます（262144字まで）。", "is too long (262144 characters at most).")
        return False
    notes = []
    try:
        toks = css_tokens(source, notes)
    except CssError as e:
        rep.error(where, "%d行目: %s。" % (e.line, e.ja), "line %d: %s." % (e.line, e.en))
        return False
    errs = []

    def err(line, ja, en):
        errs.append(1)
        if len(errs) <= 40:
            rep.error(where, "%d行目: %s。" % (line, ja), "line %d: %s." % (line, en))

    def warn(line, ja, en):
        rep.warn(where, "%d行目: %s。" % (line, ja), "line %d: %s." % (line, en))

    for line, ja, en in notes:
        warn(line, ja, en)
    last_line = toks[-1][2] if toks else 1
    EOF = ("eof", "", last_line)
    pos = [0]
    N = len(toks)

    def peek(k=0):
        return toks[pos[0] + k] if pos[0] + k < N else EOF

    def skip_ws():
        while pos[0] < N and toks[pos[0]][0] == "ws":
            pos[0] += 1

    def check_url(val, line):
        path, why = resolve_ref(val, source_file)
        if why:
            err(line, "url(\"%s\"): %s" % (short(val), why), "url(\"%s\"): %s" % (short(val), why))
        elif path not in images:
            err(line, "url(\"%s\")の絵がパックにありません（PNGかJPEGだけ。フォント・SVG・音はurl()で使えません）" % short(val),
                "url(\"%s\"): no such picture in the pack (PNG or JPEG only; fonts, SVG and sounds cannot be used in url())" % short(val))

    def take(stops):
        """Tokens until a stop at the top level (brackets inside are kept). Returns (tokens, stop token)."""
        depth, got = [], []
        while pos[0] < N:
            t = toks[pos[0]]
            typ = t[0]
            if not depth and typ in stops:
                return got, t
            if typ in ("(", "func"):
                depth.append(")")
            elif typ == "[":
                depth.append("]")
            elif typ == "{":
                if not depth:
                    return got, t
                depth.append("}")
            elif typ in (")", "]", "}"):
                if not depth:
                    if typ == "}":
                        return got, t
                    err(t[2], "余分な%sがあります" % typ, "an extra %s" % typ)
                    pos[0] += 1
                    continue
                if depth[-1] != typ:
                    err(t[2], "括弧の組が合っていません", "the brackets do not match")
                    return got, ("eof", "", t[2])
                depth.pop()
            got.append(t)
            pos[0] += 1
        if depth:
            err(last_line, "括弧が閉じていません", "a bracket is not closed")
        return got, EOF

    def skip_block():
        """After a {: up to and with its }."""
        depth = 1
        while pos[0] < N and depth:
            typ = toks[pos[0]][0]
            if typ == "{":
                depth += 1
            elif typ == "}":
                depth -= 1
            pos[0] += 1

    def check_value(prop, value, line):
        real = [v for v in value if v[0] != "ws"]
        if not real:
            if not prop.startswith("--"):
                warn(line, "\"%s\"の値が空です" % short(prop), "\"%s\" has no value" % short(prop))
            return
        for i, v in enumerate(real):
            typ, val, vline = v
            if typ == "func":
                low = val.lower()
                if low == "url":
                    nxt = real[i + 1] if i + 1 < len(real) else None
                    if nxt and nxt[0] == "str":
                        check_url(nxt[1], nxt[2])
                elif low not in CSS_FUNCS:
                    hint = ""
                    if low in ("inset", "circle", "ellipse", "polygon", "path", "rect", "xywh"):
                        hint = say("（clip-pathの形は使えません。border-radiusなどで）", " (clip-path shapes are not allowed; use border-radius and the like)")
                    elif low in ("attr", "counter", "counters"):
                        hint = say("（字はlayout.htmlに書く）", " (write the text in layout.html)")
                    elif low in ("image-set", "-webkit-image-set", "cross-fade", "element"):
                        hint = say("（絵はurl(\"絵.png\")だけ）", " (pictures only as url(\"picture.png\"))")
                    elif low.startswith("-webkit-") or low.startswith("-moz-"):
                        hint = say("（- の付かない名前を使う）", " (use the name without the prefix)")
                    err(vline, "CSSの関数%s()は使えません%s" % (val, hint), "the CSS function %s() is not allowed%s" % (val, hint))
            elif typ == "url":
                check_url(val, vline)
            elif typ == "delim":
                if val == "!":
                    rest = real[i + 1:]
                    if not rest or rest[0][0] != "ident" or len(rest) > 1:
                        err(vline, "! の後はimportantだけです", "! must be followed by important and nothing else")
                elif val not in "/,+-*":
                    err(vline, "値の中に\"%s\"は書けません" % val, "\"%s\" cannot be in a value" % val)
            elif typ in ("{", "}", "at"):
                err(vline, "値の中に%sは書けません" % val, "%s cannot be in a value" % val)

    def declarations():
        """Inside a rule's { }: property: value; ..."""
        after_semicolon = True
        while True:
            start = pos[0]
            skip_ws()
            t = peek()
            if t[0] == "}":
                pos[0] += 1
                return
            if t[0] == "eof":
                warn(t[2], "最後の { に閉じ } がありません", "the last { is not closed")
                return
            if t[0] == ";":
                if after_semicolon:
                    err(t[2], "; が続いています（;; や { の直後の ; は書けません）", "an empty declaration (;; or a ; right after {)")
                pos[0] += 1
                after_semicolon = True
                continue
            after_semicolon = False
            if t[0] == "at":
                err(t[2], "{ } の中に@%sは書けません" % t[1], "@%s cannot be inside a rule" % t[1])
                got, stop = take({";", "}"})
                if stop[0] == "{":
                    pos[0] += 1
                    skip_block()
                continue
            if t[0] != "ident":
                got, stop = take({";", "}"})
                if stop[0] == "{":
                    err(t[2], "入れ子のCSS（{ } の中の { }）は使えません。外に書いてください", "nested CSS rules ({ } inside { }) are not allowed; write them outside")
                    pos[0] += 1
                    skip_block()
                else:
                    err(t[2], "ここに書けない物があります（\"名前: 値;\" の形に）", "unexpected text here (write \"property: value;\")")
                if pos[0] == start:
                    pos[0] += 1
                continue
            prop = t[1]
            pos[0] += 1
            skip_ws()
            if peek()[0] != ":":
                got, stop = take({";", "}"})
                if stop[0] == "{":
                    err(t[2], "入れ子のCSS（{ } の中の { }）は使えません。外に書いてください", "nested CSS rules ({ } inside { }) are not allowed; write them outside")
                    pos[0] += 1
                    skip_block()
                else:
                    err(t[2], "\"%s\"の後に : がありません" % short(prop), "\"%s\" is not followed by :" % short(prop))
                continue
            pos[0] += 1
            value, stop = take({";", "}"})
            if stop[0] == "{":
                err(stop[2], "値の中に { は書けません（入れ子のCSSは使えません）", "a { cannot be in a value (nested CSS is not allowed)")
                pos[0] += 1
                skip_block()
                continue
            if prop.lower() in ("behavior", "-moz-binding"):
                err(t[2], "%sは使えません" % prop, "%s is not allowed" % prop)
            check_value(prop, value, t[2])
            if pos[0] == start:
                pos[0] += 1

    def selector_ok(prelude, line):
        groups, cur, depth = [], [], 0
        for t in prelude:
            if t[0] in ("(", "func", "["):
                depth += 1
            elif t[0] in (")", "]"):
                depth -= 1
            if t[0] == "," and depth == 0:
                groups.append(cur)
                cur = []
            else:
                cur.append(t)
        groups.append(cur)
        for g in groups:
            real = [t for t in g if t[0] != "ws"]
            if not real:
                err(line, "セレクター（どの部品か）が空です（, の前後を見てください）", "an empty selector (look around the commas)")
                return
            i = 0
            while i < len(g):
                t = g[i]
                typ = t[0]
                if typ == "delim":
                    if t[1] == ".":
                        if i + 1 >= len(g) or g[i + 1][0] != "ident":
                            err(t[2], "\".\" の後にclassの名前（英字で始まる）が要ります", "a \".\" must be followed by a class name that starts with a letter")
                            return
                    elif t[1] not in "*>+~&|":
                        err(t[2], "セレクターの中に\"%s\"は書けません" % t[1], "\"%s\" cannot be in a selector" % t[1])
                        return
                elif typ == ":":
                    j = i + 1
                    if j < len(g) and g[j][0] == ":":
                        j += 1
                    if j >= len(g) or g[j][0] not in ("ident", "func"):
                        err(t[2], "\":\" の後に名前が要ります", "a \":\" must be followed by a name")
                        return
                    if g[j][0] == "func" and g[j][1].lower() not in CSS_PSEUDO_FUNCS:
                        err(g[j][2], ":%s()は使えません（使えるのは:not() :is() :where() :has() :nth-child()など）" % g[j][1],
                            ":%s() is not allowed (allowed: :not() :is() :where() :has() :nth-child() ...)" % g[j][1])
                        return
                    if g[j][0] == "func":
                        depth = 1
                        k = j + 1
                        while k < len(g) and depth:
                            if g[k][0] in ("(", "func"):
                                depth += 1
                            elif g[k][0] == ")":
                                depth -= 1
                            k += 1
                        i = k
                        continue
                    i = j + 1
                    continue
                elif typ == "[":
                    k = i + 1
                    inner = []
                    while k < len(g) and g[k][0] != "]":
                        if g[k][0] != "ws":
                            inner.append(g[k])
                        k += 1
                    if k >= len(g):
                        err(t[2], "[ の閉じ ] がありません", "a [ is not closed")
                        return
                    ok = bool(inner) and inner[0][0] == "ident"
                    rest = inner[1:]
                    if ok and rest:
                        if rest[0][0] == "delim" and rest[0][1] in "~|^$*" and len(rest) > 1 and rest[1] == ("delim", "=", rest[1][2]):
                            rest = rest[2:]
                        elif rest[0][0] == "delim" and rest[0][1] == "=":
                            rest = rest[1:]
                        else:
                            ok = False
                        if ok:
                            ok = bool(rest) and rest[0][0] in ("ident", "str", "num") and (len(rest) == 1 or (len(rest) == 2 and rest[1][0] == "ident"
                                                                                                         and rest[1][1].lower() in ("i", "s")))
                    if not ok:
                        err(t[2], "[ ] の中の書き方がおかしいです（例: [data-active]や[data-unlim-host=\"darwin\"]）",
                            "the [ ] is not written right (e.g. [data-active] or [data-unlim-host=\"darwin\"])")
                        return
                    i = k + 1
                    continue
                elif typ in ("func", "(", ")", "str", "url", "num", ";", "at"):
                    err(t[2], "セレクターの書き方がおかしいです", "the selector is not written right")
                    return
                i += 1

    def check_prelude(name, prelude):
        """@media, @container, @supports: the forms that Unlim reads."""
        real = [t for t in prelude if t[0] != "ws"]
        low = name.lower()
        for i, t in enumerate(real):
            if t[0] == ":" and i + 1 < len(real) and real[i + 1][0] == ")":
                err(t[2], "@%sの ( ) の中の値が空です" % name, "a value is missing inside the ( ) of @%s" % name)
                return
        if low == "supports":
            depth = 0
            for i, t in enumerate(real):
                if t[0] in ("(", "func"):
                    if t[0] == "(" and depth == 0 and not (i + 2 < len(real) and real[i + 1][0] == "ident" and real[i + 2][0] == ":"):
                        err(t[2], "@supportsはかんたんな形だけです（(名前: 値) をand・or・notでつなぐ。( ) の入れ子は不可）",
                            "@supports takes the simple form only ((property: value) joined with and, or, not; no nested ( ))")
                        return
                    depth += 1
                elif t[0] == ")":
                    depth -= 1
        if low == "container":
            for i, t in enumerate(real):
                if t[0] == "func" and t[1].lower() == "style":
                    depth, k, colon = 1, i + 1, False
                    while k < len(real) and depth:
                        if real[k][0] in ("(", "func"):
                            depth += 1
                        elif real[k][0] == ")":
                            depth -= 1
                        elif real[k][0] == ":" and depth == 1:
                            colon = True
                        k += 1
                    if not colon:
                        err(t[2], "@containerのstyle( ) には \"名前: 値\" を書いてください", "style( ) in @container needs \"property: value\"")
                        return

    def rules(nested, keyframes=False):
        while True:
            start = pos[0]
            skip_ws()
            t = peek()
            if t[0] == "eof":
                if nested:
                    warn(t[2], "最後の { に閉じ } がありません", "the last { is not closed")
                return
            if t[0] == "}":
                if nested:
                    pos[0] += 1
                    return
                err(t[2], "余分な } があります", "an extra }")
                pos[0] += 1
                continue
            if t[0] == "at" and not keyframes:
                name = t[1].lower()
                pos[0] += 1
                prelude, stop = take({";", "}"})
                if name not in CSS_AT:
                    hint = ""
                    if name == "import":
                        hint = say("（ほかのファイルは読めません。layout.cssに全部書く）", " (no other files; write everything in layout.css)")
                    elif name == "font-face":
                        hint = say("（フォントは入れられません。端末の字を使う）", " (fonts cannot be added; use the device fonts)")
                    elif name == "charset":
                        hint = say("（要りません。消してください）", " (not needed; remove it)")
                    err(t[2], "@%sは使えません%s。使えるのは@media @supports @container @layer @keyframes" % (t[1], hint),
                        "@%s is not allowed%s. Allowed: @media @supports @container @layer @keyframes" % (t[1], hint))
                elif name in ("media", "container", "supports"):
                    check_prelude(t[1], prelude)
                if stop[0] == ";":
                    pos[0] += 1
                    if name != "layer" and name in CSS_AT:
                        err(t[2], "@%sの後に { } がありません" % t[1], "@%s needs a { } block" % t[1])
                    continue
                if stop[0] == "{":
                    pos[0] += 1
                    if name in ("keyframes", "-webkit-keyframes"):
                        rules(True, keyframes=True)
                    elif name in CSS_AT:
                        rules(True)
                    else:
                        skip_block()
                    continue
                if stop[0] == "eof":
                    err(t[2], "@%sの後に { } がありません" % t[1], "@%s needs a { } block" % t[1])
                continue
            prelude, stop = take({";", "}"})
            if stop[0] != "{":
                err(t[2], "セレクターの後に { } がありません", "a selector is not followed by { }")
                if stop[0] == ";":
                    pos[0] += 1
                if pos[0] == start:
                    pos[0] += 1
                continue
            if keyframes:
                for p in prelude:
                    if not (p[0] in ("ws", "ident", ",") or (p[0] == "num" and p[1].endswith("%"))):
                        err(p[2], "@keyframesの中はfrom・to・数% だけ", "only from, to and percentages in @keyframes")
                        break
            else:
                selector_ok(prelude, t[2])
            pos[0] += 1
            declarations()

    rules(False)
    return not errs


# ---------------------------------------------------------------- pictures
def png_info(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None, say("PNGの印がありません（中身がPNGではない）", "no PNG signature (the content is not a PNG)")
    pos, idat, w, h, ihdr, end = 8, [], 0, 0, None, False
    while pos + 8 <= len(data):
        length, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        crc = data[pos + 8 + length:pos + 12 + length]
        if len(body) != length or len(crc) != 4:
            return None, say("PNGが途中で切れています", "the PNG is cut short")
        if struct.unpack(">I", crc)[0] != zlib.crc32(typ + body) & 0xffffffff:
            return None, say("PNGが壊れています（CRCが合わない）", "the PNG is damaged (CRC)")
        if typ == b"IHDR":
            if length != 13:
                return None, say("PNGの見出しが壊れています", "the PNG header is damaged")
            w, h, depth, color, comp, filt, inter = struct.unpack(">IIBBBBB", body)
            ihdr = (depth, color, inter)
            if color not in (0, 2, 3, 4, 6) or depth not in (1, 2, 4, 8, 16) or comp or filt or inter > 1:
                return None, say("PNGの形が読めません", "unsupported PNG header")
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            end = True
            break
        pos += 12 + length
    if not ihdr or not idat or not end:
        return None, say("PNGが途中で切れているか、絵の中身がありません", "the PNG is cut short or has no picture data")
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error:
        return None, say("PNGの中身が壊れています", "the PNG picture data is damaged")
    depth, color, inter = ihdr
    if not inter and w and h:
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
        need = h * (1 + (w * channels * depth + 7) // 8)
        if len(raw) < need:
            return None, say("PNGの中身が足りません", "the PNG picture data is too short")
    return (w, h), None


def jpeg_info(data):
    if not data.startswith(b"\xff\xd8"):
        return None, say("JPEGの印がありません（中身がJPEGではない）", "no JPEG signature (the content is not a JPEG)")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            return None, say("JPEGが壊れています", "the JPEG is damaged")
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            if pos + 9 > len(data):
                break
            prec, h, w = struct.unpack(">BHH", data[pos + 4:pos + 9])
            if prec != 8:
                return None, say("12ビットのJPEGは読めません", "12-bit JPEG cannot be read")
            return (w, h), None
        if 0xC3 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return None, say("このJPEGの形（可逆・算術符号）は読めません。普通のJPEGかPNGに", "this JPEG kind (lossless or arithmetic) cannot be read; use a plain JPEG or a PNG")
        pos += 2 + length
    return None, say("JPEGの大きさが読めません", "the JPEG size cannot be read")


def check_images(files, rep):
    names = sorted(n for n in files if ext(n) in IMAGE_EXT)
    if len(names) > IMAGE_COUNT:
        rep.error("", "絵が多すぎます（%dまで）。" % IMAGE_COUNT, "too many pictures (%d at most)." % IMAGE_COUNT)
    pixels = 0
    good = set()
    for n in names:
        data = files[n]
        size, why = (png_info(data) if ext(n) == ".png" else jpeg_info(data))
        if why:
            rep.error(n, why + say("。", "."), why + ".")
            continue
        w, h = size
        if w <= 0 or h <= 0 or w > IMAGE_SIDE or h > IMAGE_SIDE or w * h > IMAGE_PIXELS:
            rep.error(n, "絵が大きすぎます（%d×%d。1辺4096まで・約419万画素まで）。" % (w, h),
                      "the picture is too big (%d x %d; 4096 per side and about 4.19 million pixels at most)." % (w, h))
            continue
        pixels += w * h
        good.add(n)
    if pixels > IMAGE_PIXELS_ALL:
        rep.error("", "絵の画素の合計が多すぎます（約839万画素まで）。絵を小さくしてください。",
                  "the pictures have too many pixels in all (about 8.39 million at most). Make them smaller.")
    return set(names)


# ---------------------------------------------------------------- sounds
def wav_problem(data):
    """None, or why Unlim cannot play this WAV. Also returns the decoded memory in bytes."""
    if len(data) < 44 or len(data) > WAV_FILE:
        return say("WAVの大きさがおかしい（1 MBまで）", "the WAV size is wrong (1 MB at most)"), 0
    if data[0:4] != b"RIFF" or data[8:12] != b"WAVE" or struct.unpack("<I", data[4:8])[0] != len(data) - 8:
        return say("WAVの見出し（RIFF）が壊れているか、大きさが合いません", "the RIFF header is damaged or its size does not match"), 0
    fmt, dat, off, chunks = None, None, 12, 0
    while off < len(data):
        chunks += 1
        if chunks > 128 or off + 8 > len(data):
            return say("WAVのかたまりが壊れています", "the WAV chunks are damaged"), 0
        cid = data[off:off + 4]
        size = struct.unpack("<I", data[off + 4:off + 8])[0]
        start, end = off + 8, off + 8 + size
        if end > len(data) or end + (size & 1) > len(data):
            return say("WAVが途中で切れています", "the WAV is cut short"), 0
        if cid == b"fmt ":
            if fmt or size != 16:
                return say("WAVの形の見出し（fmt）が16バイトではありません（普通の16ビットPCMで保存してください）",
                           "the fmt chunk is not 16 bytes (save as plain 16-bit PCM)"), 0
            fmt = struct.unpack("<HHIIHH", data[start:start + 16])
        elif cid == b"data":
            if dat:
                return say("WAVに音のかたまりが2つあります", "two data chunks"), 0
            dat = (start, size)
        off = end + (size & 1)
    if not fmt or not dat or not dat[1]:
        return say("WAVに音がありません", "the WAV has no samples"), 0
    form, ch, rate, brate, align, bits = fmt
    if not ((form == 1 and bits == 16) or (form == 3 and bits == 32)) or ch < 1 or ch > 2 or rate < 8000 or rate > 96000:
        return say("WAVは16ビットPCM（か32ビットfloat）・1〜2チャンネル・8000〜96000 Hzにしてください",
                   "use 16-bit PCM (or 32-bit float), 1 or 2 channels, 8000 to 96000 Hz"), 0
    width = bits // 8
    if align != width * ch or brate != rate * align or dat[1] % align:
        return say("WAVの数が合いません（壊れています）", "the WAV numbers do not match (damaged)"), 0
    frames = dat[1] // align
    if frames > rate * 2 or frames > 192000:
        return say("音が長すぎます（2秒まで）", "the sound is too long (2 seconds at most)"), 0
    if form == 3:
        for (v,) in struct.iter_unpack("<f", data[dat[0]:dat[0] + dat[1]]):
            if v != v or abs(v) > 1:
                return say("floatの音に、はみ出した値があります", "the float samples go out of range"), 0
    return None, frames * ch * 4


# ---------------------------------------------------------------- risks
# What Unlim's own import screen shows in red, with its tables and its rules, so that check can say it first (rules.md, section 8).
# The import screen does not know the other device yet: each combination is asked of a Mac ("darwin") and of the others ("windows").
# MetaLeft is the primary key (Cmd on a Mac, Ctrl elsewhere); OSLeft is Cmd on a Mac and the OS key (Win, Super) elsewhere.
# RISKY: sent only on the second press, and red (quit, close, log out, lock ...). A row asks for every family it names to be down; more may be.
RISKY = [("cmd", "KeyQ"), ("cmd", "KeyW"), ("cmd shift", "KeyQ"), ("cmd ctrl", "KeyQ"), ("cmd alt", "Escape"), ("ctrl", "KeyQ"),
         ("ctrl", "KeyW"), ("alt", "F4"), ("os", "KeyL"), ("ctrl alt", "KeyL"), ("ctrl alt", "Delete"), ("ctrl alt", "Backspace"),
         ("ctrl alt", "F*")]
# LAUNCH: a launcher or a run box, red in a macro or in steps of two steps or more: ("m" a Mac or "w" Windows and Linux, the families, the key).
# On Windows and Linux the OS key on its own is one as well. One such combination alone on a key is not red.
LAUNCH = [("m", "cmd", "Space"), ("w", "os", "KeyR"), ("w", "os", "KeyX"), ("w", "alt", "F2"), ("w", "ctrl alt", "KeyT"),
          ("m", "alt", "Space"), ("w", "os", "KeyS"), ("w", "ctrl", "Escape"), ("w", "ctrl shift", "Escape"), ("w", "alt", "Space")]
SHELL_MARKS = re.compile(r"[|;`]|&&|\$\(")
SHELL_WORDS = re.compile(r"\b(?:curl|wget|iwr|iex|irm|invoke-webrequest|invoke-expression|powershell|pwsh|cmd|bash|zsh|sh|nc|ncat|python3?|"
                         r"perl|ruby|osascript|mshta|rundll32|regsvr32|certutil|bitsadmin|wscript|cscript|sudo|chmod|eval)\b", re.I | re.A)
ENTER_KEYS = ("Enter", "NumpadEnter")
TYPING_KEY = re.compile(r"Key[A-Z]|Digit[0-9]|Space|Minus|Equal|Bracket(?:Left|Right)|Backslash|Semicolon|Quote|Backquote|Comma|Period|Slash")
WAIT_RED_MS = 10000
ASK_ACTS = ("act:clip", "act:voice", "act:hmic", "act:xfer", "act:vd")
HIDDEN_CATEGORIES = ("Cc", "Cf", "Zl", "Zp", "Zs", "Co", "Cn", "Cs")
JS_SPACE = re.compile("[\t\n\x0b\x0c\r    -     　﻿]+")   # \s of a browser


def mod_family(code, host):
    if re.fullmatch(r"Control(Left|Right)", code):
        return "ctrl"
    if re.fullmatch(r"Alt(Left|Right)", code):
        return "alt"
    if re.fullmatch(r"Shift(Left|Right)", code):
        return "shift"
    if re.fullmatch(r"Meta(Left|Right)", code):
        return "cmd" if host == "darwin" else "ctrl"
    if re.fullmatch(r"OS(Left|Right)", code):
        return "cmd" if host == "darwin" else "os"
    return ""


def combo_hits(names, table):
    """The keys that one press puts down together are a combination of RISKY (on a Mac or on the others)."""
    names = [n for n in names if isinstance(n, str)] if isinstance(names, list) and len(names) >= 2 else []
    for host in ("darwin", "windows") if names else ():
        fams, keys = set(), []
        for nm in names:
            f = mod_family(nm, host)
            if f:
                fams.add(f)
            else:
                keys.append(nm)
        for need, code in table:
            parts = need.split()
            if (host == "darwin") != ("cmd" in parts):
                continue
            if all(p in fams for p in parts) and any(k == code or (code == "F*" and re.fullmatch(r"F[0-9]+", k)) for k in keys):
                return True
    return False


def combo_launch(names):
    """The keys that go down together (a chord, a step) open a launcher or a run box (on a Mac or on the others)."""
    names = [n for n in names if isinstance(n, str)] if isinstance(names, list) else []
    for host in ("darwin", "windows") if names else ():
        fams, keys = set(), []
        for nm in names:
            f = mod_family(nm, host)
            if f:
                fams.add(f)
            else:
                keys.append(nm)
        where = "m" if host == "darwin" else "w"
        if where == "w" and len(names) == 1 and not keys and "os" in fams:
            return True
        if any(w == where and all(p in fams for p in need.split()) and code in keys for w, need, code in LAUNCH):
            return True
    return False


def action_chords(a):
    if not a:
        return []
    k = a["kind"]
    if k == "tap":
        return [a["steps"][0]["keys"]]
    if k in ("hold", "layer"):
        return [a["keys"]] if a.get("keys") else []
    if k == "steps":
        return a["stepNames"]
    if k == "run":
        return [s["keys"] for s in a["steps"] if s["type"] == "chord"]
    if k == "tapHold":
        return action_chords(a["tap"]) + action_chords(a["hold"])
    return []


def action_risky(a):
    return any(combo_hits(c, RISKY) for c in action_chords(a))


def uses_macros(a):
    return bool(a) and (a["kind"] in ("run", "steps") and not (a["kind"] == "steps" and a.get("held") is None)
                        or (a["kind"] == "tapHold" and (uses_macros(a["tap"]) or uses_macros(a["hold"]))))


def char_hidden(ch):
    """A character that cannot be seen: a control, a format character (a zero-width space, a direction mark), a line or paragraph
    separator, a space that is not the plain one (the ideographic space, a no-break space), a private or unassigned code.
    (The categories are those of this Python's Unicode: an older Python may call a new emoji unassigned, which is only stricter.)"""
    return ch != " " and unicodedata.category(ch) in HIDDEN_CATEGORIES


def text_has_hidden(text):
    """Not Enter and Tab (they are shown as such); U+200D between two characters (in an emoji) is not hidden."""
    cps = list(text)
    for i, ch in enumerate(cps):
        if ch in "\n\t" or not char_hidden(ch):
            continue
        if ch == "‍" and 0 < i < len(cps) - 1 and not char_hidden(cps[i - 1]) and not char_hidden(cps[i + 1]) \
                and cps[i - 1] != " " and cps[i + 1] != " ":
            continue
        return True
    return False


# Grapheme clusters (UAX #29) for one key's short text: marks (GB9, GB9a), Prepend (GB9b), Hangul (GB6-GB8), emoji joined with U+200D (GB11),
# flags (GB12, GB13). Not the Indic conjuncts of Unicode 15.1 (GB9c): there this counts two where Unlim counts one, which only makes check
# stricter (it says that the key is asked about). The tables are those of Unicode 18.
_GCB_SPACING_BREAK = ((0x102B, 0x102C), (0x1038, 0x1038), (0x1062, 0x1064), (0x1067, 0x106D), (0x1083, 0x1083), (0x1087, 0x108C),
                      (0x108F, 0x108F), (0x109A, 0x109C), (0x1A61, 0x1A61), (0x1A63, 0x1A64), (0xAA7B, 0xAA7B), (0xAA7D, 0xAA7D),
                      (0x11720, 0x11721))
_GCB_PREPEND = ((0x0D4E, 0x0D4E), (0x111C2, 0x111C3), (0x113D1, 0x113D1), (0x1193F, 0x1193F), (0x11941, 0x11941), (0x11A84, 0x11A89),
                (0x11D46, 0x11D46), (0x11F02, 0x11F02))
_EXT_PICT = ((0xA9, 0xA9), (0xAE, 0xAE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122), (0x2139, 0x2139), (0x2194, 0x2199),
             (0x21A9, 0x21AA), (0x231A, 0x231B), (0x2328, 0x2328), (0x23CF, 0x23CF), (0x23E9, 0x23F3), (0x23F8, 0x23FA), (0x24C2, 0x24C2),
             (0x25AA, 0x25AB), (0x25B6, 0x25B6), (0x25C0, 0x25C0), (0x25FB, 0x25FE), (0x2600, 0x2604), (0x260E, 0x260E), (0x2611, 0x2611),
             (0x2614, 0x2615), (0x2618, 0x2618), (0x261D, 0x261D), (0x2620, 0x2620), (0x2622, 0x2623), (0x2626, 0x2626), (0x262A, 0x262A),
             (0x262E, 0x262F), (0x2638, 0x263A), (0x2640, 0x2640), (0x2642, 0x2642), (0x2648, 0x2653), (0x265F, 0x2660), (0x2663, 0x2663),
             (0x2665, 0x2666), (0x2668, 0x2668), (0x267B, 0x267B), (0x267E, 0x267F), (0x2692, 0x2697), (0x2699, 0x2699), (0x269B, 0x269C),
             (0x26A0, 0x26A1), (0x26A7, 0x26A7), (0x26AA, 0x26AB), (0x26B0, 0x26B1), (0x26BD, 0x26BE), (0x26C4, 0x26C5), (0x26C8, 0x26C8),
             (0x26CE, 0x26CF), (0x26D1, 0x26D1), (0x26D3, 0x26D4), (0x26E9, 0x26EA), (0x26F0, 0x26F5), (0x26F7, 0x26FA), (0x26FD, 0x26FD),
             (0x2702, 0x2702), (0x2705, 0x2705), (0x2708, 0x270D), (0x270F, 0x270F), (0x2712, 0x2712), (0x2714, 0x2714), (0x2716, 0x2716),
             (0x271D, 0x271D), (0x2721, 0x2721), (0x2728, 0x2728), (0x2733, 0x2734), (0x2744, 0x2744), (0x2747, 0x2747), (0x274C, 0x274C),
             (0x274E, 0x274E), (0x2753, 0x2755), (0x2757, 0x2757), (0x2763, 0x2764), (0x2795, 0x2797), (0x27A1, 0x27A1), (0x27B0, 0x27B0),
             (0x27BF, 0x27BF), (0x2934, 0x2935), (0x2B05, 0x2B07), (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x3030, 0x3030),
             (0x303D, 0x303D), (0x3297, 0x3297), (0x3299, 0x3299), (0x1F004, 0x1F004), (0x1F02C, 0x1F02F), (0x1F094, 0x1F09F),
             (0x1F0AF, 0x1F0B0), (0x1F0C0, 0x1F0C0), (0x1F0CF, 0x1F0D0), (0x1F0F6, 0x1F0FF), (0x1F170, 0x1F171), (0x1F17E, 0x1F17F),
             (0x1F18E, 0x1F18E), (0x1F191, 0x1F19A), (0x1F1AF, 0x1F1E5), (0x1F201, 0x1F20F), (0x1F21A, 0x1F21A), (0x1F22F, 0x1F22F),
             (0x1F232, 0x1F23A), (0x1F23C, 0x1F23F), (0x1F249, 0x1F25F), (0x1F266, 0x1F321), (0x1F324, 0x1F393), (0x1F396, 0x1F397),
             (0x1F399, 0x1F39B), (0x1F39E, 0x1F3F0), (0x1F3F3, 0x1F3F5), (0x1F3F7, 0x1F3FA), (0x1F400, 0x1F4FD), (0x1F4FF, 0x1F53D),
             (0x1F549, 0x1F54E), (0x1F550, 0x1F567), (0x1F56F, 0x1F570), (0x1F573, 0x1F57A), (0x1F587, 0x1F587), (0x1F58A, 0x1F58D),
             (0x1F590, 0x1F590), (0x1F595, 0x1F596), (0x1F5A4, 0x1F5A5), (0x1F5A8, 0x1F5A8), (0x1F5B1, 0x1F5B2), (0x1F5BC, 0x1F5BC),
             (0x1F5C2, 0x1F5C4), (0x1F5D1, 0x1F5D3), (0x1F5DC, 0x1F5DE), (0x1F5E1, 0x1F5E1), (0x1F5E3, 0x1F5E3), (0x1F5E8, 0x1F5E8),
             (0x1F5EF, 0x1F5EF), (0x1F5F3, 0x1F5F3), (0x1F5FA, 0x1F64F), (0x1F680, 0x1F6C5), (0x1F6CB, 0x1F6D2), (0x1F6D5, 0x1F6E5),
             (0x1F6E9, 0x1F6E9), (0x1F6EB, 0x1F6F0), (0x1F6F3, 0x1F6FF), (0x1F7DC, 0x1F7F0), (0x1F80C, 0x1F80F), (0x1F848, 0x1F84F),
             (0x1F85A, 0x1F85F), (0x1F888, 0x1F88F), (0x1F8AE, 0x1F8AF), (0x1F8BC, 0x1F8BF), (0x1F8C2, 0x1F8CF), (0x1F8D9, 0x1F8FF),
             (0x1F90C, 0x1F93A), (0x1F93C, 0x1F945), (0x1F947, 0x1F9FF), (0x1FA58, 0x1FA5F), (0x1FA6E, 0x1FAFF), (0x1FC00, 0x1FFFD))


def _within(cp, table):
    return any(a <= cp <= b for a, b in table)


def _gcb(ch):
    cp = ord(ch)
    if cp == 0x200D:
        return "ZWJ"
    if 0x1F1E6 <= cp <= 0x1F1FF:
        return "RI"
    if 0x1100 <= cp <= 0x115F or 0xA960 <= cp <= 0xA97C:
        return "L"
    if 0x1160 <= cp <= 0x11A7 or 0xD7B0 <= cp <= 0xD7C6:
        return "V"
    if 0x11A8 <= cp <= 0x11FF or 0xD7CB <= cp <= 0xD7FB:
        return "T"
    if 0xAC00 <= cp <= 0xD7A3:
        return "LV" if (cp - 0xAC00) % 28 == 0 else "LVT"
    cat = unicodedata.category(ch)
    if cat in ("Mn", "Me") or 0xFF9E <= cp <= 0xFF9F or 0x1F3FB <= cp <= 0x1F3FF:
        return "Extend"
    if (cat == "Mc" and not _within(cp, _GCB_SPACING_BREAK)) or cp in (0x0E33, 0x0EB3):
        return "SpacingMark"
    if _within(cp, _GCB_PREPEND):
        return "Prepend"
    if _within(cp, _EXT_PICT):
        return "ExtPict"
    return "Other"


def grapheme_count(text):
    count, prev, ri, pict, zwj_pict = 0, None, 0, False, False
    for ch in text:
        cls = _gcb(ch)
        join = prev is not None and (
            cls in ("Extend", "ZWJ", "SpacingMark") or prev == "Prepend" or
            (prev == "L" and cls in ("L", "V", "LV", "LVT")) or (prev in ("LV", "V") and cls in ("V", "T")) or
            (prev in ("LVT", "T") and cls == "T") or (prev == "ZWJ" and cls == "ExtPict" and zwj_pict) or
            (prev == "RI" and cls == "RI" and ri % 2 == 1))
        if not join:
            count += 1
        zwj_pict = cls == "ZWJ" and pict
        pict = cls == "ExtPict" or (cls == "Extend" and pict)
        ri = ri + 1 if cls == "RI" else 0
        prev = cls
    return count


def text_ordinary(text):
    """At most one character of the eye (a letter, a symbol, an emoji with its marks, a flag): what any key types. It is not asked about."""
    if not isinstance(text, str) or not text:
        return False
    cps = list(text)
    if len(cps) > 8 or any(char_hidden(ch) and not (len(cps) > 1 and ch == "‍") for ch in cps):
        return False
    return len(cps) == 1 or grapheme_count(text) == 1


def action_info(a):
    """What Unlim's import screen says of one action: {"ask": asked about at the first press, "red": the reasons in red}. The reasons:
    "enter" (Enter after typing in a macro, a line or a tab in a text, steps that end with Enter), "launch" (a launcher or a run box in a macro
    or in steps), "shell" (| ; ` && $( or the name of a program in a text), "wait" (more than 10 s in a macro), "hidden" (characters that cannot
    be seen), "act" (a button of Unlim: the clipboard, the microphone, the files, a new screen)."""
    why, red = [], []

    def add(lst, x):
        if x not in lst:
            lst.append(x)

    def text_of(text, alone):
        if not isinstance(text, str):
            return
        if "\n" in text or "\t" in text:
            add(red, "enter")
        if text_has_hidden(text):
            add(red, "hidden")
        if len(text) > 1 and (SHELL_MARKS.search(text) or SHELL_WORDS.search(text)):
            add(red, "shell")
        if alone and not text_ordinary(text):
            add(why, "text")

    def visit(x):
        if not isinstance(x, dict):
            return
        k = x.get("kind")
        if k == "run":
            steps = [s for s in x.get("steps") or [] if isinstance(s, dict)]
            if len(steps) == 1 and steps[0].get("type") == "text":
                text_of(steps[0].get("text"), True)
            elif len(steps) >= 2:
                add(why, "macro")
                typed, waited = False, 0
                for s in steps:
                    t = s.get("type")
                    if t == "wait":
                        waited += s.get("ms") or 0
                        continue
                    if t == "text":
                        text_of(s.get("text"), False)
                        if isinstance(s.get("text"), str) and s["text"]:
                            typed = True
                    elif t == "chord" and isinstance(s.get("keys"), list):
                        keys = s["keys"]
                        if combo_launch(keys):
                            add(red, "launch")
                        if typed and any(n in ENTER_KEYS for n in keys):
                            add(red, "enter")
                        if len(keys) == 1 and isinstance(keys[0], str) and TYPING_KEY.fullmatch(keys[0]):
                            typed = True
                if waited > WAIT_RED_MS:
                    add(red, "wait")
        elif k == "steps":
            names = [n for n in x.get("stepNames") or [] if isinstance(n, list)]
            if len(names) >= 2:
                add(why, "steps")
                for st in names:
                    if combo_launch(st):
                        add(red, "launch")
                if any(n in ENTER_KEYS for n in names[-1]):
                    add(red, "enter")
        elif k == "act":
            if x.get("act") in ASK_ACTS:
                add(why, "act")
                add(red, "act")
        elif k == "tapHold":
            visit(x.get("tap"))
            visit(x.get("hold"))
    visit(a)
    return {"ask": bool(why), "red": red}


def action_is_key(a, ch):
    """The key of a keyboard that is this letter or digit: one chord of that key (with or without Shift), or a text of just it."""
    want = ch.lower()

    def of(code):
        m = re.fullmatch(r"Key([A-Z])", code)
        if m:
            return m.group(1).lower()
        m = re.fullmatch(r"(?:Digit|Numpad)([0-9])", code)
        return m.group(1) if m else ""

    def plain(names):
        rest = [n for n in names if not re.fullmatch(r"Shift(?:Left|Right)", n)] if isinstance(names, list) else []
        return len(rest) == 1 and of(rest[0]) == want
    k = a.get("kind") if isinstance(a, dict) else None
    if k == "run" and isinstance(a.get("steps"), list) and len(a["steps"]) == 1:
        s = a["steps"][0]
        if not s:
            return False
        return str(s.get("text")).lower() == want if s.get("type") == "text" else s.get("type") == "chord" and plain(s.get("keys"))
    if k in ("tap", "hold"):
        chords = action_chords(a)
        return len(chords) == 1 and plain(chords[0])
    return False


def key_looks(sources):
    """What each key shows (the text of its element and the alt of its pictures; at most four looks of 40 characters for a key), the way
    Unlim's import screen reads it to say that a key looks like another. sources: layout.html and the added pieces, in that order."""
    looks = {}
    for src in sources:
        root, _ = parse_html(src)
        for n in root.walk():
            if n.kind != "el" or "data-action" not in n.attrs:
                continue
            alts = [x.attrs.get("alt") or "" for x in n.walk() if x.kind == "el" and x.tag == "img" and "alt" in x.attrs]
            if n.tag == "img" and "alt" in n.attrs:
                alts.append(n.attrs.get("alt") or "")
            shown = JS_SPACE.sub(" ", n.text_content() + " " + " ".join(alts)).strip(" ")[:40]
            if not shown:
                continue
            lst = looks.setdefault(n.attrs["data-action"], [])
            if shown not in lst and len(lst) < 4:
                lst.append(shown)
    return looks


def looks_mismatch(a, looks, info):
    """A key that looks like one letter or digit, is asked about, and is not that key (what the person sees is not what is typed)."""
    if not info["ask"] or not isinstance(a, dict):
        return False
    for look in looks:
        one = "".join(c for c in look if not char_hidden(c)) if isinstance(look, str) else ""
        if re.fullmatch(r"[A-Za-z0-9]", one):
            return not action_is_key(a, one)
    return False


def red_report(a, looks):
    """{"ask", "red" (the reasons, "looks" last), "risky" (sent on the second press)}: what the import screen shows of this key."""
    info = action_info(a)
    red = list(info["red"])
    if looks_mismatch(a, [l for l in looks if isinstance(l, str) and l], info):
        red.append("looks")
    return {"ask": info["ask"], "red": red, "risky": action_risky(a)}


RED_NOTES = {
    "enter": ("キー\"%s\"は、字を打った後にEnterを押すか、改行かタブを打ちます（読み込みの画面で赤く出ます）。",
              "the key \"%s\" presses Enter after typing, or types a line break or a tab (shown in red when it is imported)."),
    "launch": ("キー\"%s\"は、アプリや実行の画面を開く組み合わせを含みます（読み込みの画面で赤く出ます）。",
               "the key \"%s\" includes a shortcut that opens a launcher or a run box (shown in red when it is imported)."),
    "shell": ("キー\"%s\"は、コマンドのような字（| ; ` && $( やプログラムの名前）を打ちます（読み込みの画面で赤く出ます）。",
              "the key \"%s\" types what looks like a command (| ; ` && $( or the name of a program; shown in red when it is imported)."),
    "wait": ("キー\"%s\"は、合わせて10秒より長く待ちます（読み込みの画面で赤く出ます）。",
             "the key \"%s\" waits more than 10 seconds in all (shown in red when it is imported)."),
    "hidden": ("キー\"%s\"は、見えない字（全角の空白・ゼロ幅の字・向きの印など）を打ちます（読み込みの画面で赤く出ます）。",
               "the key \"%s\" types characters that cannot be seen (an ideographic space, a zero-width character, a direction mark ...; "
               "shown in red when it is imported)."),
    "looks": ("キー\"%s\"は、英字か数字1つに見えるのに、別の物を打ちます（読み込みの画面で赤く出ます）。",
              "the key \"%s\" looks like one letter or digit but does something else (shown in red when it is imported)."),
    "act": ("キー\"%s\"は、Unlimの画面のボタン（クリップボード・マイク・ファイル・画面を足す）を押します（読み込みの画面で赤く出ます）。",
            "the key \"%s\" presses a button of Unlim (the clipboard, the microphone, the files, a new screen; shown in red when it is imported)."),
}


# ---------------------------------------------------------------- reading a folder / an archive
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", "__MACOSX"}


def read_folder(root, rep):
    files = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_NAMES)
        for fn in sorted(filenames):
            if fn.startswith(".") or fn in SKIP_NAMES or fn.endswith("~"):
                continue
            full_path = os.path.join(dirpath, fn)
            rel = os.path.relpath(full_path, root).replace(os.sep, "/")
            if os.path.islink(full_path):
                rep.warn(rel, "リンクなので使いません。", "is a link; it is left out.")
                continue
            if not os.path.isfile(full_path):
                continue
            size = os.path.getsize(full_path)
            if size > ENTRY_LIMIT:
                files[rel] = None
                continue
            with open(full_path, "rb") as f:
                files[rel] = f.read()
    return files


def zip_name(info):
    name = info.filename
    if not info.flag_bits & 0x800:
        try:
            name = name.encode("cp437").decode("utf-8")
        except UnicodeError:
            return None
    return name


def read_archive(path, rep):
    """Read a .unlimpack the way Unlim does. Returns {name: bytes}."""
    W = os.path.basename(path)
    size = os.path.getsize(path)
    if size > ARCHIVE_LIMIT:
        rep.error(W, "ファイルが大きすぎます（32 MBまで）。", "the file is too large (32 MB at most).")
        raise Stop()
    with open(path, "rb") as f:
        blob = f.read()
    try:
        z = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        rep.error(W, "ZIPとして読めません（.unlimpackはZIPの形のファイルです）。", "cannot be read as a ZIP (an .unlimpack is a ZIP file).")
        raise Stop()
    infos = z.infolist()
    if len(infos) > ENTRY_COUNT_LIMIT:
        rep.error(W, "中のファイルが多すぎます（512まで）。", "too many files inside (512 at most).")
        raise Stop()
    seen, dirs, declared = {}, {}, 0
    bad = False
    for info in infos:
        name = zip_name(info)
        if name is None:
            rep.error(W, "中にUTF-8でない名前があります。", "a name inside is not UTF-8.")
            raise Stop()
        mode = info.external_attr >> 16
        is_dir = name.endswith("/")
        special = False
        if info.create_system in (3, 19):
            typ = stat.S_IFMT(mode)
            if typ == stat.S_IFDIR:
                is_dir = True
            elif typ not in (0, stat.S_IFREG):
                special = True
        elif info.create_system in (0, 11, 14) and info.external_attr & 0x10:
            is_dir = True
        plain = name[:-1] if is_dir and name.endswith("/") else name
        why = path_problem(plain)
        if why:
            rep.error(W, "中の\"%s\": %s。" % (short(name), why), "inside, \"%s\": %s." % (short(name), why))
            bad = True
            continue
        c = canonical(plain)
        if c in seen:
            rep.error(W, "\"%s\"と\"%s\"は、大文字・小文字の違いだけの同じ名前です。" % (seen[c], plain),
                      "\"%s\" and \"%s\" differ only in the case of letters." % (seen[c], plain))
            bad = True
        seen[c] = plain
        dirs[c] = is_dir
        if info.flag_bits & 1:
            rep.error(W, "パスワードの付いたZIPは使えません。", "a ZIP with a password cannot be used.")
            bad = True
        if special:
            rep.error(W, "中の\"%s\"はリンクなどの特別なファイルです。" % short(name), "inside, \"%s\" is a link or a special file." % short(name))
            bad = True
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            rep.error(W, "中の\"%s\"の縮め方は使えません（無圧縮かDeflateだけ）。" % short(name),
                      "inside, \"%s\" uses a compression that is not allowed (stored or deflate only)." % short(name))
            bad = True
        if is_dir and info.file_size:
            rep.error(W, "中のフォルダの記録がおかしいです。", "a folder entry inside is not empty.")
            bad = True
        if info.file_size > ENTRY_LIMIT:
            rep.error(W, "中の\"%s\"が大きすぎます（1つ8 MBまで）。" % short(name), "inside, \"%s\" is too large (8 MB each at most)." % short(name))
            bad = True
        declared += info.file_size
    if declared > EXPANDED_LIMIT:
        rep.error(W, "中身の合計が大きすぎます（64 MBまで）。", "the files inside are too large in all (64 MB at most).")
        bad = True
    for c in seen:
        parts = c.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            if parent in dirs and not dirs[parent]:
                rep.error(W, "\"%s\"はファイルなのにフォルダとして使われています。" % seen[parent], "\"%s\" is a file and a folder at once." % seen[parent])
                bad = True
    if bad:
        raise Stop()
    files = {}
    for info in infos:
        name = zip_name(info)
        if name.endswith("/") or (info.create_system in (3, 19) and stat.S_IFMT(info.external_attr >> 16) == stat.S_IFDIR) or \
                (info.create_system in (0, 11, 14) and info.external_attr & 0x10):
            continue
        try:
            data = z.read(info)
        except Exception:
            rep.error(W, "中の\"%s\"が壊れていて読めません。" % short(name), "inside, \"%s\" is damaged." % short(name))
            raise Stop()
        if len(data) != info.file_size:
            rep.error(W, "中の\"%s\"の大きさが合いません。" % short(name), "inside, \"%s\" has the wrong size." % short(name))
            raise Stop()
        files[name] = data
    folders = sorted(set(n.split("/")[0] for n in files if "/" in n))
    if "manifest.json" not in files:
        inner = [n for n in files if n.endswith("/manifest.json")]
        if inner:
            rep.error(W, "manifest.jsonが\"%s\"の中に入っています。フォルダごと固めず、フォルダの中身を固めてください（packを使えば自動）。" % inner[0],
                      "manifest.json is inside \"%s\". Zip the contents of the folder, not the folder itself (pack does this for you)." % inner[0])
            raise Stop()
    for n in files:
        if n.startswith("__MACOSX/") or n.split("/")[-1].startswith("._"):
            rep.warn(W, "Macの隠しファイル（%s）が入っています。packで作り直すと入りません。" % short(n),
                     "a hidden Mac file (%s) is inside. Make the file again with pack to leave it out." % short(n))
            break
    return files


# ---------------------------------------------------------------- what a folder puts in the pack
def references(files, rep):
    """The files of a folder that the pack uses (manifest, layout, pictures, sounds)."""
    use = set()
    if "manifest.json" not in files:
        return use
    use.add("manifest.json")
    try:
        m = json.loads(files["manifest.json"].decode("utf-8"))
    except Exception:
        return None
    if not isinstance(m, dict):
        return None
    for k in ("entry", "stylesheet", "bindings", "icon", "preview", "licenseFile", "creditsFile"):
        if isinstance(m.get(k), str) and m[k] in files:
            use.add(m[k])
    if "unlim2.json" in files:
        use.add("unlim2.json")
    texts = []
    entry, sheet = m.get("entry"), m.get("stylesheet")
    if isinstance(entry, str) and files.get(entry) is not None:
        texts.append(("html", entry, files[entry].decode("utf-8", "replace")))
    if isinstance(sheet, str) and files.get(sheet) is not None:
        texts.append(("css", sheet, files[sheet].decode("utf-8", "replace")))
    sounds = []
    for nm in ("bindings", None):
        src = m.get("bindings") if nm else "unlim2.json"
        if not isinstance(src, str) or files.get(src) is None:
            continue
        try:
            b = json.loads(files[src].decode("utf-8"))
        except Exception:
            continue
        if not isinstance(b, dict):
            continue
        fb = b.get("feedback")
        if isinstance(fb, dict) and isinstance(fb.get("sounds"), dict):
            for s in fb["sounds"].values():
                if isinstance(s, dict):
                    f = s.get("file")
                    sounds.extend(f if isinstance(f, list) else [f])
        if not nm and isinstance(b.get("adds"), dict):
            a = b["adds"]
            if isinstance(a.get("css"), str):
                texts.append(("css", sheet if isinstance(sheet, str) else "layout.css", a["css"]))
            for p in (a.get("parts") or {}).values():
                if isinstance(p, dict):
                    for side in ("top", "side"):
                        if isinstance(p.get(side), str):
                            texts.append(("html", entry if isinstance(entry, str) else "layout.html", p[side]))
            for o in (a.get("one") or {}).values():
                if isinstance(o, dict) and isinstance(o.get("html"), str):
                    texts.append(("html", entry if isinstance(entry, str) else "layout.html", o["html"]))
    for s in sounds:
        if isinstance(s, str) and s in files:
            use.add(s)
    for kind, src, text in texts:
        refs = []
        if kind == "html":
            try:
                root, _ = parse_html(text)
                refs = [n.attrs["src"] for n in root.walk() if n.kind == "el" and n.tag == "img" and "src" in n.attrs]
            except Exception:
                refs = []
        else:
            try:
                toks = css_tokens(text)
            except CssError:
                toks = []
            for i, t in enumerate(toks):
                if t[0] == "url":
                    refs.append(t[1])
                elif t[0] == "func" and t[1].lower() == "url":
                    j = i + 1
                    while j < len(toks) and toks[j][0] == "ws":
                        j += 1
                    if j < len(toks) and toks[j][0] == "str":
                        refs.append(toks[j][1])
        for r in refs:
            p, why = resolve_ref(r, src)
            if p and p in files:
                use.add(p)
    return use


# ---------------------------------------------------------------- the whole check
def check_files(files, rep, from_archive):
    """Check the files of a pack (as they would be in the .unlimpack). Returns a summary dict or None."""
    for n, data in files.items():
        if data is None:
            rep.error(n, "大きすぎます（1つ8 MBまで）。", "is too large (8 MB each at most).")
            raise Stop()
    if not from_archive:
        seen = {}
        for n in files:
            why = path_problem(n)
            if why:
                rep.error(n, why + say("。名前を変えてください。", ". Rename it."), why + ". Rename it.")
            c = canonical(n)
            if c in seen:
                rep.error(n, "\"%s\"と大文字・小文字の違いだけの同じ名前です。" % seen[c], "differs from \"%s\" only in the case of letters." % seen[c])
            seen[c] = n
        total = sum(len(d) for d in files.values())
        if total > EXPANDED_LIMIT:
            rep.error("", "ファイルの合計が大きすぎます（64 MBまで）。", "the files are too large in all (64 MB at most).")
        if len(files) > ENTRY_COUNT_LIMIT:
            rep.error("", "ファイルが多すぎます（512まで）。", "too many files (512 at most).")
    m = check_manifest(files, rep)
    if rep.count("error"):
        raise Stop()
    entry, sheet, bname = m["entry"], m["stylesheet"], m["bindings"]
    texts = {}
    for k, nm in (("html", entry), ("css", sheet)):
        data = files[nm]
        if len(data) > TEXT_LIMIT:
            rep.error(nm, "大きすぎます（262144バイトまで）。", "is too large (262144 bytes at most).")
            raise Stop()
        try:
            texts[k] = data.decode("utf-8")
        except UnicodeDecodeError:
            rep.error(nm, "UTF-8の字ではありません。UTF-8で保存してください。", "is not UTF-8 text. Save it as UTF-8.")
            raise Stop()
        if texts[k].startswith("\ufeff"):
            texts[k] = texts[k][1:]
            rep.warn(nm, "先頭にBOMがあります（BOMなしのUTF-8が安全です）。", "starts with a BOM (UTF-8 without BOM is safer).")
    braw, ok = load_json(files[bname], bname, rep, TEXT_LIMIT)
    if not ok:
        raise Stop()
    if not is_obj(braw):
        rep.error(bname, "{ } のかたまりにしてください。", "must be one JSON object { }.")
        raise Stop()
    xraw = None
    for n in files:
        if canonical(n) == "unlim2.json" and n != "unlim2.json":
            rep.error(n, "名前は小文字でunlim2.jsonにしてください。", "must be spelled unlim2.json (lowercase).")
            raise Stop()
    if "unlim2.json" in files:
        xraw, ok = load_json(files["unlim2.json"], "unlim2.json", rep, TEXT_LIMIT)
        if not ok:
            raise Stop()
        if not is_obj(xraw):
            rep.error("unlim2.json", "{ } のかたまりにしてください。", "must be one JSON object { }.")
            raise Stop()
        v = xraw.get("v")
        if not isinstance(v, int) or isinstance(v, (bool, JFloat)) or v < 1:
            rep.error("unlim2.json", "\"v\": 1が要ります。", "needs \"v\": 1.")
            raise Stop()
        if v >= 2:
            rep.error("unlim2.json", "\"v\"が2以上です。もっと新しいUnlim向けの形です（今は1）。", "\"v\" is 2 or more: this is for a newer Unlim (use 1).")
            raise Stop()
    images = check_images(files, rep)
    wavs = sorted(n for n in files if ext(n) == ".wav")
    total = 0
    for i, n in enumerate(wavs):
        total += len(files[n])
        if len(files[n]) > WAV_FILE:
            rep.error(n, "音のファイルが大きすぎます（1つ1 MBまで）。", "the sound file is too large (1 MB each at most).")
    if len(wavs) > WAV_COUNT:
        rep.error("", "音のファイルが多すぎます（64まで）。", "too many sound files (64 at most).")
    if total > WAV_ALL:
        rep.error("", "音のファイルの合計が大きすぎます（16 MBまで）。", "the sound files are too large in all (16 MB at most).")
    sound_files = set(wavs)
    base = compile_bindings(braw, False, sound_files, rep, bname)
    bindings, extra, broken = base, None, base is None
    if base is not None and xraw is not None:
        got = compile_extra(xraw, base, sound_files, braw, rep)
        if got is None:
            broken = True
        else:
            bindings, extra = got
    if broken:
        # (the names only, to look at layout.html and layout.css as well: every mistake is told at once)
        names = braw.get("actions") if isinstance(braw.get("actions"), dict) else {}
        surfs = braw.get("surfaces") if isinstance(braw.get("surfaces"), dict) else {}
        check_html(texts["html"], names, surfs, images, entry, rep, entry)
        check_css(texts["css"], images, sheet, rep, sheet)
        raise Stop()
    actions = bindings["actions"]
    pads = bindings["surfaces"]
    root = check_html(texts["html"], actions, pads, images, entry, rep, entry)
    css_ok = check_css(texts["css"], images, sheet, rep, sheet)
    if extra and extra.get("adds") and extra["adds"]["css"]:
        css_ok = check_css(extra["adds"]["css"], images, sheet, rep, "unlim2.json (adds.css)") and css_ok
    if root is None:
        raise Stop()
    layers, lok = html_layers(root, rep, entry)
    ids = {n.attrs["id"]: n for n in root.walk() if n.kind == "el" and "id" in n.attrs}
    for name, a in actions.items():
        targets = []
        if a["kind"] == "layer":
            targets.append(a["target"])
        elif a["kind"] == "tapHold":
            targets += [x["target"] for x in (a["tap"], a["hold"]) if x["kind"] == "layer"]
        for t in targets:
            if t not in layers:
                rep.error(bname if name in base["actions"] and actions[name] is base["actions"].get(name) else "unlim2.json",
                          "動き\"%s\"の層\"%s\"がlayout.htmlにありません（data-layer=\"%s\"の部品を作る）。" % (name, t, t),
                          "action \"%s\" switches to the layer \"%s\", which is not in layout.html (add an element with data-layer=\"%s\")." % (name, t, t))
    if extra:
        for i in list(extra.get("parts", [])) + list(extra.get("layouts", [])) + list(extra.get("board", [])):
            if i not in ids:
                rep.error("unlim2.json", "id \"%s\"の部品がlayout.htmlにありません。" % i, "layout.html has no element with id \"%s\"." % i)
        for l in list(extra.get("shift", [])) + list(extra.get("faces", [])):
            if l not in layers:
                rep.error("unlim2.json", "層\"%s\"がlayout.htmlにありません。" % l, "layout.html has no layer \"%s\"." % l)
        adds = extra.get("adds")
        if adds:
            for sid in adds["slots"].values():
                el = ids.get(sid)
                if el is None or any(c.kind == "el" for c in el.children) or el.text_content().strip():
                    rep.error("unlim2.json", "差し込み口\"%s\"はlayout.htmlの空の部品にしてください。" % sid,
                              "the slot \"%s\" must be an empty element of layout.html." % sid)
            for piece in adds["pieces"]:
                proot, _ = parse_html(piece)
                if any(n.kind == "el" and "data-layer" in n.attrs for n in proot.walk()):
                    rep.error("unlim2.json", "足す部品の中にdata-layerは書けません。", "an added part cannot have a data-layer.")
                check_html(piece, actions, pads, images, entry, rep, "unlim2.json (adds)")
    if rep.count("error"):
        raise Stop()
    # ---- what Unlim does next: the sounds that are played, the declaration of macros
    caps = m.get("capabilities") or []
    macro_ids = [n for n, a in actions.items() if uses_macros(a)]
    if macro_ids and "macros" not in caps:
        rep.error("manifest.json", "文字を打つ・マクロのキー（%s）があるので、\"capabilities\"に\"macros\"を入れてください（無いとUnlimは追加しません）。"
                  % ", ".join(macro_ids[:5]),
                  "keys that type text or run macros (%s) need \"macros\" in \"capabilities\" (Unlim refuses the pack without it)." % ", ".join(macro_ids[:5]))
    memory = 0
    sound_ids = list(bindings["sounds"].items())
    if len(sound_ids) > 64:
        rep.error(bname, "音の名前が多すぎます（64まで）。", "too many sounds (64 at most).")
    wav_bad = {}
    for sid, spec in sound_ids:
        f = spec["file"]
        if f not in wav_bad:
            wav_bad[f] = wav_problem(files[f])
        why, mem = wav_bad[f]
        if why:
            rep.error(f, why + say("。この音は鳴りません。", ". This sound will not play."), why + ". This sound will not play.")
        memory += mem
    if memory > WAV_MEMORY:
        rep.error(bname, "音を全部広げると大きすぎます（合わせて約8 MBまで）。音を短く・モノラルに。",
                  "the sounds take too much memory when decoded (about 8 MB in all). Make them shorter or mono.")
    # ---- advice
    placed = set()
    for n in root.walk():
        if n.kind == "el" and "data-action" in n.attrs:
            placed.add(n.attrs["data-action"])
    if extra and extra.get("adds"):
        for piece in extra["adds"]["pieces"]:
            proot, _ = parse_html(piece)
            placed |= {x.attrs["data-action"] for x in proot.walk() if x.kind == "el" and "data-action" in x.attrs}
    three = set()
    if xraw and isinstance(xraw.get("surfaces"), dict):
        for s in xraw["surfaces"].values():
            if isinstance(s, dict) and isinstance(s.get("three"), dict):
                three |= set(s["three"].values())
    unused = [a for a in actions if a not in placed and a not in three]
    if unused:
        rep.warn(bname, "layout.htmlに置かれていない動きがあります: %s" % ", ".join(unused[:12]),
                 "actions not placed in layout.html: %s" % ", ".join(unused[:12]))
    pad_placed = {n.attrs["data-unlim-trackpad"] for n in root.walk() if n.kind == "el" and "data-unlim-trackpad" in n.attrs}
    for p in pads:
        if p not in pad_placed:
            rep.warn(bname, "トラックパッド\"%s\"がlayout.htmlに置かれていません。" % p, "the trackpad \"%s\" is not placed in layout.html." % p)
    if layers:
        reach = {a["target"] for a in actions.values() if a["kind"] == "layer"}
        for a in actions.values():
            if a["kind"] == "tapHold":
                reach |= {x["target"] for x in (a["tap"], a["hold"]) if x["kind"] == "layer"}
        for l in layers[1:]:
            if l not in reach:
                rep.warn(entry, "層\"%s\"に切り替えるキーがありません（初めに出るのは最初の層\"%s\"）。" % (l, layers[0]),
                         "no key switches to the layer \"%s\" (the first layer, \"%s\", is shown at the start)." % (l, layers[0]))
        if len(layers) > 1 and layers[0] not in reach:
            rep.warn(entry, "最初の層\"%s\"に戻るキーがありません。" % layers[0], "no key switches back to the first layer \"%s\"." % layers[0])
    for n in root.walk():
        if n.kind == "el" and "data-action" in n.attrs:
            seen_text = n.text_content().strip() or any(x.kind == "el" and x.tag == "img" and x.attrs.get("alt") for x in n.walk())
            if not seen_text and not n.attrs.get("aria-label") and not n.attrs.get("title"):
                rep.warn(entry, "%d行目: キー\"%s\"に字もaria-labelもありません（読み上げと確かめの画面のために付けてください）。" % (n.line, n.attrs["data-action"]),
                         "line %d: the key \"%s\" has no text and no aria-label (add one for screen readers and the review)." % (n.line, n.attrs["data-action"]))
    # what the import screen shows in red, and what is asked about at the first press (the same rules as Unlim's: see "risks")
    looks = key_looks([texts["html"]] + (list(extra["adds"]["pieces"]) if extra and extra.get("adds") else []))
    red_keys, asked = {}, []
    for name, a in actions.items():
        r = red_report(a, looks.get(name, []))
        if r["risky"]:
            rep.note(bname, "キー\"%s\"は、相手の画面で危ない組み合わせ（アプリを終える・窓を閉じる・ログアウト・画面のロックなど）なので、"
                            "Unlimは2回押した時に送ります（読み込みの画面でも赤く出ます）。" % name,
                     "the key \"%s\" is a risky combination (quit, close a window, log out, lock the screen ...): Unlim sends it on the second "
                     "press (it is shown in red when it is imported, too)." % name)
        for reason in r["red"]:
            ja, en = RED_NOTES[reason]
            rep.note(bname, ja % name, en % name)
        if r["ask"]:
            asked.append(name)
            rep.note(bname, "キー\"%s\"は、初めて押した時にUnlimが中身を見せて「打つ／やめる」を聞きます。" % name,
                     "the key \"%s\" is asked about the first time it is pressed: Unlim shows what it does and asks." % name)
        if r["risky"] or r["red"]:
            red_keys[name] = {"red": r["red"], "risky": r["risky"]}
    if any(v["red"] for v in red_keys.values()):
        rep.note(bname, "赤く出るキーがあると、読み込む人が「これらのキーの中身を読みました」に印を付けるまで追加できません。"
                        "赤く出る物は作らないのが決まりです（rules.mdの8章）。",
                 "with a key in red, the keyboard cannot be added until the person ticks \"I have read what these keys do\". "
                 "The rules say not to make what is shown in red (section 8 of rules.md).")
    if not m.get("preview"):
        rep.note("manifest.json", "\"preview\"（一覧に出る絵）がありません。無くても使えます。", "no \"preview\" picture (the list shows it). It works without one.")
    kind = "pad" if pads and len(actions) <= 8 else "keyboard"
    return {"manifest": m, "kind": kind, "actions": len(actions), "layers": layers, "pads": list(pads), "sounds": len(bindings["sounds"]),
            "red": red_keys, "asked": asked}


# ---------------------------------------------------------------- commands
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def build_zip(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


def summary_line(s):
    m = s["manifest"]
    kind = say("トラックパッドのパック" if s["kind"] == "pad" else "キーボード", "trackpad pack" if s["kind"] == "pad" else "keyboard")
    return say("「%s」（%s）%s・動き%d・層%d・トラックパッド%d・音%d" % (m["name"], m["version"], kind, s["actions"], len(s["layers"]), len(s["pads"]), s["sounds"]),
               "\"%s\" (%s) %s: %d actions, %d layers, %d trackpads, %d sounds" % (m["name"], m["version"], kind, s["actions"], len(s["layers"]), len(s["pads"]), s["sounds"]))


def run_check(target, rep, quiet=False):
    """Returns (summary or None, files that would be packed or None)."""
    if os.path.isdir(target):
        allf = read_folder(target, rep)
        use = references(allf, rep)
        if use is None:
            use = set(allf)
            left = []
        else:
            left = sorted(n for n in allf if n not in use)
        files = {n: allf[n] for n in sorted(use)}
        if left and not quiet:
            rep.note("", "使わないのでまとめに入れないファイル: %s" % ", ".join(left[:15]) + (" …" if len(left) > 15 else ""),
                     "files left out of the pack (not used): %s" % ", ".join(left[:15]) + (" …" if len(left) > 15 else ""))
        from_archive = False
    elif os.path.isfile(target):
        files = read_archive(target, rep)
        from_archive = True
    else:
        rep.error(target, "ありません。", "does not exist.")
        raise Stop()
    s = check_files(files, rep, from_archive)
    if from_archive and s:
        use = references(files, rep) or set(files)
        extra = sorted(n for n in files if n not in use)
        if extra:
            rep.note("", "使われていないファイルが入っています: %s" % ", ".join(extra[:10]), "files inside that are not used: %s" % ", ".join(extra[:10]))
    return s, files


def cmd_check(args):
    rep = Report()
    summary = None
    try:
        summary, _ = run_check(args.target, rep)
    except Stop:
        pass
    rep.show()
    errors = rep.count("error")
    if errors or summary is None:
        print(say("×通りません: エラー%d・注意%d" % (max(errors, 1), rep.count("warn")),
                  "x NOT OK: %d errors, %d warnings" % (max(errors, 1), rep.count("warn"))))
        return 1
    print(summary_line(summary))
    print(say("○通ります: エラー0・注意%d" % rep.count("warn"), "OK: 0 errors, %d warnings" % rep.count("warn")))
    return 0


def safe_stem(name):
    s = re.sub(r"[\\/:*?\"<>|%;,='\s]+", "-", name)
    s = "".join(c for c in s if unicodedata.category(c)[0] in "LMN" or c in "-_.()")
    return s.strip("-._ ")[:64] or "keyboard"


def cmd_pack(args):
    rep = Report()
    if not os.path.isdir(args.folder):
        print(say("フォルダを指定してください: %s" % args.folder, "give a folder: %s" % args.folder))
        return 2
    summary = None
    try:
        summary, files = run_check(args.folder, rep)
    except Stop:
        pass
    rep.show()
    if rep.count("error") or summary is None:
        print(say("×まとめませんでした。上のエラーを直してから、もう一度packしてください。",
                  "x Not packed. Fix the errors above, then run pack again."))
        return 1
    data = build_zip(files)
    out = args.output or os.path.join(os.path.dirname(os.path.abspath(args.folder)), safe_stem(summary["manifest"]["name"]) + ".unlimpack")
    if not out.lower().endswith(".unlimpack"):
        out += ".unlimpack"
    with open(out, "wb") as f:
        f.write(data)
    again = Report()
    try:
        s2, _ = run_check(out, again, quiet=True)
    except Stop:
        s2 = None
    if again.count("error") or s2 is None:
        again.show()
        print(say("×作ったファイルが確かめに通りません（道具の誤りかもしれません）: %s" % out, "x the new file does not pass the check: %s" % out))
        return 1
    print(summary_line(summary))
    print(say("○まとめました: %s" % out, "OK, packed: %s" % out))
    print(say("  大きさ%dバイト・ファイル%d個・sha256 %s" % (len(data), len(files), hashlib.sha256(data).hexdigest()),
              "  %d bytes, %d files, sha256 %s" % (len(data), len(files), hashlib.sha256(data).hexdigest())))
    return 0


def cmd_unpack(args):
    rep = Report()
    try:
        files = read_archive(args.file, rep)
    except Stop:
        rep.show()
        return 1
    if os.path.exists(args.folder) and os.listdir(args.folder):
        print(say("そのフォルダは空ではありません: %s" % args.folder, "that folder is not empty: %s" % args.folder))
        return 2
    root = os.path.abspath(args.folder)
    for name, data in sorted(files.items()):
        if path_problem(name):
            continue
        dest = os.path.abspath(os.path.join(root, *name.split("/")))
        if not dest.startswith(root + os.sep):
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
    rep.show()
    print(say("○開きました: %s（ファイル%d個）" % (args.folder, len(files)), "OK, unpacked into %s (%d files)" % (args.folder, len(files))))
    return 0


def pick_lang(arg):
    if arg in ("ja", "en"):
        return arg
    for k in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(k, "")
        if v:
            return "ja" if v.lower().startswith("ja") else "en"
    try:
        loc = locale.getlocale()[0] or ""
    except Exception:
        loc = ""
    return "ja" if loc.lower().startswith("ja") or "japan" in loc.lower() else "en"


def main(argv=None):
    global LANG
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(prog="unlimpack.py", description="Check and pack a custom keyboard for Unlim (.unlimpack).")
    p.add_argument("--lang", choices=["ja", "en"], help="language of the messages")
    p.add_argument("--version", action="version", version="unlimpack.py " + VERSION)
    sub = p.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="check a folder or an .unlimpack file")
    c.add_argument("target")
    c.add_argument("--lang", choices=["ja", "en"], dest="lang2")
    k = sub.add_parser("pack", help="check a folder and make one .unlimpack file of it")
    k.add_argument("folder")
    k.add_argument("-o", "--output")
    k.add_argument("--lang", choices=["ja", "en"], dest="lang2")
    u = sub.add_parser("unpack", help="open an .unlimpack file into a new folder")
    u.add_argument("file")
    u.add_argument("folder")
    u.add_argument("--lang", choices=["ja", "en"], dest="lang2")
    args = p.parse_args(argv)
    LANG = pick_lang(getattr(args, "lang2", None) or args.lang)
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "pack":
        return cmd_pack(args)
    if args.cmd == "unpack":
        return cmd_unpack(args)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
