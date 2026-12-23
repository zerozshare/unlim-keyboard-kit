# Unlim custom keyboard kit

[日本語](README.md)

Everything you need to make a "custom keyboard" for Unlim with the help of an AI (ChatGPT, Claude, Gemini ...),
put it into **one file (.unlimpack)** and import it into Unlim.

- Make a keyboard with your own keys, colors and sounds (for games, drawing, a number pad, a set of shortcuts ...).
- Prompts you paste into an AI as they are (English and Japanese) take you through design, writing the files, checking, and making the one file.
- The file you make has the same form as the file that "Export" in the list of Unlim gives.

## Getting Unlim

- The official site: <https://unlim.cc>
- Android: [Google Play](https://play.google.com/store/apps/details?id=cc.unlim.mobile)
- iPhone: [App Store](https://apps.apple.com/app/unlim/id6818666516)
- For the other devices, see the official site.

## What you need

| What | For |
|---|---|
| Unlim | to import and use the keyboard (a version with custom keyboards) |
| An AI chat | to write the files. Any AI. One that can run code can also check and pack for you |
| Python 3 (3.8 or newer) | to run `tools/unlimpack.py` (check and pack). Without it, let an AI run it or zip by hand (step 6 below) |
| A browser | to see the look with `tools/preview.html` (optional) |

## What is inside

| Folder or file | What it is |
|---|---|
| `prompts/en/` `prompts/ja/` | the prompts 1 to 5 to paste into an AI, and the rules `rules.md` |
| `templates/` | four templates: `basic`, `game-wasd` (WASD and looking around), `drawing` (shortcuts for drawing apps), `numpad` (a number pad) |
| `examples/` | three examples made from the templates (the folders and the packed `.unlimpack` files) |
| `tools/unlimpack.py` | the tool that checks (check), packs (pack) and opens (unpack) |
| `tools/make_sounds.py` | makes key sounds (WAV) |
| `tools/preview.html` | shows the look and the feel of the keys in a browser |

The tools use only what comes with Python and the browser, and send nothing anywhere.

## Steps

### 1. Pick a starting point

Pick the closest folder in `templates/`, copy it and rename it (e.g. `my-keys`). If none is close, start from `basic`.
You can also copy an example from `examples/` and start from it.

> To start from a keyboard you already have: in the list of Unlim, use ⋯ and "Export" to save its .unlimpack,
> then open it into a folder with `python3 tools/unlimpack.py unpack file.unlimpack my-keys`.

### 2. Design it with an AI (prompt 1)

Paste the box of `prompts/en/01-design.md` into an AI. Answer its questions; you get a design sheet with the keys, colors and so on.

### 3. Let the AI write the files (prompt 2)

In the same chat, paste the box of `prompts/en/02-write-files.md`. If you use a template, paste the contents of its files under it.
Save the files the AI writes into your folder (the same names and contents).

### 4. Check

```
python3 tools/unlimpack.py check my-keys
```

On `OK`, go on. On `[ERROR]` lines, go to step 5. (On Windows, type `py` instead of `python3` if needed.)

To see the look, open `tools/preview.html` in a browser and choose the folder `my-keys`.
Pressing a key shows its pressed look, plays its sound and tells what it sends. The size buttons give the size of a phone, a tablet or a PC.

### 5. Fix the errors (prompt 3)

Paste the box of `prompts/en/03-fix-errors.md` into the AI, then the messages and the contents of the files. When fixed, go back to step 4.

### 6. Make one file (prompt 4)

```
python3 tools/unlimpack.py pack my-keys
```

It checks first, then writes `NAME.unlimpack` next to the folder (choose the name with `-o cat-keys.unlimpack`).
Files that the keyboard does not use (notes and so on) are left out. Without Python, see `prompts/en/04-pack.md`.

### 7. Import it into Unlim

1. In Unlim, open the screen of a remote desktop (or a terminal).
2. From ▦ (custom keyboard) in the key row, open the list, press "Import" and choose the `.unlimpack` file.
3. The key assignments are shown. Read them and press "Add". Risky keys are shown in red: read them, then tick "I have read what these keys do".
4. Choose the keyboard in the list to use it. You can change its placement (full width, split, left hand, right hand, floating) and size while you use it.

### 8. Polish the look and the sounds (prompt 5)

`prompts/en/05-look-and-sound.md` changes only the colors, shapes and sounds, and keeps the keys and what they send.
Then do steps 4, 6 and 7 again. A changed keyboard is added to the list as a new one: delete the old one with ⋯ in the list
(up to 32 keyboards can be imported). Keep the `id` and raise the `version` so that you can tell which one is newer.

## Using the tools

```
python3 tools/unlimpack.py check  FOLDER or FILE.unlimpack      # check
python3 tools/unlimpack.py pack   FOLDER [-o NAME.unlimpack]     # check, then make one file
python3 tools/unlimpack.py unpack FILE.unlimpack NEW-FOLDER      # open
python3 tools/make_sounds.py FOLDER/sounds [click soft pop blip thock]   # make key sounds
```

- The messages are in Japanese on a Japanese system and in English elsewhere (choose with `--lang en` or `--lang ja`).
- Unlim does not import a keyboard with an `[ERROR]`. A `[WARNING]` is worth fixing; a `[NOTE]` is good to know.
- The same folder always gives the same bytes (the same sha256).
- The checks follow the rules of Unlim's own import check, but the import of Unlim has the last word.

## The rules, in short

All of them are in [`prompts/en/rules.md`](prompts/en/rules.md), and inside every prompt.

- The needed files are `manifest.json`, `layout.html`, `layout.css` and `bindings.json`, at the top of the ZIP.
- `layout.html` has only the allowed tags (div, span, button ...) and attributes. No `style=""`, `<script>` or `<svg>`. A key is `data-action="action name"`.
- `layout.css` is plain CSS. No `@import`, `@font-face` or `url()` outside the pack. A pressed key has `data-active`.
- `bindings.json` is what a key sends (`hold`, `key`, `chord`, `text`, `macro`, `layer`, `mouseHold`) and the sounds.
- Key names are fixed names like `KeyA`, `Digit1`, `Enter`, `ControlLeft`. `MetaLeft` is ⌘ on a Mac host and Ctrl on Windows and Linux hosts.
- A keyboard with text or macro keys has `"macros"` in `capabilities` of `manifest.json`.
- The keyboard fills its frame and the keys stretch both ways. The number and order of the keys never change with the size.

## Common problems

| What happens | Why | Fix |
|---|---|---|
| Unlim says "Could not load." | something breaks the rules | find it with `check` and fix it with prompt 3 |
| "This keyboard types text or runs key sequences without saying so" | text or macro keys but no `"macros"` | add `"macros"` to `capabilities` in `manifest.json` |
| `manifest.json is inside "…/manifest.json"` | the folder itself was zipped | zip the contents of the folder; `pack` does it for you |
| the file cannot be chosen | the name still ends in `.zip` | rename it to end in `.unlimpack` |
| a warning after zipping on a Mac | Finder's "Compress" adds hidden files | use `pack` |
| `the key name "Ctrl" is not known` | not one of the fixed names | `ControlLeft` (`MetaLeft` for ⌘ / Ctrl) and so on |
| `the attribute style is not allowed`, `<svg> is not allowed` | not allowed in the HTML | the look goes in `layout.css`; pictures are PNG in `<img>` |
| `the CSS function polygon() is not allowed` | clip-path shape functions | make shapes with `border-radius` and `transform` |
| a key sends nothing | its `data-action` name differs from `bindings.json` | make the names the same (`check` tells you) |
| a key needs two presses | Unlim asks for two presses of risky combinations (⌘Q, Ctrl+W, Alt+F4 ...) | keep it, or use another key |
| a question the first time a key is pressed | Unlim shows what a key that types more than one character or a macro will type | press "Type it"; it does not ask again |
| keys shown in red when importing | Enter after typing, a shortcut that opens a launcher or a run box, text that looks like a command, more than 10 s of waiting, characters that cannot be seen, a key that looks like another (section 8 of `rules.md`) | read the notes of `check` and leave that form out |
| the layer does not switch | the `target` of `layer` and the `data-layer` name differ | use the same name |
| no sound | the WAV form is wrong, `gain` is 0 or the device is muted | use a sound of `make_sounds.py` or a short 16-bit mono WAV |
| labels overflow, keys too small | too many keys in a row, fixed text sizes | fewer keys or more layers; size the text with `cqh` and `cqw` |

## Safety

- Read the key assignments of a keyboard from someone else in the import screen before you add it.
  A key can type text or a command with one press, so be careful with keyboards you do not know.
- No program (JavaScript) runs in a keyboard: only its look and key assignments of the fixed forms.
- Unlim asks for two presses of combinations that are risky on the other device (quit an app, close a window, log out ...).
  A key that types more than one character, or a macro, shows what it will type the first time it is pressed and asks.
- Use pictures, sounds and fonts made by others only when you may, and write where they come from in `CREDITS.txt`.

## License

This kit is under the MIT License (see [LICENSE](LICENSE)).
The license of a keyboard you make from the kit is written in that keyboard's own `LICENSE.txt`.
