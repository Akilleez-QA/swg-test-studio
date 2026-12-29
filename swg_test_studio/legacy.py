"""Read-only scope of already approved, pre-capability procedures.

These restrictions apply only to the original assignments. New work declares
a capability on the plan and receives no authorization from these names.
"""
BANNER_REQUEST = "W7-636-city-banners"
OBSERVATIONS = {
    BANNER_REQUEST: dict(mode="city", slot="beta", scene="tatooine"),
    "W3-185-redeed": dict(mode="ship", slot="gamma", scene="tatooine"),
}

# Migration and old grants are intentionally closed. Never use them as defaults.
RADAR = ("W4-1017-radar-pair", "W7", "procedures/radar-pilot.md")
ARCHIVED = ("W1-1160-10A", "W1-870-872", "W1-1163", "W1-488-1162")
BANDOLIER_REQUEST = "W3-738-bandolier"
OUTPOST_REQUEST = "W5-1185-outpost"
THEED_REQUEST = "W4-426-theed-strafe"
