"""Studio materials for the Porsche 911 GT3 RS (992) model, whose node names keep the original material names."""

NODE_MATERIALS = (("carbon_wing", "wing"), ("_leg", "mount"), ("headlightglass", "lens"))
MATERIALS = (
    ("scene_-_root", "tire"), ("wheels_chrome", "rim"), ("gt3rs_black", "rim"), ("caliper", "caliper"),
    ("amdb11_brake", "disc"), ("carpaint", "paint"), ("glass", "window"),
    ("led_lights", "light"), ("headlight", "light"), ("brakelight", "light"), ("taillight", "light"), ("signal", "light"),
    ("leather", "interior"), ("seat", "interior"), ("carpet", "interior"), ("fabric", "interior"), ("stitch", "interior"),
    ("gauges", "interior"), ("dash", "interior"), ("speakers", "interior"), ("symbols", "interior"),
    ("interior", "interior"), ("gps", "interior"), ("parkingbrake", "interior"), ("int_chrome", "interior"),
    ("chrome", "chrome"),
)


def classify(path: tuple[str, ...], material: str) -> str:
    top = (path[3] if len(path) > 4 else path[-1]).lower()
    for key, studio in NODE_MATERIALS:
        if key in top:
            return studio
    own = path[-1].lower().replace(top + "_", "", 1)
    return next((studio for key, studio in MATERIALS if key in own), "carbon")
