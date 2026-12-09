"""Reference for ENG07: integer arithmetic until final decimal formatting."""


def _format_ratio(numerator, denominator, places):
    negative = numerator < 0
    quotient, remainder = divmod(abs(numerator) * 10 ** places, denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
        quotient += 1
    sign = "-" if negative and quotient else ""
    if places == 0:
        return sign + str(quotient)
    whole, fraction = divmod(quotient, 10 ** places)
    return f"{sign}{whole}.{fraction:0{places}d}"


def summarize(values, places=3):
    if type(places) is not int or not 0 <= places <= 9:
        raise ValueError("places must be an integer from 0 through 9")
    data = list(values)
    if any(type(value) is not int for value in data):
        raise TypeError("samples must be integers, excluding bool")
    data.sort()
    n = len(data)
    total = sum(data)
    result = dict(count=n, total=total, minimum=None, maximum=None,
                  mean=None, variance=None, p50=None, p95=None, p99=None)
    if n:
        result.update(
            minimum=data[0], maximum=data[-1],
            mean=_format_ratio(total, n, places),
            variance=_format_ratio(n * sum(x * x for x in data) - total * total,
                                   n * n, places),
            **{f"p{p}": data[(p * n + 99) // 100 - 1] for p in (50, 95, 99)})
    return result
