from fastapi import APIRouter

router = APIRouter(prefix="/routes", tags=["マップ・ナビ"])

# ステップ1: POST /fuel-advice を作り、決まった値を返す（operation_id は getFuelAdvice）

# ステップ2: 入力の形 FuelAdviceInput を作る

# ステップ3: 給油が必要か判定する関数 judge_fuel を作る

# ステップ4: judge_fuel を API から呼び、応答の形 FuelAdvice を付ける
