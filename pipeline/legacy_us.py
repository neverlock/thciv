"""US usaciv modules kept so their unit tests still import.

The Thailand pipeline does not discover them: they are not fetched and their
build()/check() are not part of `pipeline all` / `pipeline check`. The tested
helper functions stay in those modules.
"""

US_SOURCE_MODULES = {
    "acs", "bea_gdp", "bls_qcew", "cbsa_delineation", "cdc_places", "census_boundaries",
    "census_gazetteer", "dmdc", "eia_860m", "eia_coal", "eia_shale_plays", "faf5", "ipeds",
    "mirta", "msha_mines", "nlcd", "noaa_billion", "nps", "nps_visits", "nrhp_nhl",
    "nsf_herd", "oldcc", "openfema", "pep", "transport_hubs", "usrc_2020",
}

US_BUILDER_MODULES = {
    "cities", "citizens", "counties", "disasters", "districts", "infrastructure",
    "lenses", "military", "resources", "states", "trade", "wonders",
}
