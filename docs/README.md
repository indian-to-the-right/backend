# API仕様

- [OpenAPI定義（OpenAPI 3.1.0 / API v1.1.0）](./openapi.yaml)
- ベースパス: `/v1`
- 対象: 35操作（Expo クライアントと FastAPI バックエンドの実装契約）
- 実装計画: [backend #1](https://github.com/indian-to-the-right/backend/issues/1) / [native #1](https://github.com/indian-to-the-right/native/issues/1)

この定義は [PR #22 の OpenAPI v1.1.0](https://github.com/indian-to-the-right/backend/blob/475c0927b78a3651a5c07c763915d5636c58b38c/openapi.yaml) と同一の仕様です。PR #22 の実装やDB設定は取り込んでいません。仕様の掲載は各APIの実装・デプロイ完了を意味しません。実装状況は個別 Issue を参照してください。FastAPI の実行時 `/docs` は実装済みのルートの確認に使用できますが、開発時の契約はこのファイルを参照してください。

## 機能別の参照先

| 機能 | APIパス（`/v1` 以下） | 実装タスク |
| --- | --- | --- |
| 共通エラー・ページング・再送 | 全操作 | [#3](https://github.com/indian-to-the-right/backend/issues/3) |
| 認証・本人情報 | `/auth/*`、`/me`、`/users/{handle}` | [#4](https://github.com/indian-to-the-right/backend/issues/4)、[#5](https://github.com/indian-to-the-right/backend/issues/5) |
| 地図・経路・寄り道・給油 | `/places/*`、`/routes/*` | [#6](https://github.com/indian-to-the-right/backend/issues/6)–[#8](https://github.com/indian-to-the-right/backend/issues/8) |
| 走行・訪問・評価 | `/rides`、`/rides/{ride_id}/*` | [#9](https://github.com/indian-to-the-right/backend/issues/9)–[#11](https://github.com/indian-to-the-right/backend/issues/11) |
| 友だち | `/friend-requests`、`/friends` とその子パス | [#12](https://github.com/indian-to-the-right/backend/issues/12) |
| 写真・友だち限定投稿 | `/photos`、`/posts`、`/timeline` と各詳細 | [#13](https://github.com/indian-to-the-right/backend/issues/13)、[#14](https://github.com/indian-to-the-right/backend/issues/14)、[#18](https://github.com/indian-to-the-right/backend/issues/18) |
| 匿名公開 | `/posts/public-preview`、`/posts`、`/public/posts` とその子パス | [#15](https://github.com/indian-to-the-right/backend/issues/15)–[#17](https://github.com/indian-to-the-right/backend/issues/17) |
| 投稿削除・記録破棄・退会 | `DELETE /posts/{post_id}`、`DELETE /rides/{ride_id}`、`DELETE /me` | [#19](https://github.com/indian-to-the-right/backend/issues/19)、[#20](https://github.com/indian-to-the-right/backend/issues/20) |

## 仕様を更新する場合

リクエスト・レスポンスの型、制約、エラー、サンプル、`operationId` は OpenAPI 定義に集約します。クライアントとの契約に変更が必要な場合は、対応する実装タスクと併せてこの定義を更新し、両リポジトリで変更内容を確認してください。`/v1` の実装追加時は仕様とパス・HTTPメソッド・`operationId` を一致させます。

APIの実装状況と OpenAPI 検証の導入状況は [#2](https://github.com/indian-to-the-right/backend/issues/2) で管理します。
