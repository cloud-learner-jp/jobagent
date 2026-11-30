# TypeScript 最低限ガイド（このアプリのコードで学ぶ）

覚えるのは3つだけです。

| # | テーマ | 見るファイル |
|---|---|---|
| ① | 型 | `frontend/src/lib/types.ts` |
| ② | コンポーネント | `frontend/src/components/dashboard/metric-card.tsx`、`job-card.tsx` |
| ③ | fetch で API を呼ぶ | `frontend/src/lib/api.ts`、`frontend/src/app/page.tsx` |

各ファイルの先頭に【TypeScript基本①〜③】のコメントがあります。
このガイドを読みながら、実際のファイルを開いて確認してください。

---

## ① 型 ― データの「形」を決める

### Python との対応表

| やりたいこと | Python | TypeScript |
|---|---|---|
| 文字列 | `str` | `string` |
| 数値 | `int` / `float` | `number` |
| 真偽値 | `bool` | `boolean` |
| リスト | `list[str]` | `string[]` |
| 無いかもしれない | `Optional[str]` | `name?: string` |
| 決まった値のどれか | `Literal["a", "b"]` | `"a" \| "b"` |
| オブジェクトの形 | Pydantic の `BaseModel` | `type X = { ... }` |

### 実例（types.ts より）

```ts
export type JobPosting = {
  id: string;
  title: string;
  score: number;         // 0〜100
  reasons: string[];     // 文字列の配列
  status: "new" | "reviewing" | "drafting" | "applied";  // この4つだけ許す
};
```

バックエンドの `backend/app/schemas.py` に、同じ形の Pydantic モデルがあります。
**左右に並べて見比べる**と、対応関係がよく分かります。

```python
class JobPosting(CamelModel):
    id: str
    title: str
    score: int
    reasons: list[str]
    status: Literal["new", "reviewing", "drafting", "applied"]
```

> Python は `work_style`、TypeScript は `workStyle`。
> FastAPI 側で自動変換しているので、それぞれの言語の慣習で書けます。

### 型があると何がうれしいか（実際に起きたこと）
このアプリを作っている途中で、グラフのツールチップに
`(v: number) => ...` と書いたところ、ビルドで次のエラーになりました。

```
Type 'undefined' is not assignable to type 'number'.
```

「値が `undefined`（無い）の場合を考えていない」という指摘です。
**動かす前に、型がバグを見つけてくれた**わけです。
`v ?? "-"`（無ければ "-" を表示）に直して解決しました。

### よく見る書き方
| 書き方 | 意味 | 使っている場所 |
|---|---|---|
| `a ?? b` | a が無ければ b | `activity-feed.tsx` |
| `a?.b` | a があれば a.b、無ければ undefined | `page.tsx` の `data.accuracy.at(-1)?.feedbackCount` |
| `Record<K, V>` | キーが K、値が V の辞書 | `job-card.tsx` の `STATUS_LABEL` |
| `X["key"]` | 型 X の一部分だけ取り出す | `fact-db-card.tsx` の `DashboardData["factDb"]` |

---

## ② コンポーネント ― 画面の部品を作る

コンポーネントは **「部品（JSX）を返す関数」** です。

```tsx
// 受け取る値（props）の型
type MetricCardProps = {
  metric: Metric;
  index: number;
};

// 部品の本体
export function MetricCard({ metric, index }: MetricCardProps) {
  return (
    <Card>
      <p>{metric.label}</p>
      <p>{metric.value}</p>
    </Card>
  );
}
```

使う側は、HTMLタグと同じ感覚で書けます。

```tsx
<MetricCard metric={data.metrics[0]} index={0} />
```

### 覚える4つの書き方

| 書き方 | 意味 | 例 |
|---|---|---|
| `{変数}` | 値を表示 | `{metric.label}` |
| `{条件 && <部品/>}` | 条件が true のときだけ表示 | `{metric.delta && <span>…</span>}` |
| `{配列.map(x => <部品 key=… />)}` | 配列の数だけ並べる | `data.jobs.map((job) => <JobCard … />)` |
| `className="…"` | CSS（Tailwind）を指定 | `className="text-xs text-muted-foreground"` |

