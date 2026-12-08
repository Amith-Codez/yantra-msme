"""Named thresholds, weights, limits, and keyword tables for the domain engine."""

# Temperature thresholds (Celsius)
TEMP_RISE_WARN_C = 40.0
TEMP_RISE_CRITICAL_C = 55.0
BEARING_TEMP_CRITICAL_C = 90.0

# Motor current ratio thresholds (current / rated_current)
CURRENT_RATIO_WARN = 1.10
CURRENT_RATIO_CRITICAL = 1.25
CURRENT_RATIO_UNDERLOAD = 0.50

# Trend regression parameters
TREND_WINDOW_DAYS = 60
TREND_MAX_READINGS = 10
TREND_MIN_READINGS = 3
TREND_MIN_SPAN_DAYS = 2.0
TREND_STABLE_SLOPE = 0.01
TREND_MAX_HORIZON_DAYS = 365
TREND_URGENT_DAYS = 14
TREND_FIX_DAYS = 7
TREND_SLOPE_DECIMALS = 4
TREND_FLOAT_ROUND_DIGITS = 9
SECONDS_PER_DAY = 86400.0

# Health score bounds and penalties
HEALTH_BASE = 100
HEALTH_MIN = 0
HEALTH_MAX = 100
HEALTH_STOP_THRESHOLD = 25
PENALTY_ZONE_A = 0
PENALTY_ZONE_B = 15
PENALTY_ZONE_C = 45
PENALTY_ZONE_D = 75
PENALTY_TEMP_WARN = 10
PENALTY_TEMP_CRITICAL = 25
PENALTY_CURRENT_WARN = 10
PENALTY_CURRENT_CRITICAL = 20
PENALTY_SERVICE_OVERDUE = 10
PENALTY_SOON_NEXT_ZONE = 10
PENALTY_BASELINE_CHANGE = 10

# Baseline & custom limit constants
MAX_VIBRATION_LIMIT = 50.0
BASELINE_SAMPLE_COUNT = 3
BASELINE_CHANGE_BC_RATIO = 0.25
BASELINE_TEMP_DELTA_C = 15.0

# Risk & priority parameters
HIGH_COST_PER_HOUR = 5000.0
CONSEQUENCE_BASE = 1
CONSEQUENCE_BOTTLENECK = 2
CONSEQUENCE_NO_STANDBY = 1
CONSEQUENCE_HIGH_COST = 1
CONSEQUENCE_MIN = 1
CONSEQUENCE_MAX = 5
PERCENT_SCALE = 100.0

# Quick Check severity levels
QC_SEVERITY_A = 0
QC_SEVERITY_B = 1
QC_SEVERITY_C = 2
QC_SEVERITY_D = 3
# Window (days) in which a recent meter measurement cannot be cleared by a hand Quick Check,
# preventing a low-confidence visual/sensory check from masking a measured ISO fault.
MEASURED_EVIDENCE_HOLD_DAYS = 14

# Default maintenance window parameters
SUNDAY_WEEKDAY = 6
WEDNESDAY_WEEKDAY = 2
DEFAULT_SUNDAY_HOUR = 8
DEFAULT_SUNDAY_DURATION_H = 4.0
DEFAULT_WEDNESDAY_HOUR = 14
DEFAULT_WEDNESDAY_DURATION_H = 2.0
DAYS_IN_WEEK = 7
HOURS_ROUND_DIGITS = 2

# Voice parser limits and multilingual keywords
VOICE_VIBRATION_MIN = 0.0
VOICE_VIBRATION_MAX = 50.0
VOICE_TEMP_MIN = -10.0
VOICE_TEMP_MAX = 150.0
VOICE_CURRENT_MIN = 0.0
VOICE_CURRENT_MAX = 2000.0
VOICE_FUZZY_CUTOFF = 0.72
MAX_NOTE_LENGTH = 300

HEAT_HIGH_TERMS: tuple[str, ...] = (
    "too hot",
    "very hot",
    "bahut garam",
    "zyada garam",
    "बहुत गरम",
    "ज्यादा गरम",
    "खूप गरम",
    "अती गरम",
)
HEAT_WARM_TERMS: tuple[str, ...] = ("warm", "hot", "garam", "गरम", "कोमट")
SOUND_GRINDING_TERMS: tuple[str, ...] = (
    "grinding",
    "kharkhar",
    "gharghar",
    "घरघर",
    "खरखर",
    "किरकिर",
)
SOUND_UNUSUAL_TERMS: tuple[str, ...] = (
    "unusual",
    "noise",
    "awaaz",
    "awaz",
    "आवाज",
    "आवाज़",
    "sound",
)
SHAKING_SEVERE_TERMS: tuple[str, ...] = (
    "severe shaking",
    "bahut hil",
    "खूप कंपन",
    "खूप हलते",
    "बहुत हिल",
)
SHAKING_MORE_TERMS: tuple[str, ...] = ("shaking", "hil", "hilna", "कंपन", "हलते", "wobble")
LEAK_SMELL_TERMS: tuple[str, ...] = (
    "leak",
    "leaking",
    "smell",
    "burning",
    "रिसाव",
    "गळती",
    "बदबू",
    "वास",
    "जळण",
)
BREAKDOWN_TERMS: tuple[str, ...] = (
    "breakdown",
    "stopped",
    "bandh",
    "band",
    "बंद पडली",
    "बंद है",
    "बंद",
    "रुक गई",
)
