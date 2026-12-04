import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

OUT = Path("data/oil-market.json")

def get_latest(dataset, frequency, facets):
    key = os.environ.get("EIA_API_KEY")
    if not key:
        raise RuntimeError("EIA_API_KEY is not configured.")
    query = [("api_key", key), ("frequency", frequency), ("data[0]", "value"), ("sort[0][column]", "period"), ("sort[0][direction]", "desc"), ("length", "1")]
    for name, value in facets.items():
        query.append(("facets[{}][]".format(name), value))
    url = "https://api.eia.gov/v2/{}/data/?{}".format(dataset, urlencode(query))
    for attempt in range(4):
        try:
            with urlopen(url, timeout=30) as response:
                rows = json.load(response).get("response", {}).get("data", [])
            break
        except (HTTPError, URLError, TimeoutError, ConnectionError) as error:
            if isinstance(error, HTTPError) and error.code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError("EIA request failed for {} (HTTP {}).".format(dataset, error.code)) from None
            if attempt == 3:
                raise RuntimeError("EIA request failed for {} after 4 attempts.".format(dataset)) from None
            time.sleep(5 * (2 ** attempt))
    if not rows:
        raise RuntimeError("EIA returned no data for {}.".format(dataset))
    return rows[0]

brent = get_latest("petroleum/pri/spt", "daily", {"series": "RBRTE"})
wti = get_latest("petroleum/pri/spt", "daily", {"series": "RWTC"})
cushing = get_latest("petroleum/sum/sndw", "weekly", {"series": "W_EPC0_SAX_YCUOK_MBBL"})
data = {
    "brent_display": chr(36) + "{:,.2f}/bbl".format(float(brent["value"])),
    "wti_display": chr(36) + "{:,.2f}/bbl".format(float(wti["value"])),
    "cushing_display": "{:,.3f}M bbl".format(float(cushing["value"]) / 1000),
    "brent_period": brent["period"],
    "wti_period": wti["period"],
    "cushing_period": cushing["period"],
    "source": "U.S. Energy Information Administration",
    "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
