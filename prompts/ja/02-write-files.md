# ②ファイルを書く

下の枠の中をコピーしてAIに貼り、その下に「①の設計書」か「雛形（templatesのフォルダ）のファイルの中身」を貼ってください。
①と同じ会話なら、枠の中だけを貼れば足ります。
AIがコードを動かせる時（ChatGPTのファイルの読み書き・Claudeのコードの実行など）は、tools/unlimpack.pyも一緒に渡すと、確かめと1ファイルにまとめる所までしてくれます。

````text
あなたは、Unlimのカスタムキーボードのファイルを書きます。下の【形の決まり】を必ず守ってください。決まりに無い物は使わないでください。

材料: この後に貼る「設計書」か「雛形のファイル」。雛形があれば、その書き方（クラスの名前・CSSの組み立て・JSONの並べ方）をまねて、直す所だけを変えてください。

書くファイル:
- manifest.json・layout.html・layout.css・bindings.json（必ず）
- unlim2.json（大きさ・振動・新しい動きを使う時だけ）・LICENSE.txt・CREDITS.txt
- 音を使う時はsounds/の.wavの名前を決めてbindings.jsonに書く（音のファイルは、雛形のsoundsか、tools/make_sounds.pyで作る。make_sounds.pyの音の名前: click・soft・pop・blip・thockの-down.wavと-up.wav）

書き方:
1. ファイルごとに、1行目にファイルの名前を書き、その下に中身を全部、コードのかたまりで書く。「…（省略）」「前と同じ」は書かない。
2. JSONは正しいJSON（コメントなし・最後の , なし・" で囲む）。
3. layout.htmlのdata-actionは全部bindings.jsonのactionsにある名前。bindings.jsonの動きは全部layout.htmlに置く。
4. キーボードは枠いっぱいに広げ、キーは縦にも横にも伸びる形にする。大きさが変わってもキーの数と並びは変えない。
5. 押した時の見た目（[data-active]）を必ず作る。⌘とCtrlを出し分けるならbody[data-unlim-host="darwin"]を使う。
6. 字を打つ（text）・マクロ（macro）・stepsのキーがあれば、manifest.jsonのcapabilitiesに"macros"を入れる。
7. 書き終えたら、自分で【形の決まり】と照らし合わせて確かめ、気をつける事（2回押しになるキー・初めて押した時に確認が出るキー）を短く伝える。
8. コードを動かせるなら: フォルダを作ってファイルを置き、`python3 unlimpack.py check フォルダ`を動かし、エラーが0になるまで直し、
   `python3 unlimpack.py pack フォルダ -o 名前.unlimpack`で1ファイルにして渡してください。音が要るなら`python3 make_sounds.py フォルダ/sounds click`などで作ってください。
   動かせないなら、最後に「tools/unlimpack.pyで確かめて、まとめてください」と伝えてください。

【形の決まり】（ここから下は、上の頼みで使う決まりです）
【Unlimカスタムキーボードの形の決まり（rules・2026年12月の版）】

この決まりに合わないファイルは、Unlimが読み込みを断ります。決まりに無い物は使わないでください。

## 1. できあがりの形

