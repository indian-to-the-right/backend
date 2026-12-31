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

## openapi.yaml

APIの仕様書（v1.1.0）。アプリ側もこのファイルを参照する
https://github.com/indian-to-the-right/backend/blob/main/openapi.yaml

変更するときは、チームで相談して決めてから、このファイルを直す