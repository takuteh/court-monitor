# 柏市コート空き状況モニター（初期版）

柏市公共施設予約システムの検索結果ページをPlaywrightで定期確認し、空き候補を通知するDockerアプリです。


## セットアップ

```bash
cp .env.example .env
```

Discord通知を使う場合は `.env` にWebhook URLを設定します。

## 初回の検索URL設定

1. [柏市公共施設予約システム](https://shisetsu-reservation.city.kashiwa.lg.jp/index.php?op=top) をブラウザで開く
2. 「空き状況を確認」からスポーツ施設を選択
3. テニスコートを含む検索条件で希望日・時間帯の検索結果を表示
4. 検索結果画面のURLを `config.yaml` の `site.results_url` に貼り付ける

サイトのセッションに依存するURLの場合、URLだけでは後から再表示できない可能性があります。その場合は次の段階でログイン不要の検索操作をPlaywrightに組み込みます。

## 設定

`config.yaml` の例:

```yaml
monitor:
  interval_seconds: 300
  run_once: false

reservation:
  dates:
    - "2027-01-10"
  time_ranges:
    - start: "09:00"
      end: "12:00"
```

監視間隔は初期値300秒です。サイトに負荷をかけないよう短すぎる間隔にはしないでください。

## 起動・停止

```bash
docker compose up -d --build
docker compose logs -f
docker compose down
```

## デバッグファイル

取得したページは以下に保存されます。

- `data/last_page.png`
- `data/last_page.txt`

この2つを確認すると、検索URLが有効か、どのような空き表示が取得できているか分かります。

