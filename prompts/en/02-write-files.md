# 2. Write the files

Copy the box below into the AI, and paste under it the design sheet from step 1, or the contents of the files of a template (a folder in templates).
In the same chat as step 1, the box alone is enough.
If the AI can run code (ChatGPT with files, Claude with code execution ...), give it tools/unlimpack.py too: it then checks the files and makes the one file as well.

````text
You will write the files of a custom keyboard for Unlim. Always follow the [RULES] below. Use nothing the rules do not list.

Material: the design sheet or the template files pasted after this. If there is a template, copy its way of writing (class names, how the CSS is built, how the JSON is laid out) and change only what needs to change.

Files to write:
- manifest.json, layout.html, layout.css, bindings.json (always)
- unlim2.json (only for the size, vibration or the newer actions), LICENSE.txt, CREDITS.txt
- For sounds, choose the .wav names under sounds/ and write them in bindings.json (the files come from the sounds of a template or from tools/make_sounds.py, whose sounds are click, soft, pop, blip and thock, each as -down.wav and -up.wav)

How to write:
1. For each file, write its name on the first line and then its whole content in a code block. Never write "... (unchanged)" or "same as before".
2. JSON must be valid JSON (no comments, no trailing comma, double quotes).
3. Every data-action in layout.html is a name in "actions" of bindings.json, and every action of bindings.json is placed in layout.html.
4. The keyboard fills its frame and the keys stretch both ways. The number and order of the keys never change with the size.
5. Always make the pressed look ([data-active]). To show ⌘ or Ctrl, use body[data-unlim-host="darwin"].
6. If there is a text, macro or steps key, put "macros" in "capabilities" of manifest.json.
7. When done, check the files against the [RULES] yourself, and tell me briefly what to watch (keys sent on the second press, keys that ask the first time).
8. If you can run code: make a folder with the files, run `python3 unlimpack.py check FOLDER`, fix until there are 0 errors,
   then run `python3 unlimpack.py pack FOLDER -o NAME.unlimpack` and give me the file. For sounds, run `python3 make_sounds.py FOLDER/sounds click` or similar.
   If you cannot, tell me at the end to check and pack it with tools/unlimpack.py.

[RULES] (everything below is the rules used by the request above)
[RULES OF AN UNLIM CUSTOM KEYBOARD (version of December 2026)]

Unlim refuses a file that breaks these rules. Do not use anything the rules do not list.

## 1. The result

