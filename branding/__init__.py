"""Shared visual tokens for Streamlit and API documentation."""
from pathlib import Path

BLUE = '#1F4E9D'
DEEP = '#102B50'
SECONDARY = '#3478C9'
RED = '#D92D20'
DARK_RED = '#B42318'
WHITE = '#FFFFFF'
SILVER = '#C0C7D1'
SURFACE = '#EEF2F6'
MUTED = '#64748B'
INK = '#172B4D'
BLUE_LIGHT = '#E8F0FC'
RED_LIGHT = '#FDECEA'
SILVER_LIGHT = '#E2E7EE'
GREEN = '#167148'
GREEN_LIGHT = '#E7F5ED'
WARNING = '#895507'
FONT = '"Avenir Next", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
NAME = 'TELCO RETENTION AI'
SLOGAN = 'Anticiper. Comprendre. Fidéliser.'
ROOT = Path(__file__).parent
LOGO = ROOT / 'logo.svg'

CSS_TOKENS = ':root {' + ''.join(f'--{name.lower().replace("_", "-")}:{value};' for name, value in {
    'blue': BLUE, 'deep': DEEP, 'secondary': SECONDARY, 'red': RED, 'dark_red': DARK_RED,
    'white': WHITE, 'silver': SILVER, 'surface': SURFACE, 'muted': MUTED, 'ink': INK,
    'blue_light': BLUE_LIGHT, 'red_light': RED_LIGHT, 'silver_light': SILVER_LIGHT,
    'success': GREEN, 'success_light': GREEN_LIGHT, 'warning': WARNING, 'font': FONT,
}.items()) + '}'
