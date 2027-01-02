# backend

## 起動方法
先に [uv](https://docs.astral.sh/uv/getting-started/installation/) を入れておく（Mac / Windows）
```
cd backend
uv sync
uv run fastapi dev
```

http://127.0.0.1:8000/healthz を開いて､okと出れば成功

## 環境変数

`.env.example` をコピーして `.env` を作り、値を入れる。`.env` はGitHubに載せない
```
cp .env.example .env
```

## マイグレーション

DBのテーブルを最新にする
```
uv run alembic upgrade head
```

## テスト

テストは、開発用とは別のDB（`backend_test`）につないで動かす。先に `.env` の `TEST_DATABASE_URL` を入れておく
```
uv run python -m pytest
```

## openapi.yaml

APIの仕様書（v1.1.0）。アプリ側もこのファイルを参照する
https://github.com/indian-to-the-right/backend/blob/main/docs/openapi.yaml

変更するときは、チームで相談して決めてから、このファイルを直す

## CI/CD

PR、`main` への push、GitHub Release の公開時に、実行用の依存関係だけで API を起動して `/healthz` を確認します。続いて開発用の依存関係を追加し、以下のチェックを実行します。

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run python -m pytest
```

正式リリースを公開すると、CI の成功後にそのタグのコミットを Render に配備します。プレリリースでは CI のみ実行します。配備先の [`/healthz`](https://indian-to-the-right-api.onrender.com/healthz) が HTTP 200 を返し、`X-Commit-SHA` がリリースのコミットと一致すると CD が成功します。

Render の Auto-Deploy は `Off` にし、Web Service の Deploy Hook を GitHub Actions のリポジトリシークレット `RENDER_DEPLOY_HOOK_URL` に登録します。`DATABASE_URL` は Render の環境変数に設定します。