- 1つのファイル「名前.unlimpack」。中身はZIP。ZIPのいちばん上（フォルダの中ではなく）にmanifest.jsonを置く。
- 要るファイル: manifest.json・layout.html・layout.css・bindings.json
- あってもよいファイル: unlim2.json（新しいUnlimの物）・preview.png（一覧の絵）・LICENSE.txt・CREDITS.txt・sounds/*.wav（音）・*.png *.jpg（絵）
- 文字のファイルはUTF-8（BOMなし）。JSONにコメント・最後の , ・' の囲みは書けない。同じ名前を2回書かない。
- ファイルの名前: 英数字と - _ . / が安全。\ : % ? # と、終わりの空白・. は使えない。大文字・小文字だけ違う2つの名前は不可。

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

- 書ける名前は、上の15個と"homepage"（http://かhttps://の住所）・"icon"（絵のファイル）の17個だけ。nullは書かない。要らない物は行ごと消す。
- format・formatVersion・runtimeApiは上のとおり（数の1。"1"や1.0は不可）。
- id: 英数字で始まり、英数字と . _ - だけ、128字まで。自分だけの名前にする（例: com.hanako.cat-keys）。
- version: 1〜64バイト。name: 必ず書く・256バイトまで（日本語ならおよそ85字）。description: 4096バイトまで。authors: 1〜16人。
- entry・stylesheet・bindingsは必ず書く。preview・licenseFile・creditsFile・iconは、書いたらそのファイルを必ず入れる。
- capabilities: "keyboard" "pointer" "macros" "audio-feedback"から選ぶ（同じ物を2回書かない）。
  **字を打つキー（text）・マクロ（macro）・stepsがあるなら"macros"が必ず要る**（無いとUnlimは追加しない）。
  トラックパッドやマウスのボタンがあるなら"pointer"、音があるなら"audio-feedback"を入れる。

## 3. bindings.json（キーを押した時に送る物）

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

- いちばん外に書けるのは"actions"（必ず）・"surfaces"・"feedback"だけ。
- 動きの名前・音の名前・トラックパッドの名前: 英数字で始まり、英数字と _ - だけ、64字まで。動きは256個まで。
- 動きの種類（"kind"）と、書ける物（これ以外の物は書けない）:
  - "hold" {"keys": [キー1〜8個]}: 指を置いている間、押したまま。普通のキー・Shiftなどの修飾キー・ゲームの移動に。
  - "key" {"code": キー}: 1つのキー。
  - "chord" {"keys": [キー1〜8個]}: 組み合わせ（ショートカット）。例: ["MetaLeft", "ShiftLeft", "KeyZ"]。同じキーを2回書かない。
  - "text" {"value": "字"}: 字をそのまま打つ（8192字まで）。→ "macros"が要る。
  - "macro" {"steps": [段1〜256個]}: 段は{"kind": "key", "code": …}・{"kind": "chord", "keys": […]}・{"kind": "text", "value": …}・{"kind": "wait", "milliseconds": 0〜60000}。待ちは合わせて300秒まで。→ "macros"が要る。
  - "layer" {"target": "層の名前"}: 層を切り替える（layout.htmlのdata-layerの名前）。
  - "mouseHold" {"button": "left"か"right"}: マウスのボタン（押している間、押したまま）。
- "surfaces"はトラックパッド（16個まで）。書き方は上のとおり1つだけ: {"kind": "trackpad", "mode": "relative", "gestureProfile": "standard"}。
  1本指で動かす・軽く叩くとクリック・2本指でスクロール・2本指で叩くと右クリック。
- "feedback"（音）: "sounds"は必ず書き、音は64個まで。"file"はパックのいちばん上からの.wavの名前、"gain"は0〜1。
  "defaultKeyPress"は押した時の音。"actions"の"onPress"（押した時）・"onComplete"（離した時）で、キーごとに変えられる。
  "surfaces"の"onLeftClick"・"onRightClick"はトラックパッドの音。

### キーの名前（bindings.jsonに書けるのはこれだけ）

- 字と数字: KeyA〜KeyZ・Digit0〜Digit9
- 記号: Minus（-）Equal（=）BracketLeft（[）BracketRight（]）Backslash（\）Semicolon（;）Quote（'）Backquote（`）Comma（,）Period（.）Slash（/）IntlYen（¥）IntlRo（ろ）IntlBackslash
- 修飾: ShiftLeft ShiftRight ControlLeft ControlRight AltLeft AltRight MetaLeft MetaRight OSLeft OSRight
- 移動と編集: Space Enter Tab Escape Backspace Delete Insert Home End PageUp PageDown ArrowLeft ArrowRight ArrowUp ArrowDown
- Fキー: F1〜F24
- そのほか: CapsLock NumLock ScrollLock Pause PrintScreen ContextMenu
- テンキー: Numpad0〜Numpad9 NumpadEnter NumpadAdd NumpadSubtract NumpadMultiply NumpadDivide NumpadDecimal NumpadEqual NumpadComma
- 日本語: Convert（変換）NonConvert（無変換）KanaMode（かな）Lang1（かな・日本語入力を入れる）Lang2（英数・切る）
- "Ctrl" "Cmd" "A" "esc"のような名前は書けない（ControlLeft・MetaLeft・KeyA・Escapeと書く）。
- **MetaLeftは「相手のいつものショートカットのキー」**: 相手がMacなら⌘、Windows・LinuxならCtrl。だから["MetaLeft", "KeyC"]はどの相手でもコピー。
  OSLeftは相手のOSのキー（Macは⌘、WindowsはWindowsキー、LinuxはSuper）。ControlLeftはいつも本当のCtrl。
- キーは「場所」の名前。打たれる字は相手のキーボードの並びで決まる。Shiftを押しながらパックの字のキーを押すと、上の段の字（A・!）になる。

## 4. unlim2.json（無くてもよい。新しいUnlimだけが読み、古いUnlimは読まない）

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

- "v": 1は必ず。書けるのはv・size・through・feedback・surfaces・actions（ほかの物はこのキットでは使わない）。
- size: 初めの高さ。高さ＝rows×（幅÷cols）×1.1（画面の大きさで上限あり）。幅が560pxより狭い時はnarrow、広い時はwide（2つとも書く。cols・rowsは1〜64の整数）。
- through: trueにすると、キーの間を触った時、相手の画面に届く（地の無い・浮いたキーの時だけ）。
- feedback.haptic: 押した時の振動。"off" "light" "heavy"。
- surfaces（トラックパッドの細かい事）: "speed"（動く速さ）0.25〜4・"scroll"（スクロールの速さと向き）-4〜-0.25か0.25〜4・"tap"（軽く叩いてクリック）true/false。
- actions: **bindings.jsonにある同じ名前の動きを、新しいUnlimでは置き換える**（bindings.jsonには古いUnlim用のかんたんな動きを残す。名前がbindings.jsonに無いと誤り）。
  - "hold"に"latch": true（修飾キーだけ）: 軽く叩くと次の1キーだけ効く。2回叩くと押したまま。もう1度叩くと離す。
  - "hold" {"keys": ["CapsLock"], "to": "host"}: 相手のCaps Lock。
  - "layer"に"mode": "toggle"（切り替えたまま・初め）・"hold"（押している間だけ）・"once"（次の1キーだけ）。"keys"にLang1かLang2を書くと、層と一緒に日本語入力を入/切。
  - "tapHold": 軽く叩くと"tap"、長く押すと"hold"。"ms"は120〜500（初め200）。中にmacro・mouseHoldは書けない。
  - "steps": 順に押す組み合わせ（1〜64段・1段に16キーまで・全部で64キーまで・1段1キーは不可）。"mods"はprimary（⌘かCtrl）・ctrl・alt・shift・os。
    "keys"は小文字の名前: a〜z 0〜9 f1〜f24 esc tab enter space bksp del ins up down left right home end pgup pgdn - = [ ] ; ' , . / \ ` yen ro num0〜num9 numadd numsub nummul numdiv numdec numenter caps menu print eisu kana henkan muhenkan volup voldown mute play next prev stop。
    修飾キー（ctrl alt shift meta）は"keys"でなく"mods"に書く。Ctrl+Alt+Delは不可。→ "macros"が要る。
  - "ime": {"to": "ja"（日本語入力を入れる）・"en"（切る）・"flip"（切り替え）}。
  - unlim2.jsonだけで使えるキーの名前: Caret At Colon（JISの ^ @ :）・AudioVolumeUp AudioVolumeDown AudioVolumeMute MediaPlayPause MediaTrackNext MediaTrackPrevious MediaStop。
  - bindings.jsonに残す古いUnlim用の動きの例: ime → {"kind": "hold", "keys": ["Lang1"]}（かLang2）・steps → 同じ組み合わせを並べたmacro（chordを順に）・
    tapHold → tapの動き・latchやmodeの付いた物 → 付けない形（hold・layer）・メディアのキー → 近い働きのほかのキー。

## 5. layout.html（見えるキー）

- 部品（タグ）はこれだけ: section div span button p label strong em small br img
- 属性はこれだけ: id class title lang dir role aria-label aria-hidden data-layer data-action data-unlim-trackpad type src alt width height
- **使えない物**: style=""・<script>・<style>・<svg>・<a>・<b>・<i>・<input>・onclickなどのon…・data-keyなど決まりに無いdata-…・<html> <head> <body>（中身だけ書く）
- キー: data-action="動きの名前"（bindings.jsonのactionsにある名前）。同じ動きを何か所に置いてもよい。
- キーの中に別のキーやトラックパッドは入れない。<button>の中に<button>は入れない。1つの部品にdata-actionとdata-unlim-trackpadの両方は書けない。
- トラックパッド: data-unlim-trackpad="名前"（bindings.jsonのsurfacesの名前）。中には飾りのspanだけ。
- 層: data-layer="名前"（英字で始まる）。1度に1つだけ見え、初めは最初の層。層の外の部品はいつも見える。層の中に層は入れない。層は16個まで。
- idとclass: 英字で始まり、英数字と _ - だけ（: / . は不可。Tailwindのような名前は不可）。idは1回だけ・unlim-で始めない。
- dirはltr・rtl・auto、aria-hiddenはtrue・false、typeはbuttonのtype="button"だけ。
- <img>: srcはパックの中のPNGかJPEG（layout.htmlからの場所、例: src="icons/cat.png"）。width・heightは1〜4096の数。altを付ける。
- 部品の数（字のかたまり・タグの間の空白や改行も1つと数える）は2048まで、入れ子は32段まで、ファイルは262144字まで。
- 字の無いキー（絵だけ）にはaria-labelを付ける。
- JavaScriptはどこにも書けない・動かない。

## 6. layout.css（見た目）

- @ の決まりはこれだけ: @media @supports @container @layer @keyframes（@import・@font-face・@charsetなどは不可）。
- 関数はこれだけ: var calc min max clamp env rgb rgba hsl hsla hwb lab lch oklab oklch color color-mix linear-gradient radial-gradient conic-gradient（とrepeating-…）translate scale rotate skew matrix perspective（と…X …Y …Z …3d）cubic-bezier steps linear repeat minmax fit-content blur brightness contrast drop-shadow grayscale hue-rotate invert opacity saturate sepia
  - 不可の例: attr() counter() image-set() -webkit-linear-gradient()とclip-pathのinset() circle() ellipse() polygon() path()。形はborder-radius・transform・重ねた部品で作る。
- url(…)はパックの中のPNGかJPEGだけ（layout.cssからの場所。例: url("img/paw.png")）。http:・data:・フォント・SVGは不可。
- 入れ子のCSS（{ } の中の { }・& の書き方）は書かない。;; や { の直後の ; は書かない。! の後はimportantだけ。
- 疑似クラスの ( ) は:not() :is() :where() :has() :nth-child() :nth-of-type() :lang() :dir()などだけ（::part()などは不可）。
- 字体（フォント）は入れられない。端末の字体を使う（例: system-ui, "Hiragino Sans", "Noto Sans JP", sans-serif）。
- <button>の初めの見た目（枠・地・字体）は消してから作る（例: border: 0; margin: 0; padding: 0; background: …; color: …; font: inherit;）。
- Unlimが付ける印（見た目に使える）:
  - 押している間、そのキーの部品にdata-active（例: .key[data-active] { … }）
  - body[data-current-layer="名前"]: 今の層
  - body[data-unlim-host="darwin"|"windows"|"linux"]: 相手のOS（⌘とCtrlの表示の切り替えに）
  - body[data-unlim-theme="dark"|"light"|"paper"]: Unlimの見た目（paperは電子ペーパー。Unlimが白黒に直す）
  - body[data-unlim-mods~="shift"]（ほかctrl alt meta）: 押している修飾キー
- 大きさの決まり（大事）:
  - キーボードは枠いっぱいに広げる（例: .kb { position: fixed; inset: 0; display: flex; … }）。枠の大きさはスマホ・タブレット・PCと、人が引っぱって変える。
  - キーは縦にも横にも伸びる（flex: 1 1 0; やgridの1fr）。**大きさが変わっても、キーの数と並びは変えない**（広い時にキーを足さない）。
  - 字や絵はゆがめない。字の大きさはキーに合わせる（例: .key { container-type: size; } .t { font-size: clamp(10px, min(42cqh, 30cqw), 26px); }）。
  - キーは小さくなりすぎない形に（スマホの縦で1段に10個くらいまで）。
- 地（背景）を塗らない所は、相手の画面が透けて見える。

## 7. 絵と音

- 絵: PNGかJPEGだけ（拡張子と中身を合わせる）。1枚4096×4096まで・約419万画素まで、全部で約839万画素まで・128枚まで。
- 音: WAVだけ。16ビットPCM（か32ビットfloat）・1〜2チャンネル・8000〜96000 Hz・2秒まで・1つ1 MBまで・64個まで。
  fmtのかたまりは16バイト（WAVE_FORMAT_EXTENSIBLEは不可）。短い音（0.1秒以下）がよい。
- 人の作った物（写真・音・字体の絵）を使う時は、使ってよい物だけ。出どころをCREDITS.txtに書く。

## 8. 安全の決まり（Unlimがする事と、赤く出る物）

- 相手の画面で危ない組み合わせは、Unlimが「2回押すと送る」にし、読み込みの画面でも赤く出す:
  ⌘Q・⌘W・⌘⇧Q・⌘⌃Q・⌘⌥Esc（Mac）、Ctrl+Q・Ctrl+W・Alt+F4・Win+L・Ctrl+Alt+L・Ctrl+Alt+Del・Ctrl+Alt+Backspace・Ctrl+Alt+F1〜F24（Windows・Linux）。
  chord・2キー以上のhold・macroやstepsの段のどれでも同じ。ほかのキーで押したままの修飾キーと合わせても2回押しになる（Ctrlを押したままW＝Ctrl+W）。ゲームの「しゃがむ」をCtrlにしない等、気をつける。
- 2字以上を打つtext・macro・stepsのキーは、初めて押した時にUnlimが中身を見せて「打つ／やめる」を聞く。
- 読み込みの時、Unlimはキーの割り当てを全部見せる。次の1〜6は赤く出て、読み込む人が「これらのキーの中身を読みました」に印を付けるまで追加できない。
  相手のOSはまだ分からないので、Macとほかの両方で見る（⌘＝MetaLeftかOSLeft、⌥とAlt＝AltLeft、Win＝OSLeft、Ctrl＝ControlLeftとMac以外のMetaLeft。Rightも同じ。Shiftなどが一緒でも同じ）。
  1. 字を打った後のEnter: macroで、textか、字・数字・記号・Spaceのキー1つの段の後のEnter・NumpadEnter。stepsの最後の段のenter・numenter。改行（\n）やタブ（\t）の入ったtext。
  2. アプリや実行の画面を開く組み合わせ（段が2つ以上のmacro・stepsの中）: ⌘Space・⌥Space（Mac）、Win+R・Win+X・Win+S・Alt+F2・Alt+Space・Ctrl+Alt+T・Ctrl+Esc・Ctrl+Shift+Esc・OSキーだけの段（Windows・Linux）。その組み合わせ1つだけのキー（key・chord・hold）は赤くならない。
  3. コマンドのような字（2字以上のtext。macroの中も）: | ; ` && $( と、1語のプログラムの名前（大文字も）curl・wget・iwr・iex・irm・invoke-webrequest・invoke-expression・powershell・pwsh・cmd・bash・zsh・sh・nc・ncat・python・python3・perl・ruby・osascript・mshta・rundll32・regsvr32・certutil・bitsadmin・wscript・cscript・sudo・chmod・eval。
  4. 長い待ち: 1つのmacroのwaitが合わせて10秒（10000）を超える。
  5. 見えない字（textの中）: Unicodeの種類がCc・Cf・Zs・Zl・Zp・Co・Cnの字。普通の半角の空白と\n・\tは別。例: 全角の空白（U+3000）・ノーブレークスペース・ゼロ幅の字・向きの印・\r。絵文字の中をつなぐU+200Dはよい。
  6. 見た目と違うキー: キーに見える字（layout.htmlのそのキーの中の字と<img>のalt）が英字か数字1つだけ（「A」「1」）なのに、macro・steps・2字以上のtextのキー。
- **赤く出る物は作らない**（上の2回押しの組み合わせと1〜6を避ける。例: 字を打つキーにEnterを付けない。送るのは人が自分のEnterで）。
  頼んだ人がどうしても望む時だけ作り、作る前にそう伝え、manifest.jsonの"description"に、赤く出るキーとわけを1文で書く（読み込みの画面で名前の下に出る）。
- 人をだます見た目（「A」と書いて別の物を打つ）は作らない。

## 9. 大きさの上限まとめ

.unlimpack 32 MB・中のファイル512個・1つ8 MB・合わせて64 MB／manifest.json 64 KB／layout.html・layout.css・bindings.json・unlim2.json各256 KB（262144）
````
