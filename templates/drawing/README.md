# drawing（お絵描きソフトのショートカット）

元に戻す・やり直す・ブラシ・消しゴム・スポイト・ブラシの大きさ・拡大と縮小・手のひら（Spaceを押したまま）。
2つ目の層に、保存・新しいレイヤー・選択・変形・塗りつぶしなど。

## 仕組みのメモ

- `"MetaLeft"`は相手がMacなら⌘、Windows・LinuxならCtrl。`["MetaLeft", "KeyZ"]`はどちらでも「元に戻す」です。
- 字のキーの上の⌘ / Ctrlの表示は、Unlimが付ける印`body[data-unlim-host="darwin"]`で切り替えています（`layout.css`の終わり）。
- ソフトによってショートカットが違います。例: やり直すはPhotoshop・Kritaは⌘/Ctrl+Shift+Z、CLIP STUDIO PAINT（Windows）はCtrl+Y。使うソフトに合わせて`bindings.json`を直してください。
- 手のひらは`"kind": "hold"`のSpace。指を置いている間だけ手のひらになります。
- ⌘/Ctrl・Alt・Shiftのキーは押したままにできるキーです。ペンで描きながら押すと、直線（Shift）やスポイト（Alt）に使えます。
- `unlim2.json`の`"haptic": {"default": "light"}`は、押した時の軽い振動（振動できる端末だけ）。

---

# drawing (shortcuts for drawing apps)

Undo, redo, brush, eraser, color picker, brush size, zoom and the hand (hold Space),
with save, new layer, selection, transform, fill and more on a second layer.

## Notes

- `"MetaLeft"` is ⌘ on a Mac host and Ctrl on Windows and Linux hosts: `["MetaLeft", "KeyZ"]` undoes on both.
- The ⌘ / Ctrl labels switch with the mark Unlim sets, `body[data-unlim-host="darwin"]` (the end of `layout.css`).
- Apps differ. For example, redo is ⌘/Ctrl+Shift+Z in Photoshop and Krita, and Ctrl+Y in CLIP STUDIO PAINT on Windows. Change `bindings.json` for your app.
- The hand is Space with `"kind": "hold"`: it is the hand only while your finger is on the key.
- The ⌘/Ctrl, Alt and Shift keys stay down while you hold them, for straight lines (Shift) or the picker (Alt) while you draw with a pen.
- `"haptic": {"default": "light"}` in `unlim2.json` is a light vibration on each press (on devices that can vibrate).
