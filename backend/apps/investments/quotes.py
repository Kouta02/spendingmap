"""
Cotação das criptomoedas em R$.

A última cotação fica gravada em `CryptoQuote`: serve de cache curto entre os
workers do gunicorn e de reserva quando a consulta externa falha.
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .models import CryptoCode, CryptoQuote

logger = logging.getLogger(__name__)

# Com `COINMARKETCAP_API_KEY`, usa a cota da chave (plano gratuito: 15.000
# consultas/mês). Sem ela, cai no acesso anônimo — mesma resposta, mas com um
# limite por IP que estoura em poucos minutos de uso.
COINMARKETCAP_HOST = 'https://pro-api.coinmarketcap.com'
ANONYMOUS_PREFIX = '/public-api'
QUOTES_PATH = '/v3/cryptocurrency/quotes/latest'
# ID de cada moeda no CoinMarketCap (o símbolo sozinho pode ser ambíguo por lá).
COINMARKETCAP_IDS = {
    CryptoCode.BTC: 1,
    CryptoCode.ETH: 1027,
    CryptoCode.SOL: 5426,
    CryptoCode.XRP: 52,
}
CURRENCY = 'BRL'
REQUEST_TIMEOUT = 5  # segundos
# O CoinMarketCap atualiza esse endpoint a cada ~60 s: consultar mais do que
# isso só gastaria o limite de requisições.
QUOTE_TTL = timedelta(seconds=60)
# Depois de uma falha, espera antes de tentar de novo (não travar cada requisição).
RETRY_AFTER = 60  # segundos
_FAILURE_KEY = 'investments.crypto_quotes.failed'
_PRICE_PLACES = Decimal('0.00000001')


def _parse_prices(payload):
    """Extrai {código: preço em R$} da resposta do CoinMarketCap."""
    codes = {cmc_id: code for code, cmc_id in COINMARKETCAP_IDS.items()}
    prices = {}
    for item in payload['data']:
        code = codes.get(item['id'])
        price = next(
            (quote['price'] for quote in item['quote'] if quote['symbol'] == CURRENCY),
            None,
        )
        if code and price is not None:
            prices[str(code)] = Decimal(str(price)).quantize(_PRICE_PLACES)
    return prices


def _fetch_prices():
    """Consulta o CoinMarketCap e devolve {código: preço em R$}."""
    api_key = settings.COINMARKETCAP_API_KEY
    response = requests.get(
        COINMARKETCAP_HOST + ('' if api_key else ANONYMOUS_PREFIX) + QUOTES_PATH,
        headers={'X-CMC_PRO_API_KEY': api_key} if api_key else {},
        params={
            'id': ','.join(str(cmc_id) for cmc_id in COINMARKETCAP_IDS.values()),
            'convert': CURRENCY,
            'aux': 'is_active',  # dispensa os campos extras (tags, supply etc.)
        },
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return _parse_prices(response.json())


def get_crypto_quotes():
    """
    Cotações atuais: {código: CryptoQuote}.

    Reaproveita a cotação gravada enquanto ela tiver menos de `QUOTE_TTL`;
    passado disso, consulta de novo. Se a consulta falhar, devolve a última
    cotação conhecida (uma moeda nunca cotada fica fora do dicionário).
    """
    quotes = {quote.code: quote for quote in CryptoQuote.objects.all()}
    now = timezone.now()
    fresh = all(
        code in quotes and now - quotes[code].fetched_at < QUOTE_TTL
        for code in CryptoCode.values
    )
    if fresh or cache.get(_FAILURE_KEY):
        return quotes

    try:
        prices = _fetch_prices()
    except (requests.RequestException, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        logger.warning('Falha ao consultar a cotação das criptomoedas: %s', exc)
        cache.set(_FAILURE_KEY, True, RETRY_AFTER)
        return quotes

    for code, price in prices.items():
        if code in CryptoCode.values:
            quotes[code], _ = CryptoQuote.objects.update_or_create(
                code=code, defaults={'price': price, 'fetched_at': now},
            )
    return quotes