> `.map()` で並べるときは `key`（重複しない値）が必須です。

### 動きのある部品：`"use client"` と `useState`
`job-card.tsx` の 👍👎 ボタンは、押された状態を覚えています。

```tsx
"use client";  // ブラウザで動く部品だという宣言

const [feedback, setFeedback] = useState<"up" | "down" | null>(null);
//      今の値     値を変える関数           型                    初期値

<Button onClick={() => setFeedback("up")}>👍</Button>
```

`setFeedback` を呼ぶと、React が自動で画面を描き直します。

| 種類 | 付けるもの | できること |
|---|---|---|
| サーバーコンポーネント（標準） | なし | `async` にして API を呼べる。表示だけ |
| クライアントコンポーネント | `"use client"` | クリック、入力、アニメーション、グラフ |

---

## ③ fetch ― API を呼んでデータを受け取る

```ts
export async function getDashboard(): Promise<ApiResult<DashboardData>> {
  const res = await fetch(`${API_BASE}/api/dashboard`, { cache: "no-store" });

  if (!res.ok) {
    throw new Error(`API error: ${res.status}`);
  }

  const data = (await res.json()) as DashboardData;
  return { data, isDemo: false };
}
```

| キーワード | 意味 |
|---|---|
| `async` | この関数の中で `await` を使う宣言 |
| `await` | 通信が終わるまで待つ |
| `Promise<T>` | 「あとで T 型の値が届く」という型 |
| `res.ok` | HTTP ステータスが 200番台なら true |
| `as DashboardData` | 「この JSON は DashboardData の形です」と宣言 |
| `try { } catch { }` | エラーが起きたら catch 側を実行 |

画面側（`page.tsx`）では、こう呼ぶだけです。

```tsx
export default async function DashboardPage() {
  const { data, isDemo } = await getDashboard();
  // data.jobs, data.metrics … すべて型付きで使える
}
```

> `as` は「信じてください」という宣言なので、実際の JSON が違っていても TypeScript は気づけません。
> 慣れてきたら、受け取った JSON を実行時にもチェックする **Zod** というライブラリを入れるのが次の一歩です。

---

## フェーズ1で出てくる、少し進んだ書き方

インタビュー画面のコードには、次の書き方が出てきます。今は「読めればOK」です。

| 書き方 | 意味 | 見る場所 |
|---|---|---|
| 判別可能なユニオン型 | `type` の値で中身の形が変わる型。`if (ev.type === "choices")` の中では `ev.options` が使える | `types.ts` の `InterviewEvent` |
| `Extract<A, B>` | ユニオン型 A から、B に当てはまるものだけ取り出す | `types.ts` の `SavedFact` |
| `switch` で全パターン処理 | 1つでも書き忘れると型エラーになる | `interview-workspace.tsx` の `applyEvent` |
| ジェネリクス `<T>` | どんな型でも受け取れる関数 | `api.ts` の `getJson<T>` |
| ストリーミング読み出し | `res.body.getReader()` で少しずつ読む | `client-api.ts` の `streamInterview` |
| `satisfies` | 形のチェックだけして、型はそのまま残す | `confidence-badge.tsx` |
| `isComposing` | 日本語変換中の Enter で送信しない | `chat-input.tsx` |

## 画面の刷新で出てくる書き方

