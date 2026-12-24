from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree
import requests
URL = "https://www.cbr.ru/scripts/XML_daily.asp"


def parse_rates(content):
    root = ElementTree.fromstring(content)
    result = ["Банк России - " + root.attrib["Date"]]
    for item in root.findall("Valute"):
        code = item.findtext("CharCode")
        if code in {"USD", "EUR", "CNY"}:
            value = Decimal(".".join(item.findtext("Value").split(",")))
            nominal = int(item.findtext("Nominal"))
            result.append(f"1 {code} = {value / nominal:.4f} ₽")
    if len(result) == 1:
        raise ValueError
    return "\n".join(result)


def rates():
    try:
        response = requests.get(URL, timeout=5)
        response.raise_for_status()
        return parse_rates(response.content)
    except (
        requests.RequestException,
        ElementTree.ParseError,
        ValueError,
        KeyError,
        AttributeError,
        InvalidOperation,
        ZeroDivisionError,
    ):
        return "Не удалось получить курсы ЦБ. Попробуйте позже."
