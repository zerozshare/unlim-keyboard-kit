# numpad（テンキー）

数字・四則・Enter・00のテンキー。もう1つの層に、矢印・Home・End・Del・F2（表のセルを直す）・コピーと貼り付け。

## 仕組みのメモ

- キーはCSSのgridで並べています（4列）。縦に2つ分のキー（＋とEnter）は`class="tall"`。
- 数字は`Numpad0`〜`Numpad9`（テンキーのキー）。相手のNum Lockの状態によって数字が出ない時は、`Num`のキー（Num Lock）を押してみてください。
- `00`のキーは2回打つマクロ（`"kind": "macro"`）。マクロのある時は`manifest.json`の`capabilities`に`"macros"`が要ります。
  初めて押した時、Unlimが「このキーは次を打ちます」と中身を見せて確かめます。
- 同じ動き（Esc・Tab・⌫・Enter）は、2つの層の両方に置けます。

---

# numpad (a number pad)

Digits, + − × ÷, Enter and 00. A second layer has arrows, Home, End, Del, F2 (edit a cell), copy and paste.

## Notes

- The keys sit in a CSS grid of 4 columns; the keys two rows tall (+ and Enter) have `class="tall"`.
- The digits are `Numpad0` to `Numpad9` (the keys of a number pad). If no digits come out because of the Num Lock state of the other device, press the `Num` key (Num Lock).
- The `00` key is a macro that types 0 twice (`"kind": "macro"`). A keyboard with macros needs `"macros"` in `capabilities` in `manifest.json`.
  The first time it is pressed, Unlim shows what it types and asks.
- The same action (Esc, Tab, ⌫, Enter) can sit in both layers.