| 書き方 | 意味 | 見る場所 |
|---|---|---|
| `string \| null` | 「文字列か、値なし」。使う前に `if (name)` などで確かめる | `types.ts` の `Profile` |
| `useEffect(処理, [値])` | 画面を描いた後に処理を実行。`[値]` が変わるたびに再実行、`[]` なら最初の1回だけ。`return` した関数は後片付け | `mobile-nav.tsx`、`greeting.tsx` |
| `createPortal(部品, document.body)` | 部品を、親の外（body の直下）に描く。メニューやダイアログで使う | `mobile-nav.tsx` |
| `motion.div`（Framer Motion） | `initial` → `animate` の状態へアニメーションする div | `fade-in.tsx`、`interview-entry-card.tsx` |
| async のサーバーコンポーネント | 部品の中で `await` して API からデータを取ってこられる | `app-shell.tsx` |

## テーマとアバターで出てくる書き方

| 書き方 | 意味 | 見る場所 |
|---|---|---|
| Context（`createContext` / `useContext`） | 画面のあちこちで使う値（今のテーマ）を、props で渡さずに共有する | `theme-provider.tsx` |
| 自作のフック（`use〇〇`） | `useState` や `useEffect` をまとめて、部品から使い回す | `use-avatar-reactions.ts`、`agent-avatar.tsx` の `useExpression` |
| `useRef` | 画面を描き直さずに値を覚えておく（タイマーや時刻） | `use-avatar-reactions.ts` |
| `useMemo` | 重い計算の結果を覚えておき、必要なときだけ計算し直す | `speed-lines.tsx` |
| `useId` | 部品ごとに重ならない id を作る（SVG の模様の id など） | `placeholder-gekiga.tsx` |
| `(typeof 配列)[number]` | 配列の中身から、使える値のユニオン型を作る | `lib/theme.ts` の `Theme` |
| `value is Theme` | 「true を返したら、この値は Theme 型」と TypeScript に教える関数（型ガード） | `lib/theme.ts` の `isTheme` |
| `interface` と `implements` | 「この形（メソッドの一覧）を持つこと」を決め、クラスがその形を守っているか TypeScript に確かめさせる。中身を差し替えやすくなる | `lib/speech/engine.ts`、`browser-engine.ts` |
| `??=` | 「まだ空（null / undefined）なら代入する」。最初の1回だけ作る、によく使う | `engine.ts` の `getSpeechEngine` |
| `as unknown as { ... }` | 型定義に無いもの（`window.webkitSpeechRecognition` など）を、形を決めて読む。使いすぎると型チェックの意味がなくなるので最小限に | `lib/speech/recognition.ts` |
| `as React.CSSProperties` | style に CSS 変数（`--h`）を渡すとき。React の型に無い名前なので、こう書いて通す | `voice-wave.tsx` |
| 交差型 `A & { ... }` | 既存の型に項目を足した型を作る。ダッシュボードの求人（JobPosting）＋詳しい情報 ＝ JobItem | `lib/types.ts` の `JobItem` |
| ジェネリック関数 `postSse<E>(...)` | イベントの型だけ変えて、同じ処理（SSE の読み取り）をインタビューと求人で使い回す | `lib/client-api.ts` |
| `Object.keys(x) as K[]` | `Object.keys` は string[] を返すので、キーの型の配列だと教える | `lib/job-status.ts` |
| `Record<K, V>` | K のすべての名前に V を1つずつ持つ辞書。種類を足し忘れると型エラーになる | `lib/documents.ts` の `DOC_KINDS` |
| `Partial<T>` | T の項目を全部「あってもなくてもよい」にした型。一部だけ書き換えるときの引数に使う | `documents-workspace.tsx` の `patchRound` |
| `<Button asChild>` | ボタンの見た目のまま、中身の部品（`<Link>` など）として動かす（Radix の Slot） | `job-card.tsx`、`job-detail-card.tsx` |
| `searchParams: Promise<{...}>` | Next.js 15 のページでは、URL の `?a=1` が Promise で渡るので `await` して読む。値は信用せず確かめる | `app/documents/page.tsx` |
| `Partial<Record<K, V>>` | 「K のどの名前でも、あってもなくてもよい」辞書。全体と違う項目だけが入る `fieldLabels` に使う。読むときは `?.` で | `types.ts` の `FactProject.fieldLabels`、`fact-panel.tsx` |
| `<K extends keyof T>(key: K, value: T[K])` | 「T のどの項目でも、その項目に合う型の値で」更新できる関数。項目名の打ち間違いや型違いをエラーにできる | `preferences-form.tsx` の `set` |
| `useRef` の値と型の絞り込み | `ref.current = "none"` の直後に `await` しても、TypeScript は値が変わらないと思い込む。関数で読むと避けられる | `jobs-workspace.tsx` の `readOutcome` |
| `Record<Theme, VoiceProfile>` | 「Theme の全部の値をキーに持つオブジェクト」。テーマを増やしたのに声の設定を書き忘れると型エラーになる | `voice-profiles.ts` |
| `prev.map((u, j) => (j === i ? v : u))` | 配列の i 番目だけを差し替えた**新しい配列**を作る。`urls[i] = v` と直接書き換えると React が変化に気づかず、画面が更新されない | `learning-form.tsx` の `setUrl` |
| `for (const x of xs) { await f(x) }` | 1件ずつ順番に待つ。`xs.forEach(async ...)` は全部が同時に始まり、終わりを待てない | `learning-workspace.tsx` の `onSaved` |
| `useState(props の値)` | 初期値は最初の1回だけ使われる。あとで props が変わっても自動では追従しないので、部品の中で直した値を持つのに向く | `chat-message.tsx` の `SavedChip` |
| `NonNullable<T["x"]>["field"]` | `null` を外した型の、さらに中の項目の型を取り出す。`relabeled` の `field` の値ごとの表示名を、漏れなく書かせる | `chat-message.tsx` の `FIELD_LABEL` |

