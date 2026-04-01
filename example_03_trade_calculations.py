"""
Example 3. Calculate increase and decrease trade amounts offline.

Demonstrates
  - trade_increase.get_increase_position_amounts
  - trade_decrease.get_decrease_position_amounts
  - All calculations are local, no RPC/Oracle calls needed
  - Useful for pre-validating trade parameters before submitting
"""

from gmx_sdk.utils import PRECISION, format_units
from gmx_sdk.modules.trade_increase import get_increase_position_amounts
from gmx_sdk.modules.trade_decrease import get_decrease_position_amounts


def main():
    # =============================================
    # Case A. Open a 2x long ETH/USD with 1000 USDC
    # =============================================
    print("=== Case A. Open 2x Long ETH/USD, 1000 USDC collateral ===\n")

    eth_price = 2500 * PRECISION   # $2500
    usdc_price = 1 * PRECISION     # $1

    result = get_increase_position_amounts(
        index_price_min=2490 * PRECISION,
        index_price_max=2510 * PRECISION,
        index_decimals=18,
        collateral_price=usdc_price,
        collateral_decimals=6,
        initial_collateral_amount=1000 * 10**6,   # 1000 USDC
        leverage_multiplier=2 * 10000,             # 2x (in basis points)
        is_long=True,
        position_fee_factor=PRECISION // 1000,     # 0.1% position fee
    )

    print(f"  initial collateral   ${format_units(result['initialCollateralUsd'], 30):,.2f}")
    print(f"  collateral after fee ${format_units(result['collateralDeltaUsd'], 30):,.2f}")
    print(f"  position size        ${format_units(result['sizeDeltaUsd'], 30):,.2f}")
    print(f"  size in tokens       {format_units(result['sizeDeltaInTokens'], 18):.6f} ETH")
    print(f"  entry price          ${format_units(result['entryPrice'], 30):,.2f}")
    print(f"  acceptable price     ${format_units(result['acceptablePrice'], 30):,.2f}")
    print(f"  position fee         ${format_units(result['positionFeeUsd'], 30):,.2f}")
    print(f"  total fees           ${format_units(result['totalFeesUsd'], 30):,.2f}")
    if result['estimatedLeverage']:
        print(f"  estimated leverage   {result['estimatedLeverage'] / 10000:.1f}x")

    # =============================================
    # Case B. Partially close 50% of existing position
    # =============================================
    print("\n=== Case B. Close 50% of existing 2x Long ETH/USD ===\n")

    existing_size_usd = result['nextSizeUsd']
    existing_tokens = result['nextSizeInTokens']
    existing_collateral = result['nextCollateralAmount']

    close_result = get_decrease_position_amounts(
        index_price_min=2600 * PRECISION,     # price went up
        index_price_max=2620 * PRECISION,
        index_decimals=18,
        collateral_price=usdc_price,
        collateral_decimals=6,
        existing_size_usd=existing_size_usd,
        existing_size_tokens=existing_tokens,
        existing_collateral_amount=existing_collateral,
        size_delta_usd=existing_size_usd // 2,  # close 50%
        is_long=True,
        keep_leverage=True,
        position_fee_factor=PRECISION // 1000,
        borrowing_fee_usd=5 * PRECISION,        # $5 accrued borrowing
        funding_fee_usd=2 * PRECISION,           # $2 accrued funding
    )

    print(f"  closing size         ${format_units(close_result['sizeDeltaUsd'], 30):,.2f}")
    print(f"  exit price           ${format_units(close_result['exitPrice'], 30):,.2f}")
    print(f"  PnL (proportional)   ${format_units(close_result['pnlDelta'], 30):+,.2f}")
    print(f"  total PnL            ${format_units(close_result['totalPnl'], 30):+,.2f}")
    print(f"  position fee         ${format_units(close_result['positionFeeUsd'], 30):,.2f}")
    print(f"  borrowing fee        ${format_units(close_result['borrowingFeeUsd'], 30):,.2f}")
    print(f"  total fees           ${format_units(close_result['totalFeesUsd'], 30):,.2f}")
    print(f"  receive              ${format_units(close_result['receiveUsd'], 30):,.2f}")
    print(f"  remaining size       ${format_units(close_result['nextSizeUsd'], 30):,.2f}")
    if close_result['nextLeverage']:
        print(f"  remaining leverage   {close_result['nextLeverage'] / 10000:.1f}x")
    if close_result['nextLiquidationPrice']:
        print(f"  liq price            ${format_units(close_result['nextLiquidationPrice'], 30):,.2f}")

    # =============================================
    # Case C. Full close at a loss
    # =============================================
    print("\n=== Case C. Full close short position at a loss ===\n")

    full_close = get_decrease_position_amounts(
        index_price_min=2100 * PRECISION,
        index_price_max=2120 * PRECISION,
        index_decimals=18,
        collateral_price=usdc_price,
        collateral_decimals=6,
        existing_size_usd=5000 * PRECISION,        # $5000 short
        existing_size_tokens=2_500_000_000_000_000_000,  # ~2.5 ETH
        existing_collateral_amount=2500 * 10**6,   # 2500 USDC
        size_delta_usd=5000 * PRECISION,
        is_long=False,
        is_full_close=True,
        position_fee_factor=PRECISION // 1000,
    )

    print(f"  full close           {full_close['isFullClose']}")
    print(f"  exit price           ${format_units(full_close['exitPrice'], 30):,.2f}")
    print(f"  PnL                  ${format_units(full_close['totalPnl'], 30):+,.2f}")
    print(f"  fees                 ${format_units(full_close['totalFeesUsd'], 30):,.2f}")
    print(f"  receive              ${format_units(full_close['receiveUsd'], 30):,.2f}")


if __name__ == "__main__":
    main()