- One file, "name.unlimpack". It is a ZIP file with manifest.json at its top (not inside a folder).
- Needed files: manifest.json, layout.html, layout.css, bindings.json
- Optional files: unlim2.json (read by newer Unlim versions), preview.png (the picture in the list), LICENSE.txt, CREDITS.txt, sounds/*.wav, pictures *.png *.jpg
- Text files are UTF-8 without BOM. JSON has no comments, no trailing comma, no single quotes, and no key written twice.
- File names: letters, digits and - _ . / are safe. No \ : % ? #, no space or dot at the end of a name, and no two names that differ only in upper and lower case.

## 2. manifest.json

```json
{
  "format": "unlim-input-layout",
  "formatVersion": 1,
  "runtimeApi": 1,
  "id": "com.example.mykeys",
  "version": "1.0.0",
  "name": "My Keys",
  "description": "What it is, in one or two sentences.",
  "authors": ["Your Name"],
  "preview": "preview.png",
  "licenseFile": "LICENSE.txt",
  "creditsFile": "CREDITS.txt",
  "entry": "layout.html",
  "stylesheet": "layout.css",
  "bindings": "bindings.json",
  "capabilities": ["keyboard", "pointer", "macros", "audio-feedback"]
}
```

- Only these 15 keys plus "homepage" (an http:// or https:// address) and "icon" (a picture file) may be written: 17 in all. Never null; remove a line you do not need.
- format, formatVersion and runtimeApi exactly as above (the number 1, not "1" or 1.0).
- id: starts with a letter or digit; letters, digits and . _ - only; 128 at most. Make it yours (e.g. com.hanako.cat-keys).
- version: 1 to 64 bytes. name: needed, 256 bytes at most. description: 4096 bytes at most. authors: 1 to 16 names.
- entry, stylesheet and bindings are needed. If you write preview, licenseFile, creditsFile or icon, the file must be in the pack.
- capabilities: choose from "keyboard" "pointer" "macros" "audio-feedback", each once.
  **A keyboard with a text key, a macro or steps MUST have "macros"** (Unlim refuses to add it otherwise).
  Add "pointer" for a trackpad or mouse buttons, and "audio-feedback" for sounds.

## 3. bindings.json (what a key sends)

```json
{
  "actions": {
    "esc":   {"kind": "hold", "keys": ["Escape"]},
    "copy":  {"kind": "chord", "keys": ["MetaLeft", "KeyC"]},
    "star":  {"kind": "text", "value": "★"},
    "toFn":  {"kind": "layer", "target": "fn"},
    "click": {"kind": "mouseHold", "button": "left"}
  },
  "surfaces": {
    "tp": {"kind": "trackpad", "mode": "relative", "gestureProfile": "standard"}
  },
  "feedback": {
    "sounds": {"down": {"file": "sounds/click-down.wav", "gain": 0.5}, "up": {"file": "sounds/click-up.wav", "gain": 0.3}},
    "defaultKeyPress": "down",
    "actions": {"esc": {"onComplete": "up"}},
    "surfaces": {"tp": {"onLeftClick": "down", "onRightClick": "down"}}
  }
}
```

- The top level may have only "actions" (needed), "surfaces" and "feedback".
- Names of actions, sounds and trackpads: start with a letter or digit; letters, digits, _ and - only; 64 at most. 256 actions at most.
- The kinds of action ("kind") and what each may have (nothing else):
  - "hold" {"keys": [1 to 8 keys]}: held down while the finger is on the key. For ordinary keys, modifiers like Shift, and game movement.
  - "key" {"code": key}: one key.
  - "chord" {"keys": [1 to 8 keys]}: a combination (a shortcut), e.g. ["MetaLeft", "ShiftLeft", "KeyZ"]. No key twice.
  - "text" {"value": "text"}: types the text as it is (8192 characters at most). Needs "macros".
  - "macro" {"steps": [1 to 256 steps]}: each step is {"kind": "key", "code": …}, {"kind": "chord", "keys": […]}, {"kind": "text", "value": …} or {"kind": "wait", "milliseconds": 0 to 60000}. The waits add up to 300 s at most. Needs "macros".
  - "layer" {"target": "layer name"}: switches the layer (a data-layer name of layout.html).
  - "mouseHold" {"button": "left" or "right"}: a mouse button, held while the finger is on it.
- "surfaces" are trackpads (16 at most), written exactly so: {"kind": "trackpad", "mode": "relative", "gestureProfile": "standard"}.
  One finger moves the pointer, a tap clicks, two fingers scroll, a two-finger tap is a right click.
- "feedback" (sounds): "sounds" is needed, 64 sounds at most. "file" is the name of a .wav from the top of the pack; "gain" is 0 to 1.
  "defaultKeyPress" is the sound of a press. "onPress" (press) and "onComplete" (release) in "actions" set the sounds of one key.
  "onLeftClick" and "onRightClick" in "surfaces" are the sounds of a trackpad.

### Key names (only these may be written in bindings.json)

- Letters and digits: KeyA to KeyZ, Digit0 to Digit9
- Symbols: Minus (-) Equal (=) BracketLeft ([) BracketRight (]) Backslash (\) Semicolon (;) Quote (') Backquote (`) Comma (,) Period (.) Slash (/) IntlYen (¥) IntlRo IntlBackslash
- Modifiers: ShiftLeft ShiftRight ControlLeft ControlRight AltLeft AltRight MetaLeft MetaRight OSLeft OSRight
- Moving and editing: Space Enter Tab Escape Backspace Delete Insert Home End PageUp PageDown ArrowLeft ArrowRight ArrowUp ArrowDown
- F keys: F1 to F24
- Others: CapsLock NumLock ScrollLock Pause PrintScreen ContextMenu
- Number pad: Numpad0 to Numpad9 NumpadEnter NumpadAdd NumpadSubtract NumpadMultiply NumpadDivide NumpadDecimal NumpadEqual NumpadComma
- Japanese input: Convert NonConvert KanaMode Lang1 (kana: Japanese input on) Lang2 (eisu: off)
- Names like "Ctrl", "Cmd", "A" or "esc" are not keys (write ControlLeft, MetaLeft, KeyA, Escape).
- **MetaLeft is "the usual shortcut key of the other device"**: ⌘ on a Mac host, Ctrl on Windows and Linux hosts. So ["MetaLeft", "KeyC"] copies on any host.
  OSLeft is the system key of the host (⌘ on a Mac, the Windows key, Super on Linux). ControlLeft is always the real Ctrl.
- Keys name places on a keyboard; the character that comes out follows the keyboard layout of the other device. Shift held with a letter or symbol key of the pack types the upper character (A, !).

## 4. unlim2.json (optional; newer Unlim versions read it, older ones ignore it)

```json
{
  "v": 1,
  "size": {"narrow": {"cols": 10, "rows": 6}, "wide": {"cols": 15, "rows": 5}},
  "through": false,
  "feedback": {"haptic": {"default": "light", "actions": {"enter": "heavy"}}},
  "surfaces": {"tp": {"speed": 1.5, "scroll": 1, "tap": true}},
  "actions": {
    "shift": {"kind": "hold", "keys": ["ShiftLeft"], "latch": true},
    "toFn":  {"kind": "layer", "target": "fn", "mode": "hold"},
    "space": {"kind": "tapHold", "tap": {"kind": "key", "code": "Space"}, "hold": {"kind": "hold", "keys": ["ShiftLeft"]}, "ms": 200},
    "save":  {"kind": "steps", "steps": [{"mods": ["primary"], "keys": ["k"]}, {"mods": ["primary"], "keys": ["s"]}]},
    "kana":  {"kind": "ime", "to": "flip"}
  }
}
```

- "v": 1 is needed. Use only v, size, through, feedback, surfaces and actions (the other keys are not used in this kit).
- size: the first height. height = rows x (width / cols) x 1.1 (with a limit from the screen). Below 560 px of width "narrow" is used, above it "wide" (write both; cols and rows are whole numbers 1 to 64).
- through: true lets a touch between keys reach the remote screen (only for floating keys without a board).
- feedback.haptic: a vibration on each press, "off", "light" or "heavy".
- surfaces (trackpad details): "speed" 0.25 to 4, "scroll" (speed and direction) -4 to -0.25 or 0.25 to 4, "tap" (tap to click) true or false.
- actions: **an action here replaces the action of the same name in bindings.json in newer Unlim versions** (keep a simple version in bindings.json for older ones; a name that bindings.json does not have is an error).
  - "hold" with "latch": true (modifiers only): a light tap applies it to the next key only; two taps keep it down; one more tap lets it go.
  - "hold" {"keys": ["CapsLock"], "to": "host"}: the Caps Lock of the other device.
  - "layer" with "mode": "toggle" (switch and stay; the default), "hold" (only while held) or "once" (for the next key only). Lang1 or Lang2 in "keys" switches Japanese input together with the layer.
  - "tapHold": a tap does "tap", a long press does "hold". "ms" is 120 to 500 (200 by default). No macro or mouseHold inside.
  - "steps": combinations pressed one after another (1 to 64 steps, 16 keys a step, 64 keys in all, not one step with one key). "mods": primary (⌘ or Ctrl), ctrl, alt, shift, os.
    "keys" are lowercase names: a-z 0-9 f1-f24 esc tab enter space bksp del ins up down left right home end pgup pgdn - = [ ] ; ' , . / \ ` yen ro num0-num9 numadd numsub nummul numdiv numdec numenter caps menu print eisu kana henkan muhenkan volup voldown mute play next prev stop.
    Write the modifiers (ctrl alt shift meta) in "mods", not in "keys". Ctrl+Alt+Del is not allowed. Needs "macros".
  - "ime": {"to": "ja" (Japanese input on), "en" (off) or "flip" (switch)}.
  - Key names allowed only in unlim2.json: Caret At Colon (^ @ : of a Japanese keyboard), AudioVolumeUp AudioVolumeDown AudioVolumeMute MediaPlayPause MediaTrackNext MediaTrackPrevious MediaStop.
  - What to keep in bindings.json for older versions, for example: ime -> {"kind": "hold", "keys": ["Lang1"]} (or Lang2); steps -> a macro of the same chords in order;
    tapHold -> its tap action; latch or a layer mode -> the plain form (hold, layer); a media key -> another key that is close to it.

## 5. layout.html (the keys you see)

- Tags: section div span button p label strong em small br img — nothing else.
- Attributes: id class title lang dir role aria-label aria-hidden data-layer data-action data-unlim-trackpad type src alt width height — nothing else.
- **Not allowed**: style="", <script>, <style>, <svg>, <a>, <b>, <i>, <input>, onclick and other on…, data-key or any other data-… that is not listed, <html> <head> <body> (write only the inside).
- A key: data-action="action name" (a name in "actions" of bindings.json). One action may appear in several places.
- No key or trackpad inside a key. No <button> inside a <button>. One element cannot have both data-action and data-unlim-trackpad.
- A trackpad: data-unlim-trackpad="name" (a name in "surfaces" of bindings.json). Only decorative spans inside.
- A layer: data-layer="name" (starts with a letter). One layer shows at a time; the first one at the start. Elements outside the layers always show. No layer inside a layer. 16 layers at most.
- id and class: start with a letter; letters, digits, _ and - only (no : / . — no Tailwind-style names). Each id once, never starting with unlim-.
- dir is ltr, rtl or auto; aria-hidden is true or false; type is only type="button" on a button.
- <img>: src is a PNG or JPEG in the pack (relative to layout.html, e.g. src="icons/cat.png"); width and height are numbers 1 to 4096; give it an alt.
- At most 2048 nodes (text and the blank space between tags count too), 32 levels of nesting and 262144 characters.
- Give a key without text (a picture only) an aria-label.
- No JavaScript anywhere: none runs.

## 6. layout.css (the look)

- At-rules: @media @supports @container @layer @keyframes only (no @import, @font-face, @charset ...).
- Functions: var calc min max clamp env rgb rgba hsl hsla hwb lab lch oklab oklch color color-mix linear-gradient radial-gradient conic-gradient (and repeating-…) translate scale rotate skew matrix perspective (and …X …Y …Z …3d) cubic-bezier steps linear repeat minmax fit-content blur brightness contrast drop-shadow grayscale hue-rotate invert opacity saturate sepia
  - Not allowed, for example: attr() counter() image-set() -webkit-linear-gradient(), and the clip-path shapes inset() circle() ellipse() polygon() path(). Make shapes with border-radius, transform and stacked elements.
- url(…) only for a PNG or JPEG in the pack (relative to layout.css, e.g. url("img/paw.png")). No http:, data:, fonts or SVG.
- No nested CSS ({ } inside { }, the & form). No ;; and no ; right after {. After ! only important.
- Pseudo-classes with ( ): only :not() :is() :where() :has() :nth-child() :nth-of-type() :lang() :dir() and the like (no ::part() ...).
- Fonts cannot be added: use the fonts of the device (e.g. system-ui, "Hiragino Sans", "Noto Sans JP", sans-serif).
- Clear the default look of <button> first (border, background, font), e.g. border: 0; margin: 0; padding: 0; background: …; color: …; font: inherit;.
- Marks that Unlim sets (use them for the look):
  - data-active on the elements of a key while it is pressed (e.g. .key[data-active] { … })
  - body[data-current-layer="name"]: the layer on show
  - body[data-unlim-host="darwin"|"windows"|"linux"]: the OS of the other device (to show ⌘ or Ctrl)
  - body[data-unlim-theme="dark"|"light"|"paper"]: the look of Unlim (paper is e-paper; Unlim redraws the keys in black and white)
  - body[data-unlim-mods~="shift"] (also ctrl alt meta): the modifiers held down
- Size rules (important):
  - The keyboard fills its frame (e.g. .kb { position: fixed; inset: 0; display: flex; … }). The frame is the size of a phone, a tablet or a PC window, and people drag it larger or smaller.
  - Keys stretch both ways (flex: 1 1 0; or 1fr in a grid). **The number and the order of the keys never change with the size** (do not add keys when it is wide).
  - Text and pictures are never stretched out of shape. The text size follows the key (e.g. .key { container-type: size; } .t { font-size: clamp(10px, min(42cqh, 30cqw), 26px); }).
  - Keep keys large enough to touch (about 10 keys in a row at most on an upright phone).
- Where no background is painted, the remote screen shows through.

## 7. Pictures and sounds

- Pictures: PNG or JPEG only (the name ending must match the content). Each 4096 x 4096 and about 4.19 million pixels at most; about 8.39 million pixels and 128 pictures in all.
- Sounds: WAV only. 16-bit PCM (or 32-bit float), 1 or 2 channels, 8000 to 96000 Hz, 2 seconds and 1 MB each at most, 64 at most.
  The fmt chunk must be 16 bytes (no WAVE_FORMAT_EXTENSIBLE). Short sounds (0.1 s or less) work best.
- Use pictures, sounds and drawings of fonts made by others only when you may. Write where they come from in CREDITS.txt.

## 8. Safety (what Unlim does, and what is shown in red)

- Combinations that can do harm on the other device are sent only on the second press, and are shown in red when the keyboard is imported:
  ⌘Q, ⌘W, ⌘⇧Q, ⌘⌃Q, ⌘⌥Esc (Mac); Ctrl+Q, Ctrl+W, Alt+F4, Win+L, Ctrl+Alt+L, Ctrl+Alt+Del, Ctrl+Alt+Backspace, Ctrl+Alt+F1 to F24 (Windows, Linux).
  The same in a chord, a hold of two keys or more, and a step of a macro or of steps. The same holds with a modifier held on another key (Ctrl held + W = Ctrl+W): for example, do not make "crouch" Ctrl in a game.
- A text, macro or steps key that types more than one character asks "type it / cancel" with its content the first time it is pressed.
- When a keyboard is imported, Unlim shows every key assignment. 1 to 6 below are shown in red, and the keyboard cannot be added until the person ticks "I have read what these keys do".
  The other device is not known yet, so a Mac and the others are both checked (⌘ = MetaLeft or OSLeft, ⌥ and Alt = AltLeft, Win = OSLeft, Ctrl = ControlLeft, and MetaLeft when not a Mac; the Right keys too; more keys held, such as Shift, change nothing).
  1. Enter after typing: in a macro, Enter or NumpadEnter after a text or after a step of one letter, digit, symbol or Space key; enter or numenter in the last step of steps; a text with a line break (\n) or a tab (\t).
  2. A shortcut that opens a launcher or a run box (in a macro or steps of two steps or more): ⌘Space, ⌥Space (Mac); Win+R, Win+X, Win+S, Alt+F2, Alt+Space, Ctrl+Alt+T, Ctrl+Esc, Ctrl+Shift+Esc, a step of the OS key alone (Windows, Linux). A key that is only one such combination (key, chord, hold) is not red.
  3. What looks like a command (a text of two characters or more, also in a macro): | ; ` && $( and the name of a program as a whole word, in any case: curl, wget, iwr, iex, irm, invoke-webrequest, invoke-expression, powershell, pwsh, cmd, bash, zsh, sh, nc, ncat, python, python3, perl, ruby, osascript, mshta, rundll32, regsvr32, certutil, bitsadmin, wscript, cscript, sudo, chmod, eval.
  4. A long wait: the waits of one macro add up to more than 10 seconds (10000).
  5. Characters that cannot be seen (in a text): Unicode categories Cc, Cf, Zs, Zl, Zp, Co, Cn; not the plain space, \n and \t. For example the ideographic space (U+3000), a no-break space, zero-width characters, direction marks, \r. U+200D joining an emoji is fine.
  6. A key that looks like another: what the key shows (its text in layout.html and the alt of its <img>) is one letter or digit ("A", "1"), but it is a macro, steps or a text of two characters or more.
- **Do not make anything that is shown in red** (avoid the combinations sent on the second press and 1 to 6; for example, a key that types text has no Enter: the person presses their own Enter to send).
  Only when the person really wants one, make it, say so first, and write the red keys and why in one sentence in "description" of manifest.json (the import screen shows it under the name).
- Never make a key look like something it is not (showing "A" and typing something else).

## 9. Size limits

.unlimpack 32 MB, 512 files inside, 8 MB each, 64 MB in all / manifest.json 64 KB / layout.html, layout.css, bindings.json, unlim2.json 256 KB (262144) each
````