## 練習問題（手を動かして覚える）

難しい順に並べています。詰まったら AI に「ヒントだけ」聞いてみてください。

### 練習1：表示を1つ足す（①②）
求人カードに「掲載日」を表示してください。
- `JobPosting` 型にはすでに `postedAt` があります
- `job-card.tsx` の会社名の横に `{job.postedAt.slice(5, 10)}` を足すと `11-26` のように出ます

### 練習2：型を足して、両側を直す（①③）
求人に `employmentType`（"正社員" | "契約社員" | "業務委託"）を追加してください。
1. `types.ts` の `JobPosting` に追加 → `mock.ts` で**赤線（エラー）が出る**のを確認
2. `mock.ts` に値を足してエラーを消す
3. `backend/app/schemas.py` と `demo_data.py` にも追加
4. `job-card.tsx` でバッジとして表示

型が「直すべき場所」を全部教えてくれる体験が、この練習の目的です。

### 練習3：新しい部品を作る（②）
「今週の応募数」を表示する `WeeklyGoal` コンポーネントを作ってください。
- props は `{ current: number; goal: number }`
- 進捗バー（`fact-db-card.tsx` のバーが参考になります）
- `page.tsx` で `<WeeklyGoal current={3} goal={5} />` と置く

### 練習4：新しい API を作ってつなぐ（①②③すべて）
`GET /api/jobs/{id}` で求人1件を返す API を作り、詳細ページ `app/jobs/[id]/page.tsx` で表示してください。
- バックエンド：`main.py` にエンドポイントを追加
- フロント：`api.ts` に `getJob(id: string): Promise<JobPosting>` を追加
- 一覧の求人タイトルを `<a href={`/jobs/${job.id}`}>` にする

ここまでできれば、フェーズ1以降の画面は自力で読み書きできます。

### 練習5：インタビューに機能を足す（フェーズ1の応用）
「保存した事実」のチップに、情報源（自分の記憶 / AIの提案）を小さく表示してください。
1. バックエンド `tools.py` の `_saved()` に `source` を追加
2. `types.ts` の `InterviewEvent` の `saved` に `source: string` を追加
   → `chat-message.tsx` 側で使えるようになる
3. `SavedChip` に `{fact.source === "ai_suggested" && "AI提案"}` を表示
