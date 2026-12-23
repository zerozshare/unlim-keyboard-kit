# basic（基本の雛形）

矢印・編集のキーと、コピー・貼り付け・元に戻す。もう1つの層にF1〜F12。
自分のキーボードを作る時の出発点です。

| ファイル | 役目 |
|---|---|
| `manifest.json` | 名前・作った人・版・使うファイルの名前 |
| `layout.html` | 見えるキー（並び） |
| `layout.css` | 見た目（色・形・押した時） |
| `bindings.json` | キーを押した時に送るキーや動き・音 |
| `unlim2.json` | （無くてもよい）初めの大きさ・振動など新しいUnlimの物 |
| `sounds/` | キーの音（`tools/make_sounds.py`で作った物） |
| `LICENSE.txt` `CREDITS.txt` | このキーボードの決まりと、使った物の出どころ |
| `README.md` | この説明（まとめる時は入りません） |

## 最初に変える所

1. `manifest.json`の`id`（自分だけの名前。例: `com.hanako.mykeys`）・`name`・`authors`・`description`
2. `layout.css`の先頭の色（`--board` `--key` `--press`など）
3. キーを足す時は、`bindings.json`に動きを1行足し、`layout.html`に`data-action="その名前"`のボタンを足す

## 仕組みのメモ

- `data-layer="main"`と`data-layer="fn"`が2つの層。初めは最初の層（main）が出ます。`Fn`のキーが層を切り替えます（`"kind": "layer"`）。
- `"MetaLeft"`は、相手がMacなら⌘、Windows・LinuxならCtrlになります。だから`["MetaLeft", "KeyC"]`はどの相手でも「コピー」です。
- `★`のキーは字を打つキー（`"kind": "text"`）。字を打つキーがある時は、`manifest.json`の`capabilities`に`"macros"`が要ります。
- 押している間、キーに`data-active`が付きます。`layout.css`の`.key[data-active]`が押した時の見た目です。

---

# basic (the starting template)

Arrows, editing keys and copy / paste / undo, with F1 to F12 on a second layer. Start your own keyboard from here.

| File | What it is |
|---|---|
| `manifest.json` | name, author, version and the names of the other files |
| `layout.html` | the keys you see |
| `layout.css` | the look (colors, shapes, the pressed look) |
| `bindings.json` | what each key sends, and the sounds |
| `unlim2.json` | (optional) the first size, vibration and other things of newer Unlim versions |
| `sounds/` | key sounds made with `tools/make_sounds.py` |
| `LICENSE.txt` `CREDITS.txt` | the license of this keyboard and where its parts come from |
| `README.md` | this note (left out of the pack) |

## Change these first

1. `id` (a name only you use, e.g. `com.hanako.mykeys`), `name`, `authors` and `description` in `manifest.json`
2. the colors at the top of `layout.css` (`--board`, `--key`, `--press` ...)
3. to add a key, add an action to `bindings.json` and a button with `data-action="its name"` to `layout.html`

## Notes

- `data-layer="main"` and `data-layer="fn"` are the two layers; the first one shows at the start. The `Fn` key switches (`"kind": "layer"`).
- `"MetaLeft"` is ⌘ on a Mac host and Ctrl on Windows and Linux hosts, so `["MetaLeft", "KeyC"]` copies on any host.
- The `★` key types text (`"kind": "text"`). A keyboard with such keys needs `"macros"` in `capabilities` in `manifest.json`.
- A pressed key has `data-active`; `.key[data-active]` in `layout.css` is the pressed look.
