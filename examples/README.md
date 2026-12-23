# 見本 / examples

雛形から作った見本です。フォルダが中身、`.unlimpack`がまとめた1ファイル（そのままUnlimに読み込めます）。
Examples made from the templates. Each folder is the source; each `.unlimpack` is the packed file (import it into Unlim as it is).

| 見本 / example | 元の雛形 / template | どんな物 / what it is |
|---|---|---|
| `neko-numpad/` → `neko-numpad.unlimpack` | `numpad` | ねこのテンキー: クリーム色、数字のキーに肉球の絵（`paw.png`）、ねこ耳のEnter、ぽんという音。<br>A cat number pad: cream, paw prints on the digit keys (`paw.png`), a cat-eared Enter key, a pop sound. |
| `retro-wasd/` → `retro-wasd.unlimpack` | `game-wasd` | 8ビット風のゲーム用: 光るWASD、角ばったキー、点々のトラックパッド、ピコッという音。<br>An 8-bit game pad: glowing WASD, square keys, a dotted trackpad, chip-tune blips. |
| `pastel-drawing/` → `pastel-drawing.unlimpack` | `drawing` | パステル6色のお絵描きのショートカット。字は日本語。<br>Pastel shortcut keys for drawing apps in six colors, with Japanese labels. |

## 雛形から変えた所 / what changed from the template

- `neko-numpad`: `layout.css`を全部（色・丸い形・肉球・ねこ耳）、字と読み上げの名前を日本語に、音を`pop`に、`paw.png`を足した。
  All of `layout.css` (colors, round shapes, paw prints, cat ears), Japanese labels and names, `pop` sounds, and `paw.png`.
- `retro-wasd`: `layout.css`を全部（紺の地・走査線・ドットのキー・光る字・押すと影の分だけ沈む）、字を英大文字に、音を`blip`と`thock`に。
  All of `layout.css` (navy board, scan lines, pixel keys, glowing labels, keys that sink into their shadow), uppercase labels, `blip` and `thock` sounds.
- `pastel-drawing`: `layout.css`を全部（パステル6色）、字を日本語に、道具を選ぶキーの音を`pop`に。
  All of `layout.css` (six pastel colors), Japanese labels, `pop` sounds on the keys that pick a tool.
- どの見本にも、Unlimの一覧に出る絵`preview.png`（960×540・最初の層を写した物）を足した。
  Each example also has `preview.png` (960 × 540, a picture of its first layer) for the list in Unlim.

キーの並びと送る物は、雛形と同じです。/ The keys and what they send are the same as in the templates.

## AIに頼むなら / to ask an AI for the same

`prompts/ja/05-look-and-sound.md`を貼り、雛形のファイルを貼ってから、例えばこう書きます。
Paste `prompts/en/05-look-and-sound.md`, then the files of the template, then write for example:

> クリーム色の地に、白くてまるいキーにしてください。数字のキーの右下に、うすい肉球の印。Enterにはねこ耳を付けて、ピンクに。押した時はぷにっと小さく。字は日本語で。
>
> Make it 8-bit retro: a navy board with faint scan lines, square keys with a hard black shadow, glowing green W A S D, and a dotted trackpad.
