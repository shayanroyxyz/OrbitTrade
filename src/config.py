"""Central configuration for OrbitTrade.

Rule-based research and virtual portfolio simulation only.
No broker connectivity, real orders, or embedded credentials.
"""

from pathlib import Path

PROJECT_NAME = "OrbitTrade"
VERSION = "1.0.0"
BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"
DOCS_DIR = BASE_DIR / "docs"

LOG_FILE = DATA_DIR / "orbittrade.log"
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"
TRADE_HISTORY_FILE = DATA_DIR / "trades.csv"
INSIDER_CACHE_FILE = DATA_DIR / "insider_cache.json"
RUN_STATE_FILE = DATA_DIR / "run_state.json"
DASHBOARD_DATA_FILE = DOCS_DIR / "data.json"

# Runtime and network behaviour
TIMEZONE = "Asia/Kolkata"
RUN_INTERVAL_MINUTES = 15
REQUEST_TIMEOUT_SECONDS = 20
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2.0
MAX_SYMBOL_FAILURES = 3
CONTINUE_ON_SYMBOL_ERROR = True

# SEC EDGAR. SEC asks automated clients to identify themselves.
SEC_BASE_URL = "https://www.sec.gov"
SEC_DATA_URL = "https://data.sec.gov"
SEC_USER_AGENT = "OrbitTrade/1.0 shayanroy80x@gmail.com"
SEC_HEADERS = {
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
}
SEC_REQUEST_DELAY_SECONDS = 0.20
SEC_MAX_REQUESTS_PER_SECOND = 5
SEC_LOOKBACK_DAYS = 30
SEC_RETRY_ON_403 = True

# Price data
PRIMARY_PRICE_SOURCE = "stooq"
SECONDARY_PRICE_SOURCE = "yahoo"
DATA_PROVIDERS = (PRIMARY_PRICE_SOURCE, SECONDARY_PRICE_SOURCE)
PRICE_INTERVAL = "1d"
PRICE_HISTORY_PERIOD = "2y"
MINIMUM_HISTORY_BARS = 200
MAX_PRICE_AGE_HOURS = 96
ENABLE_PRICE_FALLBACK = True
SKIP_MESSY_CRYPTO_DATA = True

# US listed equities
US_STOCKS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL",
    "META", "TSLA", "AMD", "NFLX",
]

# NSE equities; Yahoo symbols are mapped separately.
INDIA_STOCKS = [
    "RELIANCE", "TCS", "INFY", "HDFCBANK", "SBIN",
]

CRYPTO_WATCHLIST = ["BTC-USD", "ETH-USD"]
CRYPTO_TRADING_ENABLED = False

YAHOO_SYMBOL_MAP = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFY": "INFY.NS",
    "HDFCBANK": "HDFCBANK.NS",
    "SBIN": "SBIN.NS",
}

STOOQ_SYMBOL_MAP = {
    "AAPL": "aapl.us",
    "MSFT": "msft.us",
    "NVDA": "nvda.us",
    "AMZN": "amzn.us",
    "GOOGL": "googl.us",
    "META": "meta.us",
    "TSLA": "tsla.us",
    "AMD": "amd.us",
    "NFLX": "nflx.us",
    "RELIANCE": "reliance.in",
    "TCS": "tcs.in",
    "INFY": "infy.in",
    "HDFCBANK": "hdfcbank.in",
    "SBIN": "sbin.in",
}

STOCK_UNIVERSE = US_STOCKS + INDIA_STOCKS
WATCH_UNIVERSE = STOCK_UNIVERSE + CRYPTO_WATCHLIST
MAX_UNIVERSE_SIZE = 100

# Virtual portfolio only
INITIAL_CAPITAL = 100_000.00
CURRENCY = "USD"
VIRTUAL_TRADING_ONLY = True
REAL_ORDER_EXECUTION = False
BROKER_INTEGRATION = False
ALLOW_SHORT_SELLING = False

MAX_OPEN_POSITIONS = 10
MAX_POSITION_ALLOCATION = 0.10
MIN_POSITION_ALLOCATION = 0.01
DEFAULT_RISK_PER_TRADE = 0.01
MAX_RISK_PER_TRADE = 0.02

# Risk controls. The engine will use the tighter applicable stop.
FIXED_STOP_LOSS_PERCENT = 0.08
ATR_STOP_MULTIPLIER = 2.0
TAKE_PROFIT_PERCENT = 0.20
TRAILING_STOP_ACTIVATION = 0.10
TRAILING_STOP_DISTANCE_ATR = 2.0
USE_ATR_STOP = True
USE_FIXED_STOP = True
EXIT_ON_STOP_LOSS = True
EXIT_ON_TAKE_PROFIT = True
MAX_PORTFOLIO_DRAWDOWN = 0.20

# OrbitScore
BUY_THRESHOLD = 70
HOLD_THRESHOLD = 45
AVOID_THRESHOLD = 45
SCORE_MIN = -100
SCORE_MAX = 100
USE_WEIGHTED_AVERAGE = True
MINIMUM_ACTIVE_STRATEGIES = 3
REQUIRE_VALID_PRICE_DATA = True

# Strategy registry: each module is independently switchable and weighted.
STRATEGIES = {
    "rsi_macd_combo": {"enabled": True, "weight": 1.0},
    "ema_stack": {"enabled": True, "weight": 1.0},
    "vwap_breakout": {"enabled": True, "weight": 1.0},
    "orb_rsi": {"enabled": True, "weight": 1.0},
    "bollinger_squeeze": {"enabled": True, "weight": 1.0},
    "rsi_divergence": {"enabled": True, "weight": 1.0},
    "adx_trend": {"enabled": True, "weight": 1.0},
    "parabolic_sar": {"enabled": True, "weight": 1.0},
    "insider_form4": {"enabled": True, "weight": 1.0},
    "momentum_breakout": {"enabled": True, "weight": 1.0},
    "supertrend": {"enabled": True, "weight": 1.0},
    "ichimoku": {"enabled": True, "weight": 1.0},
    "stochastic_rsi": {"enabled": True, "weight": 1.0},
    "donchian_breakout": {"enabled": True, "weight": 1.0},
    "obv_volume": {"enabled": True, "weight": 1.0},
}

