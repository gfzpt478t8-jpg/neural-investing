"""One explicit fiscal year, then a growing perpetuity. Rates are decimals."""
from math import isclose, isfinite
from typing import Callable

TERMINAL_GROWTH = .02
SALES_TO_CAPITAL = 2.
TAX = .25


def value(sales: float, growth: float, margin: float, wacc: float = .09) -> float:
    """Enterprise value in the input revenue units. No capital release on contraction."""
    if not all(map(isfinite, (sales, growth, margin, wacc))):
        raise ValueError("Nonfinite DCF input")
    if sales <= 0 or growth < -1 or wacc <= TERMINAL_GROWTH:
        raise ValueError("Require positive sales, growth >= -1 and WACC above terminal growth")
    next_sales = sales * (1 + growth)
    nopat = next_sales * (margin - TAX * max(margin, 0))
    first = nopat - sales * max(growth, 0) / SALES_TO_CAPITAL
    second = nopat * (1 + TERMINAL_GROWTH) - next_sales * TERMINAL_GROWTH / SALES_TO_CAPITAL
    return (first + second / (wacc - TERMINAL_GROWTH)) / (1 + wacc)


def _unique(f: Callable[[float], float], target: float, lo: float, hi: float) -> float | None:
    """Invert the two affine segments meeting at zero, including flat and folded cases."""
    if not isfinite(target):
        return None
    low, middle, high = f(lo), f(0.), f(hi)
    tol = 1e-12 * max(abs(low), abs(middle), abs(high), abs(target))
    roots = set()
    for a, b, fa, fb in ((lo, 0., low, middle), (0., hi, middle, high)):
        if target < min(fa, fb) - tol or target > max(fa, fb) + tol:
            continue
        if isclose(fa, fb, rel_tol=0, abs_tol=tol):
            return None
        if abs(target - fa) <= tol:
            roots.add(a)
        elif abs(target - fb) <= tol:
            roots.add(b)
        else:
            roots.add(a + (target - fa) * (b - a) / (fb - fa))
    return roots.pop() if len(roots) == 1 else None


def implied_margin(sales: float, ev: float, growth: float, wacc: float = .09) -> float | None:
    """Solve for EBIT margin conditional on the supplied next-year growth."""
    return _unique(lambda m: value(sales, growth, m, wacc), ev, -.5, .9)


def implied_growth(sales: float, ev: float, margin: float, wacc: float = .09) -> float | None:
    """Solve for revenue growth conditional on the supplied EBIT margin."""
    return _unique(lambda g: value(sales, g, margin, wacc), ev, -.8, 1.)
