# backend

ツーリング用マップ兼 SNS アプリのバックエンド API（FastAPI + PostgreSQL）。

## 起動方法

先に [uv](https://docs.astral.sh/uv/getting-started/installation/) と [Docker Desktop](https://www.docker.com/products/docker-desktop/) を入れ、Docker を起動しておく（Mac / Windows）。

```
cd backend
uv sync
cp .env.example .env
docker compose up -d --wait
uv run alembic upgrade head
uv run fastapi dev
```

Windows のコマンドプロンプトでは `cp` の代わりに `copy` を使う。

http://127.0.0.1:8000/healthz を開いて `{"status":"ok"}` と出れば成功。

DB を止めるときは `docker compose down`。`docker compose down -v` は DB の中身も消す。

## 環境変数

`.env.example` を `.env` にコピーして使う。`.env` は Git に含めない。本物のパスワードや API キーを `.env.example` に書かない。

| 名前 | 内容 |
| --- | --- |
| `DATABASE_URL` | 開発用 DB の接続先 |
| `TEST_DATABASE_URL` | テスト用 DB の接続先。DB 名は `_test` で終わらせる |

5432 番ポートを別の PostgreSQL が使っている場合は、`compose.yaml` の左側のポート番号と `.env` の両方の URL を変える。

## テスト

DB を起動した状態で実行する。

```
uv run pytest
```

テスト用 DB は実行のたびに空にし、マイグレーションを最初から適用する。`session` / `client` フィクスチャで書いたデータはテストごとに取り消すので、開発用 DB にも他のテストにも影響しない。

OpenAPI の検証だけなら DB なしで実行できる。

```
uv run pytest tests/test_openapi.py
```

## マイグレーション

1. `database.py` の `Base` を継承したモデルを作り、`migrations/env.py` で import する。
2. `uv run alembic revision --autogenerate -m "create accounts"` で `migrations/versions/` にファイルを作る。
3. 中身を確認し、`uv run alembic upgrade head` で適用する。1つ戻すときは `uv run alembic downgrade -1`。

## Render で使う

本番の DB は Render の PostgreSQL を使う。手元の開発とテストには `compose.yaml` の DB を使い、Render の DB にはつながない。

1. Render で PostgreSQL を作る。
2. API の Web Service の環境変数 `DATABASE_URL` に、DB の Internal Database URL を設定する（同じリージョンに置く）。URL は `.env.example` や README に書かない。
3. Web Service のコマンドを設定する。
   - Build Command: `uv sync --locked --no-dev`
   - Start Command: `uv run --no-dev alembic upgrade head && uv run --no-dev fastapi run --port $PORT`

`TEST_DATABASE_URL` は Render に設定しない。

## ルーターの追加

`routers/` に機能ごとのファイルを作り、`routers/v1.py` に登録すると `/v1` 配下に入る。パス、メソッド、`operation_id` は `openapi.yaml` に合わせる（違うとテストが失敗する）。

## API 契約（openapi.yaml）

リポジトリ直下の [`openapi.yaml`](openapi.yaml) が API 契約の正本（OpenAPI 3.1.0、仕様 v1.1.0、35操作）。FastAPI が自動生成する `/openapi.json` は実装済みの操作だけなので、契約としては使わない。

Expo 側は `main` ブランチの次の URL から取得する。

https://raw.githubusercontent.com/indian-to-the-right/backend/main/openapi.yaml

特定の版に固定するときは、URL の `main` をコミット SHA に置き換える。

更新するとき:

1. `openapi.yaml` を編集し、`info.version` を上げる。
2. `tests/test_openapi.py` の版数と操作数、この README の記載を合わせる。
3. `uv run pytest tests/test_openapi.py` を通し、PR を出す。
4. `main` にマージしたら Expo 側に知らせ、取得し直してもらう。
