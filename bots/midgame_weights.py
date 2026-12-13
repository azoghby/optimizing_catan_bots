"""Fitted offline with eval_fit_midgame.py on training boards only."""
MARGIN = 0.035
WEIGHTS = (
    0.0313844548253,  # BUILD_SETTLEMENT
    -0.025111018558,  # BUILD_CITY
    0.0171675252139,  # BUY_DEVELOPMENT_CARD
    0.0115012621589,  # BUILD_ROAD
    0.024830533071,  # OFFER_TRADE
    -0.0249980155014,  # MARITIME_TRADE
    -0.0136605699083,  # END_TURN
    0.00563854979473,  # baseline
    0.101218358191,  # production_added
    -0.152579170305,  # road_site_production
    0.0500663544663,  # new_port_income
    0.0735702898901,  # settlement_readiness
    -0.0201305311454,  # city_readiness
    0.00109821657384,  # dev_readiness
    -0.0695919213954,  # over_seven
    -0.109860238661,  # road_site_ready
    0.0390257124956,  # dev_close_race
    -0.0351623258857,  # point_close_race
    0.0542740121446,  # offer_close_race
    0.0205639056533,  # road_near_award
    -0.000597335540364,  # ore_wheat_income_after_dev
    -0.00935748121293,  # trade_cards_received
)
