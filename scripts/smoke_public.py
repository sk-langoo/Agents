"""Read-only public weather check. No account credentials or personal inputs."""
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from travel_concierge.__main__ import forecast


def main():
    # Public city coordinates. Use today's date for the forecast window.
    day = date.today().isoformat()
    low, rain = forecast('London', day, {'coordinates': {'London': [51.5, -0.12]}})
    if not isinstance(low, (int, float)) or not isinstance(rain, (int, float)) or rain < 0:
        raise ValueError('Unexpected forecast response')
    print('PASS: Open-Meteo returned numeric daily temperature and precipitation')


if __name__ == '__main__':
    main()
