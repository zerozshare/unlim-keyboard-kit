# Unlimカスタムキーボード キット

[English](README.en.md)

Unlimの「カスタムキーボード」を、AI（ChatGPT・Claude・Geminiなど）に手伝ってもらって作り、
**1つのファイル（.unlimpack）** にまとめてUnlimに読み込むための一式です。

- 好きな並び・色・音のキーボードを作れます（ゲーム用・お絵描き用・テンキー・ショートカット集 など）。
- AIにそのまま貼れるプロンプト（日本語・英語）で、設計 → ファイルを書く → 確かめる → 1ファイルにまとめる、まで進めます。
- できるファイルは、Unlimの一覧の「書き出す」で出るファイルと同じ形です。

## Unlimの入手

- 公式のサイト: <https://unlim.cc>
- Android: [Google Play](https://play.google.com/store/apps/details?id=cc.unlim.mobile)
- iPhone: [App Store](https://apps.apple.com/app/unlim/id6818666516)
- そのほかの端末の入手先は、公式のサイトにあります。

## 要る物

| 物 | 何に使うか |
|---|---|
| Unlim | できたキーボードを読み込んで使う（カスタムキーボードが使える版） |
| AIのチャット | ファイルを書いてもらう。どのAIでもよい。コードを動かせるAIなら、確かめとまとめも任せられる |
| Python 3（3.8以上） | `tools/unlimpack.py`（確かめる・まとめる）を動かす。無ければAIに動かしてもらうか、手でZIPにする（下の6） |
| ブラウザ | `tools/preview.html`で見た目を見る（無くてもよい） |

## 中身

| フォルダ・ファイル | 中身 |
|---|---|
| `prompts/ja/` `prompts/en/` | AIに貼るプロンプト①〜⑤と、形の決まり`rules.md` |
| `templates/` | 雛形4つ: `basic`（基本）・`game-wasd`（ゲームのWASDと視点）・`drawing`（お絵描きのショートカット）・`numpad`（テンキー） |
| `examples/` | 雛形から作った見本3つ（フォルダと、まとめた`.unlimpack`） |
| `tools/unlimpack.py` | 確かめる（check）・まとめる（pack）・開く（unpack）道具 |
| `tools/make_sounds.py` | キーの音（WAV）を作る道具 |
| `tools/preview.html` | 見た目と押した感じを、ブラウザで見る頁 |

道具はPythonとブラウザの標準の物だけで動き、どこにも何も送りません。

## 手順

### 1. 型を選ぶ

`templates/`から近い物を選び、フォルダごと写して名前を変えます（例: `my-keys`）。
どれにも近くなければ`basic`から始めます。見本（`examples/`）も、そのまま写して始められます。

> 持っているキーボードから始める時: Unlimの一覧の⋯から「書き出す」で.unlimpackを保存し、
> `python3 tools/unlimpack.py unpack ファイル.unlimpack my-keys`でフォルダに開きます。

### 2. AIと設計する（①）

`prompts/ja/01-design.md`の枠の中をAIに貼ります。AIの質問に答えると、キーの表と色などの設計書ができます。

### 3. AIにファイルを書いてもらう（②）

同じ会話で`prompts/ja/02-write-files.md`の枠の中を貼ります。雛形を使うなら、その下に雛形のファイルの中身も貼ります。
AIが書いたファイルを、自分のフォルダに保存します（ファイルの名前と中身をそのまま）。

### 4. 確かめる

```
python3 tools/unlimpack.py check my-keys
```

`○通ります`なら次へ。`[エラー]`が出たら5へ。（Windowsでは`python3`の代わりに`py`と打つ事があります）

見た目は`tools/preview.html`をブラウザで開き、「フォルダを選ぶ」で`my-keys`を選ぶと見られます。
キーを押すと、押した時の見た目・音・送る物が出ます。大きさのボタンで、スマホ・タブレット・PCの大きさにできます。

### 5. 誤りを直す（③）

`prompts/ja/03-fix-errors.md`の枠の中をAIに貼り、その下に出た文と、ファイルの中身を貼ります。直ったら4に戻ります。

### 6. 1つのファイルにまとめる（④）

```
python3 tools/unlimpack.py pack my-keys
```

確かめてから、フォルダの隣に`名前.unlimpack`を作ります（`-o cat-keys.unlimpack`で名前も決められます）。
使わないファイル（メモなど）は入りません。Pythonが無い時は`prompts/ja/04-pack.md`を見てください。

### 7. Unlimに読み込む

1. Unlimでリモートデスクトップ（またはターミナル）の画面を開きます。
2. キーの列の▦（カスタムキーボード）から一覧を開き、「読み込む」を押して`.unlimpack`を選びます。
3. 中身（キーの割り当て）が出ます。読んで「追加」を押します。危ないキーがある時は赤く出るので、読んでから「これらのキーの中身を読みました」に印を付けます。
4. 一覧からキーボードを選ぶと使えます。置き方（下いっぱい・左右に割る・片手・浮かせる）や大きさは、使いながら変えられます。

### 8. 見た目や音を整える（⑤）

`prompts/ja/05-look-and-sound.md`を使うと、キーの並びや送る物はそのままで、色・形・音だけを変えられます。
直したら4 → 6 → 7をもう一度。直した物は一覧に新しく足されるので、前の物は一覧の⋯から消してください
（読み込める数は32個まで）。`id`はそのままで`version`を上げておくと、どれが新しいか分かります。

## 道具の使い方

```
python3 tools/unlimpack.py check  フォルダ か ファイル.unlimpack   # 確かめる
python3 tools/unlimpack.py pack   フォルダ [-o 名前.unlimpack]      # 確かめて1ファイルにまとめる
python3 tools/unlimpack.py unpack ファイル.unlimpack 新しいフォルダ   # 開く
python3 tools/make_sounds.py フォルダ/sounds [click soft pop blip thock]   # キーの音を作る
```

- 出る文は、日本語の環境なら日本語、ほかは英語です（`--lang ja`か`--lang en`で決められます）。
- `[エラー]`は直さないとUnlimが読み込みません。`[注意]`は直した方がよい物、`[お知らせ]`は知っておくとよい事です。
- 同じフォルダからは、いつも同じバイトの.unlimpackができます（sha256が同じ）。
- この道具の確かめはUnlimの確かめと同じ決まりに合わせていますが、最後に決めるのはUnlimの読み込みです。

## 形の決まり（短く）

くわしくは[`prompts/ja/rules.md`](prompts/ja/rules.md)。プロンプトの中にも全部入っています。

- 要るファイルは`manifest.json`・`layout.html`・`layout.css`・`bindings.json`。ZIPのいちばん上に置く。
- `layout.html`は決まった部品（div・span・buttonなど）と属性だけ。`style=""`・`<script>`・`<svg>`は使えません。キーは`data-action="動きの名前"`。
- `layout.css`は普通のCSS。`@import`・`@font-face`・パックの外の`url()`は使えません。押している間のキーには`data-active`が付きます。
- `bindings.json`は、キーを押した時に送る物（`hold`・`key`・`chord`・`text`・`macro`・`layer`・`mouseHold`）と音。
- キーの名前は`KeyA`・`Digit1`・`Enter`・`ControlLeft`などの決まった名前。`MetaLeft`は、相手がMacなら⌘、Windows・LinuxならCtrl。
- 字を打つ・マクロのキーがあるなら、`manifest.json`の`capabilities`に`"macros"`。
- キーボードは枠いっぱいに広がり、キーは縦にも横にも伸びる。大きさが変わっても、キーの数と並びは変えない。

## よくある失敗

| こうなった | わけ | 直し方 |
|---|---|---|
| Unlimで「読み込めませんでした」 | 決まりに合わない所がある | `check`で場所を見て、③で直す |
| 「マクロや文字入力を使うのに、そう宣言していない…」 | 字を打つ・マクロのキーがあるのに`"macros"`が無い | `manifest.json`の`capabilities`に`"macros"`を足す |
| `manifest.jsonが"…/manifest.json"の中に入っています` | フォルダごとZIPにした | フォルダの「中身」を固める。`pack`なら自動 |
| 選べない・読み込めない | 名前が`.zip`のまま | 名前の終わりを`.unlimpack`にする |
| Macで固めたら注意が出た | Finderの「圧縮」が隠しファイルを入れた | `pack`を使う |
| `キーの名前"Ctrl"は使えません` | 決まった名前でない | `ControlLeft`（⌘ / Ctrlなら`MetaLeft`）など |
| `属性styleは使えません`・`<svg>は使えません` | HTMLで使えない物 | 見た目は`layout.css`、絵はPNGの`<img>` |
| `CSSの関数polygon()は使えません` | clip-pathの形の関数 | `border-radius`・`transform`で形を作る |
| 押しても何も送られない | `data-action`の名前が`bindings.json`と違う | 名前を合わせる（`check`が教えます） |
| 2回押さないと送られない | ⌘Q・Ctrl+W・Alt+F4などは、Unlimが安全のため2回押しにする | そのまま使うか、別のキーにする |
| 初めて押した時に確認が出る | 2字以上を打つキー・マクロは、Unlimが中身を見せて聞く | 「打つ」を押せば次からは出ない |
| 読み込みの画面で赤く出る | 字を打った後のEnter・アプリや実行の画面を開く組み合わせ・コマンドのような字・10秒より長い待ち・見えない字・見た目と違うキー（`rules.md`の8章） | `check`のお知らせを見て、その形をやめる |
| 層が切り替わらない | `layer`の`target`と`data-layer`の名前が違う | 同じ名前にする |
| 音が鳴らない | WAVの形が違う・`gain`が0・端末が消音 | `make_sounds.py`の音か、16ビットのモノラルの短いWAVを使う |
| 字がはみ出す・キーが小さい | 1段のキーが多すぎる・字の大きさが決め打ち | キーを減らすか層に分ける。字は`cqh` `cqw`で大きさを合わせる |
| 名前が長すぎる | `name`は256バイトまで（日本語ならおよそ85字） | 短くする |

## 安全のために

- 人からもらったキーボードは、読み込みの画面でキーの割り当てを読んでから追加してください。
  1回押すと文字やコマンドを打つキーも作れるので、知らない物には気をつけてください。
- キーボードの中では、プログラム（JavaScript）は動きません。見た目と、決まった形のキーの割り当てだけです。
- 相手の画面で危ない組み合わせ（アプリを終える・窓を閉じる・ログアウト など）は、Unlimが2回押しにします。
  2字以上を打つキーやマクロは、初めて押した時にUnlimが中身を見せて確かめます。
- 人の作った絵・音・字体を入れる時は、使ってよい物だけにして、出どころを`CREDITS.txt`に書いてください。

## ライセンス

このキットはMIT Licenseです（[LICENSE](LICENSE)）。
キットから作った自分のキーボードの決まりは、そのキーボードの`LICENSE.txt`に書きます。