# Technical indicator parameters
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
EMA_SHORT = 9
EMA_MEDIUM = 21
EMA_LONG = 50
EMA_TREND = 200
BOLLINGER_PERIOD = 20
BOLLINGER_STD = 2.0
ADX_PERIOD = 14
ADX_STRONG_TREND = 25
ADX_WEAK_TREND = 20
ATR_PERIOD = 14
SAR_ACCELERATION = 0.02
SAR_MAXIMUM = 0.20
VOLUME_SPIKE_MULTIPLIER = 1.5
BREAKOUT_LOOKBACK = 20
MOMENTUM_LOOKBACK = 252
OR_OPENING_RANGE_MINUTES = 15

# Form 4 interpretation and caching
INSIDER_LOOKBACK_DAYS = 30
INSIDER_CLUSTER_WINDOW_DAYS = 14
INSIDER_MIN_BUY_CLUSTER = 2
INSIDER_MIN_SELL_CLUSTER = 3
INSIDER_IGNORE_DERIVATIVE_TRANSACTIONS = True
INSIDER_IGNORE_NON_OPEN_MARKET_TRADES = True
INSIDER_CACHE_ENABLED = True

# Backtest and execution assumptions
BACKTEST_ENABLED = True
BACKTEST_PERIOD_DAYS = 365
BACKTEST_INITIAL_CAPITAL = INITIAL_CAPITAL
BACKTEST_COMMISSION_PERCENT = 0.0
BACKTEST_SLIPPAGE_PERCENT = 0.001
BACKTEST_USE_SURVIVORSHIP_WARNING = True
BACKTEST_MIN_TRADES_FOR_METRICS = 5

# Reports and dashboard
GENERATE_DAILY_REPORT = True
GENERATE_WEEKLY_REPORT = True
GENERATE_BACKTEST_REPORT = True
REPORT_LANGUAGE = "English"
REPORT_MAX_TOP_STOCKS = 10
REPORT_INCLUDE_STRATEGY_PERFORMANCE = True
REPORT_INCLUDE_INSIDER_ACTIVITY = True
DASHBOARD_AUTO_REFRESH_SECONDS = 60
DASHBOARD_CURRENCY = "USD"
DASHBOARD_SHOW_STRATEGY_BREAKDOWN = True
DASHBOARD_SHOW_INSIDER_TRADES = True
DASHBOARD_SHOW_PORTFOLIO_HISTORY = True

# Logging
LOG_LEVEL = "INFO"
LOG_TO_FILE = True
LOG_TO_CONSOLE = True
LOG_MAX_SIZE_MB = 5
LOG_BACKUP_COUNT = 3

# AI helpers remain isolated and are never imported by the core engine.
ENABLE_AI_HELPERS = False
AI_HELPERS_DIRECTORY = BASE_DIR / "ai-helpers"
AI_HELPERS_IMPORTED_BY_MAIN = False

NO_API_KEYS_IN_SOURCE = True
NO_REAL_MONEY = True
NO_BROKER_ORDERS = True
NO_MANUAL_CSV_REQUIRED = True


def get_all_symbols():
    """Return equities plus watch-only crypto symbols."""
    return list(WATCH_UNIVERSE)


def get_trading_symbols():
    """Return symbols eligible for virtual equity positions."""
    return list(STOCK_UNIVERSE)


def get_enabled_strategies():
    """Return enabled strategy module names."""
    return [
        name for name, settings in STRATEGIES.items()
        if settings.get("enabled", False)
    ]


def get_strategy_weight(name):
    """Return the non-negative configured weight for an enabled strategy."""
    settings = STRATEGIES.get(name, {})
    if not settings.get("enabled", False):
        return 0.0
    try:
        return max(0.0, float(settings.get("weight", 0.0)))
    except (TypeError, ValueError):
        return 0.0


def validate_config():
    """Fail fast on unsafe or internally inconsistent configuration."""
    if INITIAL_CAPITAL <= 0:
        raise ValueError("INITIAL_CAPITAL must be positive")
    if not 0 < MAX_POSITION_ALLOCATION <= 1:
        raise ValueError("MAX_POSITION_ALLOCATION must be in (0, 1]")
    if not 0 < DEFAULT_RISK_PER_TRADE <= MAX_RISK_PER_TRADE <= 1:
        raise ValueError("Invalid per-trade risk limits")
    if MAX_OPEN_POSITIONS < 1:
        raise ValueError("MAX_OPEN_POSITIONS must be at least 1")
    if not SCORE_MIN <= AVOID_THRESHOLD <= HOLD_THRESHOLD <= BUY_THRESHOLD <= SCORE_MAX:
        raise ValueError("OrbitScore thresholds are inconsistent")
    if not STOCK_UNIVERSE or len(WATCH_UNIVERSE) > MAX_UNIVERSE_SIZE:
        raise ValueError("Invalid symbol universe size")
    for name, settings in STRATEGIES.items():
        if float(settings.get("weight", 0.0)) < 0:
            raise ValueError(f"Negative strategy weight: {name}")
    if REAL_ORDER_EXECUTION or BROKER_INTEGRATION or not VIRTUAL_TRADING_ONLY:
        raise ValueError("OrbitTrade core must remain virtual-only")
    return True
