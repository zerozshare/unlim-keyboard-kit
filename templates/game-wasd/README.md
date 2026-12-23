# game-wasd（ゲーム用: WASDと視点）

左にW A S Dと、よく使うキー（Esc・1〜4・Tab・Q E R F・Shift・C・Z X・Space）。
右に視点を動かすトラックパッドと、マウスの左右のボタン。

## 仕組みのメモ

- 動くキー（W A S Dなど）は`"kind": "hold"`。指を置いている間ずっと押したままになります。
- トラックパッドは`bindings.json`の`"surfaces"`と、`layout.html`の`data-unlim-trackpad="look"`。
  `unlim2.json`の`"speed": 1.5`で動きを速く、`"tap": false`で「軽く叩くとクリック」を切っています（撃つのはボタンで）。
- マウスのボタンは`"kind": "mouseHold"`（`"button": "left"`か`"right"`）。
- しゃがむをCtrlにしていないわけ: Ctrlを押したままWを押すと「窓を閉じる」組み合わせ（Ctrl+W）になり、Unlimは安全のため2回押しにします。そこでCにしています。Altも同じ理由で入れていません（Alt+F4）。
- ゲームによっては、リモートの画面ではマウスの視点が動かない物もあります。その時は視点のキー（矢印キーなど）を足してください。

---

# game-wasd (for games: WASD and looking around)

W A S D and the usual keys (Esc, 1 to 4, Tab, Q E R F, Shift, C, Z X, Space) on the left;
a trackpad to look around and the two mouse buttons on the right.

## Notes

- The movement keys are `"kind": "hold"`: they stay down while your finger is on them.
- The trackpad is `"surfaces"` in `bindings.json` and `data-unlim-trackpad="look"` in `layout.html`.
  In `unlim2.json`, `"speed": 1.5` makes it faster and `"tap": false` turns off "tap to click" (fire with the button).
- The mouse buttons are `"kind": "mouseHold"` (`"button": "left"` or `"right"`).
- Why crouch is C and not Ctrl: Ctrl held with W is "close the window" (Ctrl+W), and Unlim asks for two presses of such combinations to be safe. Alt is left out for the same reason (Alt+F4).
- Some games do not turn the view with the mouse over a remote screen. Add keys for the view (the arrow keys, for example) if yours does not.
